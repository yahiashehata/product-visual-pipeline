# product-visual-pipeline

Turn a plain product photo into an ad-ready square visual: cut the product out, drop it on a clean studio background with a soft shadow, export at 1080x1080.

Built for the everyday case a small shop actually has: a phone photo of a product on a plain or near-plain background, and no designer on staff.

![Before and after: a plain phone photo of a dark bottle with a green label, then the same bottle composited on a warm gradient with a soft shadow](examples/before_after.jpg)

The example above is a synthetic object rendered for this README (`examples/source/bottle_phone_photo.jpg` is the input, `examples/bottle_studio.jpg` the output, and the strip is `examples/before_after.jpg`). No client images and no third-party photographs are in this repository.

## What it does

1. Estimates the background colour from the frame border, then turns colour distance into a soft alpha ramp (`matte.py`).
2. Drops specks by keeping only connected components of a reasonable size, closes pinholes inside the product, and feathers the matte.
3. Decontaminates the edge: every semi-transparent edge pixel takes the colour of the nearest solid pixel, which is what removes the white halo a naive cutout leaves around a dark product.
4. Scales the product into the frame with a configurable margin, draws a diagonal gradient background (four palettes), a soft shadow under the product, and a light vignette.
5. Saves a 1080x1080 JPEG.

## Usage

```bash
pip install pillow numpy scipy
python pipeline.py input.jpg output.jpg --bg warm --margin 0.14
```

| flag | default | meaning |
| --- | --- | --- |
| `--bg` | `warm` | background palette: `warm`, `cool`, `studio`, `sand` |
| `--size` | `1080` | output is `size x size` |
| `--margin` | `0.14` | empty space around the product, as a fraction of the frame |
| `--cutout` | none | a transparent PNG to use instead of the automatic matte |

## Honest limits

- The matte is a colour heuristic, not a segmentation model. It is clean on a plain wall, a sweep or a white table, and it struggles where the product and the background are close in colour, or where the product is white on white.
- A cast shadow in the original photo can survive as a soft grey patch, because it is darker than the background. On a dark product that reads as a shadow and looks fine; on a light product it can look like dirt, and the fix is to mask it out in the source photo.
- For a client job with a busy background, pass `--cutout` with a mask made in Photoshop or an AI cutout tool. The rest of the pipeline (scaling, background, shadow, vignette) is what saves the time.
- No network calls, no API keys, no model downloads.

## License

MIT.
