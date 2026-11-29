# GSCodec Web player and PLY decoder
We provided a [Web viewer](./web/gscodec-js/demo) for the MP4 compression files with some [examples](./web/gscodec-js/demo/examples).

## Installation
 
## Examples

### `codec_ply_sequence.py`

Same PLY input as `compress_ply_sequence.py`, then decodes the bitstream back to PLY. Presets `x265_compression_rp0` … `x265_compression_rp3` match the seq_hevc encoder above (`anchor_type="video"`). Presets `rp0` … `rp4` use `anchor_type="video_codec"` (external HEVC encode/decode). `--decode-only` skips encoding and reads an existing `compression/` folder. `--skip-eval` skips the render comparison.

```bash
# Decode an existing bitstream only.
python codec_ply_sequence.py x265_compression_rp3 \
    --ply-dir compression_folder/plys \
    --result-dir compression_folder \
    --decode-only \
    --skip-eval
```

### Web viewer with FFMPEG and Javascript decoder only

`web/gscodec-js` decodes a `seq_hevc` `compression/` folder in the browser and draws it with [Spark](https://sparkjs.dev/) on a Three.js WebGL canvas. No Node.js. Chrome has no HEVC `<video>` decoder, so decode always goes through the ffmpeg.wasm build in `web/gscodec-js/vendor/ffmpeg/`.

From the repo root:

```bash
python -m http.server 8765
```

Open `http://localhost:8765/web/gscodec-js/demo/index.html`.
![Screenshot](./Screenshot.jpg)

- **Bundled preset.** The demo’s first preset is `./examples/MellifontAbbey_1/MellifontAbbey_full_rp0` relative to the demo page. Point that path at a real `compression` folder, or type the repo result directly in the URL box. Then click **Load & decode**.
- **Local folder.** Use “pick a local drive folder” and choose a `compression` directory (or its parent). This works without putting the files on the HTTP server. A shipped bitstream is `examples/MellifontAbbey_1/MellifontAbbey_full_rp0/compression/`.
- **Play / Pause / Stop** loop the decoded frames. **FPS** sets the rate. Arrow keys move the camera (Shift is faster). Drag orbits, the wheel zooms.

Embed the same viewer in another page. The import map must match `web/gscodec-js/demo/index.html` (Three.js 0.180 and `@sparkjsdev/spark` 2.4.0):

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
    baseUrl: "/examples/results/AbbeyStreet_Stairs/lod0_rp0/compression/",
    maxSplats: 1_000_000,
    fps: 30,
  });
  viewer.play();    // loop frames
  // viewer.pause(); viewer.stopPlayback(); viewer.setFrame(0);
</script>
```

`maxSplats` only thins the preview. Decode still loads every Gaussian. `play()` needs at least two frames. For a local `FileList`, pass `source: createFileMapSource(files)` instead of `baseUrl`.
