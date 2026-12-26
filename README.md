# Still to Loop

Turn one still picture and a few slightly different versions of it into a looping animation. Only the parts you choose move, such as a flame, rain or hair. The rest stays exactly the same.

![Example loop: a neon poster that says Rule 10, Have Fun](docs/example_loop.png)

The result is an animated PNG (APNG). It plays in all modern browsers, and the tool shrinks it until it fits a size limit.

## What you need
- Python 3.8 or newer
- [Godot 4](https://godotengine.org/) on your PATH as `godot` or `godot4`

`make_cover.py` also needs `pip install imageio-ffmpeg`.

## Quick start
Put the still in a folder as `base.png`, and the variants as `key_01.png`, `key_02.png` and so on.

```
python make_apng.py my_folder --mask "rects:0.80,0.30,0.20,0.20" --out loop.png
python apng_preview.py my_folder/loop.png --every 4
```
The second command saves a strip of snapshots. Look for hard edges around the moving part, and check that faces stay the same.

| Option | Meaning | Default |
|---|---|---|
| `--mask` | What moves. `full`, `rects:x,y,w,h;...` in fractions of the picture, `auto:N` for areas that differ by more than N, or a black and white picture (white moves) | `full` |
| `--feather` | Soft mask edge in pixels | 12 |
| `--width` | Output width | 480 |
| `--steps` | Frames between two pictures | 8 |
| `--fps` | Playback speed | 16 |
| `--max-mb` | Size limit | 9.5 |

An older output with the same name is kept as `*_prev`.

## All tools
| File | What it does |
|---|---|
| `make_apng.py` | Makes the loop. Uses `frames_godot.gd` |
| `apng_preview.py` | Saves a strip of snapshots to check a loop |
| `make_cover.py` | Makes a 9:16 video from one still with rain, twinkling lights or dust |
| `toon_composite.gd` | Puts a drawn figure from a green background into a realistic scene |
| `contact_sheet.gd` | Puts several pictures on one sheet |
| `img_crop.gd` | Crops and resizes a picture |
| `horde_anim.py`, `horde_still.py`, `horde_keys_from_still.py`, `horde_jobs.py` | Make stills and variants on [AI Horde](https://aihorde.net/) |

## AI Horde
AI Horde runs on volunteers' computers. The scripts send one request at a time: please keep it that way. Set your own key in the `HORDE_API_KEY` environment variable. Without one, the scripts use the slower anonymous access. Never put a key in a file you share.

## Tips
- Keep the camera and the subject in the same place in every variant.
- If a face changes between variants, use a smaller mask.

## What was tested
The loop maker, preview strip, cover maker, contact sheet and crop tool were run on 23 December 2026. The AI Horde scripts and `toon_composite.gd` were not run again after they were tidied up for this release.

## And now, a word from our sponsor: us

[![Still to Loop: a framed picture of a grinning slime, beside a lantern with a tall green flame](https://pacslim.github.io/fellowship-of-the-slop-toolkit/images/ad-still-to-loop.jpg)](https://github.com/pacslim/still-to-loop#quick-start)

*Your picture, but the candle moves. Only the candle. We promise.*

More adverts, all for free things, are on [the toolkit of the Fellowship of the Slop](https://pacslim.github.io/fellowship-of-the-slop-toolkit/#ads).

## Licence
Use, change and share it, also commercially, as long as you keep the credit.

- **Code:** [MIT](LICENSE)
- **Texts:** [CC BY 4.0](LICENSE-CC-BY). Credit: *Milscap, WSFM*

## Made by
Milscap ([@RecognizesReal](https://x.com/RecognizesReal)) of Weird Science 'N Freakin' Magick (WSFM), with AI help. Part of the free tools shared with [The Fellowship of the Slop](https://pacslim.github.io/fellowship-of-the-slop-toolkit/).
