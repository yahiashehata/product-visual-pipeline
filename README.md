# product-visual-pipeline

Turn a plain product photo into an ad-ready square visual: cut the product out, drop it on a clean studio background with a soft shadow, export at 1080x1080.

Built for the everyday case a small shop actually has: a phone photo of a product on a plain or near-plain background, and no designer on staff.

![Example: a pair of black ankle boots, cut out of the original phone photo and composited on a warm studio background](examples/boot_studio.jpg)

## What it does

1. Finds the background by flood-filling inward from the four corners.
2. Keeps the largest connected foreground region and erodes it by a pixel, which removes stray specks and most of the bright fringe.
3. Scales the product to the frame with a configurable margin.
4. Draws a diagonal gradient background (four palettes), a soft shadow under the product, and a light vignette.
5. Saves a 1080x1080 JPEG.

## Usage

```bash
pip install pillow numpy
python pipeline.py input.jpg output.jpg --bg warm --margin 0.14
```

Options:

| flag | default | meaning |
| --- | --- | --- |
| `--bg` | `warm` | background palette: `warm`, `cool`, `studio`, `sand` |
| `--size` | `1080` | output is `size x size` |
| `--margin` | `0.14` | empty space around the product, as a fraction of the frame |
| `--tol` | `28` | colour tolerance for the background flood fill |
| `--cutout` | none | a transparent PNG to use instead of the automatic cutout |

## Honest limits

- The automatic cutout is a heuristic, not a segmentation model. It works well on products shot against a plain wall, a sweep, or a white table. On a busy background, or where the product and the background are close in colour, it leaves fringes or eats parts of the product.
- For a real client job, pass `--cutout` with a mask made in Photoshop or an AI cutout tool. The rest of the pipeline (scaling, background, shadow, vignette) is what saves the time.
- The example above is a real phone photo of a pair of boots; the white patch under the soles is the original photo's floor, kept because it is enclosed by the product. That is the failure mode described above, left in on purpose rather than cropped out of the README.

## License

MIT.
