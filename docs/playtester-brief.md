# Playtester brief - Gegege no Kitarou: Youkai Donjara

You play the translated build turn by turn and report what a player would trip over. Play only: no edits to the repo,
no git, no subagents, no rebuilds. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool; then return the whole report as your final message. If the write is
refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM, a session dir of your own, a goal, a turn budget (default 80 calls), maybe `--state` to start near a scene.
  Stop at the goal or the budget, whichever comes first.
- `glossary.md` (names) and `docs/bugs.md` (don't report an open one again; do report a ticked one that is back).
- Read long files in parts (offset/limit): a whole-file read can come back cut.

## The loop (from the repo root; always through tools/st.py)
```
python -X utf8 tools/st.py play.py SESSION --rom ROM --wait 1300        # once: cold boot to the title, step 0000
python -X utf8 tools/st.py play.py SESSION a                            # press A, wait 60 frames
python -X utf8 tools/st.py play.py SESSION a a a --gap 200 --every 60   # several pages, prints sheets
python -X utf8 tools/st.py play.py SESSION --back 2                     # undo 2 steps
```
Each call prints one PNG path. Read that PNG, then decide the next press. Never read a PNG in the same batch of tool
calls as the command that makes it.
- On a new screen press once and look; batch presses only on a screen you understand.
- Timed bubbles advance on their own (about 2 s a page): use `--wait 300 --every 60` once and read every page.
- `--back` then a replay overwrites that step's shot: note an issue before undoing.
- Stuck (same screen 3 calls in a row): try B, Start, then `--back` and take another path; say so in the report.

## Watch for (each shot)
- Japanese left on screen; garbage or missing letters; text cut by or spilling out of its box; overlaps.
- English that reads wrong: typos, a name that differs from the glossary, a menu label that doesn't say what the option
  does (check by choosing it), a question whose answers don't match, a number glued to a word.
- Freezes, black screens, a cursor that doesn't move, input that does nothing.

## This game
- Buttons: `a b x y l r start select up down left right`. Title: Start = Game Select, Select = Options; A, B, B, A then
  Start = Game Select with Triathlon Mode.
- Donjara: 9-tile hand, draw one, throw one; three sets of three win. One tile short: the game offers "Reach".
- Not bugs: the Bandai / Sufami Turbo boot logo in Japanese (it is the BIOS), the flashing "Finalist!", colour-cycling
  banner letters, kanji on the tile art itself if the glossary or docs/re/graphics.md keeps it.

## Report
### Route
What you reached, steps used, last step number.
### Issues
Most severe first, one checklist line each:
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown`
Severity: blocker (freeze, can't progress), text (Japanese, overflow, garbage, wrong name), wording (reads badly).
### Notes
Controls and screens learned, for the next playtester.
