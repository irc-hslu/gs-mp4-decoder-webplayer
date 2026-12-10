# GSCodec web player and PLY decoder

This repo provides functionalities for decoding and visualizing Gaussian Splatting (GS) content that has been compressed with the [GSCodec Studio](https://github.com/JasonLSC/GSCodec_Studio). An example compressed scene is given [here](./web/gscodec-js/demo/examples/MellifontAbbey_1/MellifontAbbey_full_rp0). 

The [Web viewer](./web/gscodec-js/demo) visualize the scene in a browser including embedding. 

[decode_ply_sequence.py](./decode_ply_sequence.py) decode and restore the PLY file for further usage.
  
A compressed scene contains HEVC attribute videos (`.mp4`) and `gop*_meta.json` per group of pictures. 

2. **Turn it back into `.ply` files** with `decode_ply_sequence.py`.
 

## Play a scene in the browser

From the repo root, start a static server:

```bash
python -m http.server 8765
```

Open [http://localhost:8765/web/gscodec-js/demo/index.html](http://localhost:8765/web/gscodec-js/demo/index.html).
![Screenshot](./Screenshot.jpg)
1. Under **Examples**, leave the Mellifont Abbey scene selected, or pick another scene later.
2. Click **Load & decode**.
3. Arrow keys move the camera (hold Shift to go faster). Drag to orbit, scroll to zoom.
 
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
 
## Decode MP4s to PLY

`decode_ply_sequence.py` reads a `compression` folder and writes to PLY Gaussian Splat.  

The script uses `SeqHevcCompression` from a [GSCodec Studio](https://github.com/JasonLSC/GSCodec_Studio) checkout (the repository that contains `gsplat/compression/seq_hevc_compression.py`).  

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
