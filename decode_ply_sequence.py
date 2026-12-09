"""Decode a GSCodec compression folder (attribute MP4s) back to PLY files.

The folder is the ``compression/`` directory produced by seq_hevc: ``gop*_meta.json``,
attribute ``.mp4`` files, and an optional ``unity_manifest.json``.

Examples:
    python decode_ply_sequence.py --compress-dir path/to/scene/compression
    python decode_ply_sequence.py --result-dir path/to/scene
    python decode_ply_sequence.py --compress-dir path/to/compression --output-dir path/to/plys
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from torch import Tensor

PAD_LOG_SCALE = -9.7
_IDENTITY_TRANSFORM = {
    "means": False,
    "scales": False,
    "quats": False,
    "opacities": False,
    "sh0": False,
    "shN": False,
}


def resolve_dirs(compress_dir: Optional[str], result_dir: Optional[str], output_dir: Optional[str]):
    if compress_dir:
        compress_dir = os.path.abspath(compress_dir)
    elif result_dir:
        result_dir = os.path.abspath(result_dir)
        nested = os.path.join(result_dir, "compression")
        compress_dir = nested if os.path.isdir(nested) else result_dir
    else:
        raise SystemExit("Pass --compress-dir or --result-dir.")

    if not os.path.isdir(compress_dir):
        raise FileNotFoundError(f"Compression directory does not exist: {compress_dir}")

    if result_dir:
        result_dir = os.path.abspath(result_dir)
    elif os.path.basename(compress_dir) == "compression":
        result_dir = os.path.dirname(compress_dir)
    else:
        result_dir = compress_dir

    if output_dir:
        output_dir = os.path.abspath(output_dir)
    else:
        output_dir = os.path.join(result_dir, "decoded_ply")
    return compress_dir, output_dir


def list_gop_ids(compress_dir: str) -> List[int]:
    ids = []
    for path in glob.glob(os.path.join(compress_dir, "gop*_meta.json")):
        match = re.match(r"gop(\d+)_meta\.json$", os.path.basename(path))
        if match:
            ids.append(int(match.group(1)))
    if not ids:
        raise FileNotFoundError(
            f"No gop*_meta.json in {compress_dir}. Point this script at a GSCodec compression folder."
        )
    return sorted(ids)


def load_manifest(compress_dir: str) -> Dict[str, Any]:
    path = os.path.join(compress_dir, "unity_manifest.json")
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fp:
        return json.load(fp)


def trim_splat_padding(
    splat: Dict[str, "Tensor"],
    n_orig: Optional[int],
    pad_log_scale: float = PAD_LOG_SCALE,
) -> Dict[str, "Tensor"]:
    """Drop square-grid padding Gaussians, then trim to the original count when known."""
    scales = splat["scales"]
    keep = ~((scales < pad_log_scale).all(dim=-1))
    if not bool(keep.all()):
        splat = {key: value[keep] for key, value in splat.items()}
    if n_orig is not None and int(splat["means"].shape[0]) > n_orig:
        splat = {key: value[:n_orig] for key, value in splat.items()}
    return splat


def concat_splat_dicts(splats_list: List[Dict[str, "Tensor"]]) -> Dict[str, "Tensor"]:
    """Concatenate splat dicts along the Gaussian axis, padding SH bands when they differ."""
    import torch

    if not splats_list:
        raise ValueError("concat_splat_dicts() requires at least one splat set")
    if len(splats_list) == 1:
        return splats_list[0]

    max_sh0 = max(int(s["sh0"].shape[1]) for s in splats_list)
    max_shN = max(int(s["shN"].shape[1]) for s in splats_list)
    padded = []
    for splats in splats_list:
        n = splats["means"].shape[0]
        device = splats["means"].device
        out = dict(splats)
        cur0 = int(out["sh0"].shape[1])
        if cur0 < max_sh0:
            pad = torch.zeros(n, max_sh0 - cur0, 3, device=device, dtype=out["sh0"].dtype)
            out["sh0"] = torch.cat([out["sh0"], pad], dim=1)
        curN = int(out["shN"].shape[1])
        if curN < max_shN:
            pad = torch.zeros(n, max_shN - curN, 3, device=device, dtype=out["shN"].dtype)
            out["shN"] = torch.cat([out["shN"], pad], dim=1)
        padded.append(out)

    return {key: torch.cat([s[key] for s in padded], dim=0) for key in padded[0].keys()}


def _load_seq_hevc():
    """Load the HEVC codec without importing ``gsplat``'s CUDA rasterizer.

    ``import gsplat`` also imports the training-time entropy model, which needs
    the optional ``gridencoder`` CUDA extension. Decode only needs
    ``seq_hevc_compression.py``.
    """
    import importlib
    import importlib.metadata as metadata
    import json
    import sys
    import types
    from pathlib import Path
    from urllib.parse import unquote, urlparse

    dist = metadata.distribution("gsplat")
    init_file = Path(dist.locate_file("gsplat/__init__.py"))
    if init_file.is_file():
        package_dir = init_file.parent
    else:
        # Editable installs keep the sources in the checkout named by direct_url.json.
        direct_urls = [
            Path(dist.locate_file(path))
            for path in (dist.files or [])
            if Path(str(path)).name == "direct_url.json"
        ]
        if not direct_urls:
            raise ImportError(
                "gsplat is installed, but its source checkout could not be found. "
                "Install GSCodec Studio with BUILD_NO_CUDA=1 (see the README)."
            )
        payload = json.loads(direct_urls[0].read_text(encoding="utf-8"))
        raw = unquote(urlparse(payload["url"]).path)
        if raw.startswith("/") and len(raw) > 3 and raw[2] == ":":
            raw = raw[1:]
        package_dir = Path(raw) / "gsplat"

    if not (package_dir / "compression" / "seq_hevc_compression.py").is_file():
        raise ImportError(
            "gsplat is installed, but seq_hevc_compression.py is missing. "
            "Install GSCodec Studio with BUILD_NO_CUDA=1 (see the README)."
        )

    if "gsplat" not in sys.modules:
        gsplat_pkg = types.ModuleType("gsplat")
        gsplat_pkg.__path__ = [str(package_dir)]
        gsplat_pkg.__package__ = "gsplat"
        sys.modules["gsplat"] = gsplat_pkg

    if "gsplat.compression" not in sys.modules:
        compression_pkg = types.ModuleType("gsplat.compression")
        compression_pkg.__path__ = [str(package_dir / "compression")]
        compression_pkg.__package__ = "gsplat.compression"
        sys.modules["gsplat.compression"] = compression_pkg
        sys.modules["gsplat"].compression = compression_pkg

    module = importlib.import_module("gsplat.compression.seq_hevc_compression")
    return module.SeqHevcCompression, module.has_gop_layer


def decode_sequence(compress_dir: str, keep_padding: bool) -> List[Dict[str, "Tensor"]]:
    SeqHevcCompression, has_gop_layer = _load_seq_hevc()

    manifest = load_manifest(compress_dir)
    transform_attributes = dict(manifest.get("transform_attributes") or _IDENTITY_TRANSFORM)
    n_orig_per_frame = manifest.get("n_orig_per_frame")
    layer_encoding = manifest.get("layer_encoding")
    layer_order = manifest.get("layer_order") or ["env", "scene"]
    n_scene_per_frame = manifest.get("n_scene_per_frame")
    n_env_per_frame = manifest.get("n_env_per_frame")

    # SeqHevcCompression.decompress writes timing JSON next to the compression folder.
    os.makedirs(os.path.join(os.path.dirname(compress_dir), "stats"), exist_ok=True)

    codec = SeqHevcCompression(verbose=True)
    splats_list: List[Dict[str, "Tensor"]] = []
    for gop_id in list_gop_ids(compress_dir):
        print(f"Decoding GOP {gop_id} ...")
        scene_video = codec.decompress(compress_dir, gop_id, layer_prefix="")
        scene_frames = codec.deorganize(scene_video)
        scene_frames = codec.param_inverse_transform(scene_frames, transform_attributes)

        env_frames = None
        if layer_encoding == "split" or has_gop_layer(compress_dir, gop_id, "env_"):
            env_video = codec.decompress(compress_dir, gop_id, layer_prefix="env_")
            env_frames = codec.deorganize(env_video)
            env_frames = codec.param_inverse_transform(env_frames, transform_attributes)

        if env_frames is not None:
            for local_idx, scene in enumerate(scene_frames):
                frame_idx = len(splats_list)
                n_scene = None
                n_env = None
                if isinstance(n_scene_per_frame, list) and frame_idx < len(n_scene_per_frame):
                    n_scene = int(n_scene_per_frame[frame_idx])
                if isinstance(n_env_per_frame, list) and frame_idx < len(n_env_per_frame):
                    n_env = int(n_env_per_frame[frame_idx])
                scene = trim_splat_padding(scene, n_scene, PAD_LOG_SCALE)
                env = trim_splat_padding(env_frames[local_idx], n_env, PAD_LOG_SCALE)
                parts = [env if layer_name == "env" else scene for layer_name in layer_order]
                splats_list.append(concat_splat_dicts(parts))
        else:
            splats_list.extend(scene_frames)

    if keep_padding:
        return splats_list

    trimmed = []
    for idx, splat in enumerate(splats_list):
        n_orig = None
        if isinstance(n_orig_per_frame, list) and idx < len(n_orig_per_frame):
            n_orig = int(n_orig_per_frame[idx])
        before = int(splat["means"].shape[0])
        splat = trim_splat_padding(splat, n_orig)
        after = int(splat["means"].shape[0])
        if after != before:
            print(f"Frame {idx}: dropped {before - after} pad Gaussians ({after} kept).")
        trimmed.append(splat)
    return trimmed


def save_ply(splats: Dict[str, "Tensor"], path: str) -> None:
    import numpy as np
    from plyfile import PlyData, PlyElement

    means = splats["means"].detach().cpu().numpy()
    normals = np.zeros_like(means)
    sh0 = splats["sh0"].detach().transpose(1, 2).flatten(start_dim=1).contiguous().cpu().numpy()
    shN = splats["shN"].detach().transpose(1, 2).flatten(start_dim=1).contiguous().cpu().numpy()
    opacities = splats["opacities"].detach().reshape(-1, 1).cpu().numpy()
    scales = splats["scales"].detach().cpu().numpy()
    quats = splats["quats"].detach().cpu().numpy()

    names = ["x", "y", "z", "nx", "ny", "nz"]
    names += [f"f_dc_{i}" for i in range(sh0.shape[1])]
    names += [f"f_rest_{i}" for i in range(shN.shape[1])]
    names.append("opacity")
    names += [f"scale_{i}" for i in range(scales.shape[1])]
    names += [f"rot_{i}" for i in range(quats.shape[1])]

    attributes = np.concatenate((means, normals, sh0, shN, opacities, scales, quats), axis=1)
    elements = np.empty(means.shape[0], dtype=[(name, "f4") for name in names])
    elements[:] = list(map(tuple, attributes))
    PlyData([PlyElement.describe(elements, "vertex")]).write(path)


def save_plys(splats_list: List[Dict[str, "Tensor"]], output_dir: str) -> None:
    os.makedirs(output_dir, exist_ok=True)
    for idx, splat in enumerate(splats_list):
        path = os.path.join(output_dir, f"frame{idx:03d}.ply")
        save_ply(splat, path)
        print(f"Wrote {path}  ({int(splat['means'].shape[0])} Gaussians)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Decode a GSCodec seq_hevc compression folder (MP4s) to PLY files."
    )
    parser.add_argument(
        "--compress-dir",
        help="Folder with gop*_meta.json and attribute MP4s.",
    )
    parser.add_argument(
        "--result-dir",
        help="Scene folder. Uses <result-dir>/compression when that directory exists.",
    )
    parser.add_argument(
        "--output-dir",
        help="Where to write frame000.ply, frame001.ply, ... Default: <scene>/decoded_ply.",
    )
    parser.add_argument(
        "--keep-padding",
        action="store_true",
        help="Keep the square-grid pad Gaussians (log-scale about -10).",
    )
    args = parser.parse_args()

    compress_dir, output_dir = resolve_dirs(args.compress_dir, args.result_dir, args.output_dir)
    print(f"Compress dir: {compress_dir}")
    splats_list = decode_sequence(compress_dir, keep_padding=args.keep_padding)
    save_plys(splats_list, output_dir)
    print(f"Done. {len(splats_list)} PLY file(s) in {output_dir}")


if __name__ == "__main__":
    main()
