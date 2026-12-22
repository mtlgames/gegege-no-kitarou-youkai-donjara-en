# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/helvR12.bdf` | Adobe Helvetica 12, freedesktop.org `font/adobe-75dpi` | Adobe/DEC permissive notice, `fonts/helvR12-COPYING.txt` | yes, with the notice in the release's docs | all English text (`tools/font.py`) | 1 px outline added at build time |
