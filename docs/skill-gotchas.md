# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `setup.md` / `platform-snes.md`: Sufami Turbo carts. Mesen uses the adapter mapping only for `*.st` files and needs the 256 KiB BIOS as `Firmware/SufamiTurbo.sfc` (not `STBIOS.bin`); as `.sfc` the cart boots black with exit 0. `emu.py` `SYSTEMS` and `humanqa.py` `SYSTEM_OF` lack `.st`, `fetch_emu.py` lacks the BIOS; worked around in `tools/st.py`.
- `platform-snes.md`: Sufami Turbo slot A is banks `$20-$3F`, so the LoROM file-offset formula is `0x100000` too high (`L.rom_off` not checked yet).
- `emulator-qa.md`: `mesen_lib.lua` `hook()` crashes with `attempt to index a nil value (local 'b')` when `schedule()` hooks `0..0xFFFFFF` on Sufami Turbo because `emu.convertAddress(0xFFFFFF, snesMemory)` returns `nil`; guarded in `tools/debug/warp.lua` and `string_viewer.lua`.
