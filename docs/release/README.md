# Gegege no Kitarou: Youkai Donjara - English translation v{VERSION}

Unofficial English fan translation of Gegege no Kitarou: Youkai Donjara (Sufami Turbo for the Super Famicom, Bandai,
1996). This zip holds a patch only, no game data: you need your own dump of the Japanese game. Do not share patched ROMs.

## What is translated

| Part | Status |
|---|---|
| Menus, prompts, speech bubbles, winning hands | Translated |
| Title screen, logo, banners, results and other lettering drawn as graphics | Translated |
| Credits | Translated |
| Sufami Turbo boot logo | Japanese: it belongs to the BIOS, not to the game |

## How to apply

1. Apply the `.bps` file to your dump with [Flips](https://github.com/Alcaro/Flips) or
   [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/). The patcher refuses any other dump.
2. Name the result so that it ends in `.st`: emulators use that to recognise a Sufami Turbo cart. As `.sfc` it stays black.
3. Your emulator also needs the Sufami Turbo BIOS.
4. Start the game from power-on. Savestates made with the Japanese game, or with an older version of the patch, show
   wrong text.

Original:
{BASE}

Patched:
{PATCHED}

The original's MD5 is c9cae86f503bd0b6ebef6c481b179536. The patched cart is 1 MiB, twice the original's size.

## Tested with

MesenCE (Mesen, build qa-3). Not tested on real hardware. The Slot B coin mode was only tested up to its menus: it needs
a second Bandai cartridge in the adapter.

Tip: on the title screen, press A, B, B, A and then Start to play Triathlon Mode (you learn this by winning Tournament
Special).

## Known issues

None known. Report bugs at https://github.com/mtlgames/gegege-no-kitarou-youkai-donjara-en/issues - a savestate helps
most.

## Credits

Translation and hacking: minhnhattonthat, with extensive AI assistance (Claude by Anthropic). Corrections are very
welcome. Gegege no Kitarou: Youkai Donjara is (c) Mizuki Productions and Bandai; this project is not affiliated with them.

Lettering is drawn with Knewave and Lilita One (SIL Open Font License 1.1) and with Adobe Helvetica bitmap fonts:

> Copyright 1984-1989, 1994 Adobe Systems Incorporated.
> Copyright 1988, 1994 Digital Equipment Corporation.
>
> Adobe is a trademark of Adobe Systems Incorporated which may be registered in certain jurisdictions. Permission to use
> these trademarks is hereby granted only in association with the images described in this file.
>
> Permission to use, copy, modify, distribute and sell this software and its documentation for any purpose and without
> fee is hereby granted, provided that the above copyright notices appear in all copies and that both those copyright
> notices and this permission notice appear in supporting documentation, and that the names of Adobe Systems and Digital
> Equipment Corporation not be used in advertising or publicity pertaining to distribution of the software without
> specific, written prior permission. Adobe Systems and Digital Equipment Corporation make no representations about the
> suitability of this software for any purpose. It is provided "as is" without express or implied warranty.
