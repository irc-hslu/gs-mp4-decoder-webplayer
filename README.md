# GSCodec web player and PLY decoder

A GSCodec scene is a `compression` folder: HEVC attribute videos (`.mp4`), one `gop*_meta.json` per group of pictures. This repo does two things with that folder:

1. **Play it in the browser** with the demo under `web/gscodec-js/demo`.
2. **Turn it back into `.ply` files** with `decode_ply_sequence.py`.

A small scene is already in the repo:

`web/gscodec-js/demo/examples/MellifontAbbey_1/MellifontAbbey_full_rp0/compression/`

## Play a scene in the browser

From the repo root, start a static server:

```bash
python -m http.server 8765
```

Open [http://localhost:8765/web/gscodec-js/demo/index.html](http://localhost:8765/web/gscodec-js/demo/index.html).

1. Under **Examples**, leave the Mellifont Abbey scene selected, or pick another scene later.
2. Click **Load & decode**.
3. **Play / Pause / Stop** loop the frames when there is more than one. **FPS** sets the speed. Arrow keys move the camera (hold Shift to go faster). Drag to orbit, scroll to zoom.

**Max splats** only thins what the GPU draws. Decode still loads every Gaussian.

To open your own bitstream without copying it onto the server, use **pick a local drive folder** and choose the `compression` directory (or the folder that contains it). That works from disk. The **Examples** list needs the HTTP server above.

### Embed the viewer

The import map must match `web/gscodec-js/demo/index.html` (Three.js 0.180 and `@sparkjsdev/spark` 2.4.0). `baseUrl` must end at a `compression/` folder:

```html
<script type="importmap">
{
  "imports": {
    "three": "https://cdn.jsdelivr.net/npm/three@0.180.0/build/three.module.js",
    "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.180.0/examples/jsm/",
    "@sparkjsdev/spark": "https://sparkjs.dev/releases/spark/2.4.0/spark.module.js"
  }
}
</script>
<canvas id="gs" style="width:100%;height:70vh"></canvas>
<script type="module">
  import { createViewer } from "/web/gscodec-js/src/index.js";

  const viewer = await createViewer(document.getElementById("gs"), {
    baseUrl: "/web/gscodec-js/demo/examples/MellifontAbbey_1/MellifontAbbey_full_rp0/compression/",
    maxSplats: 1_000_000,
    fps: 30,
  });
  viewer.play();
  // viewer.pause(); viewer.stopPlayback(); viewer.setFrame(0);
</script>
```

`play()` needs at least two frames. For a local folder from `<input webkitdirectory>`, pass `source: createFileMapSource(files)` instead of `baseUrl`.

## Decode MP4s to PLY

`decode_ply_sequence.py` reads a `compression` folder and writes `frame000.ply`, `frame001.ply`, and so on. It does not encode, render, or compare metrics. Decode runs on CPU. A GPU build of PyTorch is not required.

The script uses `SeqHevcCompression` from a [GSCodec Studio](https://git.mpeg.expert/MPEG/Explorations/GSC/gsc-software/gscodec_studio) checkout (the repository that contains `gsplat/compression/seq_hevc_compression.py`). Install that package **without** compiling the CUDA rasterizer. HEVC frames are read by the FFmpeg build that comes with `imageio[ffmpeg]`.

From the repo root, with conda:

```bash
conda create -n gscodec python=3.10 -y
conda activate gscodec
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-decode.txt
```

Then install GSCodec Studio from its checkout. On Windows PowerShell:

```powershell
$env:BUILD_NO_CUDA = "1"
pip install -e D:\path\to\GSCodec_Studio
```

On bash:

```bash
BUILD_NO_CUDA=1 pip install -e /path/to/GSCodec_Studio
```

`BUILD_NO_CUDA=1` skips the CUDA extension. Leave it set for that install. Install PyTorch before this step so `pip` does not replace the CPU build.

Decode the shipped Mellifont Abbey scene (one frame, about 3.8 million Gaussians). PLY files go to `decoded_ply/` next to the `compression` folder:

```bash
python decode_ply_sequence.py --result-dir web/gscodec-js/demo/examples/MellifontAbbey_1/MellifontAbbey_full_rp0
```

Point `--compress-dir` at a `compression` folder directly, or `--result-dir` at a scene folder when you want the script to use `<scene>/compression`:

```bash
python decode_ply_sequence.py --result-dir path/to/scene
```

| Flag | Meaning |
| --- | --- |
| `--compress-dir` | The folder that contains `gop*_meta.json` and the attribute MP4s. |
| `--result-dir` | Scene folder. Uses `<result-dir>/compression` when that directory exists. |
| `--output-dir` | Where to write the PLY files. Default: `<scene>/decoded_ply`. |
| `--keep-padding` | Keep the extra Gaussians used to fill a square video grid. By default they are removed. |

Split scenes (a separate environment layer, `gop*_env_meta.json`) are merged back into one PLY per frame. `unity_manifest.json`, when present, supplies the color/quaternion transform and the original Gaussian count used to drop padding.
