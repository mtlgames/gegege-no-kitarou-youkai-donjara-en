# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/helvR12.bdf` | Adobe Helvetica 12, freedesktop.org `font/adobe-75dpi` | Adobe/DEC permissive notice, `fonts/helvR12-COPYING.txt` | yes, with the notice in the release's docs | all English text (`tools/font.py`) | 1 px outline added at build time |
| `fonts/helvB08.bdf` `10` `12` `14` `18` | Adobe Helvetica Bold, same package | same notice, `fonts/helvR12-COPYING.txt` | yes, with the notice | menu cards, labels, result titles (`tools/gfx_draw.py` -> `gfx/`) | outlines and colour bands |
| `fonts/Knewave-Regular.ttf` | Knewave, Google Fonts | SIL OFL 1.1, `fonts/knewave-OFL.txt` | yes (only drawn letters are in the patch) | logo, "Finished!" | scaled, outlined, coloured |
| `fonts/LilitaOne-Regular.ttf` | Lilita One, Google Fonts | SIL OFL 1.1, `fonts/lilitaone-OFL.txt` | yes (only drawn letters are in the patch) | "Donjara" logo, tournament banner, outcome labels | slanted, outlined, coloured |
