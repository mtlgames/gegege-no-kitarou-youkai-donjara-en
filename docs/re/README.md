# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [cart.md](cart.md) | Sufami Turbo header, memory mapping, BIOS, `.st` naming | verified, except ROM growth and BIOS use (now verified: BIOS fonts used) |
| [text-engine.md](text-engine.md) | Dual-mode dynamic engine, both BIOS fonts, control codes, 10 pre-baked charsets, all script ranges, A-B-B-A cheat | verified |
| [english-engine.md](english-engine.md) | Our VWF, 1 MiB layout, hooks, rebuilt pre-drawn screens, dead strings | verified |
| [compression.md](compression.md) | `$A0:96DB` LZSS+RLE format, 3 hardware quirks, `$A3` indirect tables, bank usage and 56.8 KiB free-space candidates | verified (decompressor + recompressor, 63 blocks) |
| [graphics.md](graphics.md) | Survey of all 12 tile-drawn Japanese elements (uncompressed + LZSS) and already-English assets | verified; Options/results/Triathlon/Slot-B confirmed in Phase 2 |
| [scenes.md](scenes.md) | `$A0:AB08` scene table (`0x03..0x19`), `$80` dispatcher, and WRAM flags for warps | verified |
