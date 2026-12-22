# Gegege no Kitarou: Youkai Donjara English translation

Unofficial English fan translation of **Gegege no Kitarou: Youkai Donjara** (Sufami Turbo for the Super Famicom,
Bandai, 1996): the source text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Menus, prompts, speech bubbles, winning hands | Translated |
| Title screen, logo, banners, results and other lettering drawn as graphics | Translated |
| Credits | Translated |
| Sufami Turbo boot logo | Japanese: it belongs to the BIOS, not to the game |

Tested in MesenCE (Mesen, build qa-3), not on real hardware. The Slot B coin mode was only tested up to its menus: it
needs a second Bandai cartridge.

Known issues: see [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `gfx/` | The redrawn lettering. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ with pytest, and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/gegege-no-kitarou-youkai-donjara-en
cd gegege-no-kitarou-youkai-donjara-en
# copy your dump to: rom/kitarou-donjara.st
#   (524288 bytes, CRC32 4296500D, MD5 c9cae86f503bd0b6ebef6c481b179536,
#   SHA-1 965b2582b13ee361eca93937b1b093049bc8d958; the build refuses any other dump, see rom.sha1)
python -X utf8 tools/build.py                          # -> build/donjara_en.st
python -X utf8 tools/check.py                          # text lint, width gate, tests
```

The file name must end in `.st`: emulators use it to recognise a Sufami Turbo cart. They also need the Sufami Turbo BIOS.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. Gegege no Kitarou: Youkai Donjara is (c) Mizuki Productions and Bandai; this project
is not affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
