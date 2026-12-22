# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D7 are the owner's standing answers for one-shot runs, given in the run prompt.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-22 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first) |
| D2 | 2026-12-22 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-22 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-22 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms, engine work before shortening |
| D5 | 2026-12-22 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); the original logo stays only if it has no official English version |
| D6 | 2026-12-22 | Specs and plans | need approval, pre-approved | Pre-approved: keep going through checkpoints |
| D7 | 2026-12-22 | Review agent | claude, codex, opencode, antigravity | `antigravity:gemini-helium-high`, through the skill's `review_agent.py`; a harness that names another in its prompt wins (`antigravity:gemini-4-neon-high` since the phase 6 fixes) |
| D8 | 2026-12-22 | Names shared with the owner's other Kitarou project (Fukkatsu! Tenma Daiou) | reuse, choose again | Agent's default, not asked: reuse its spellings (Kitaro, Medama Oyaji, Nezumi Otoko...), so both patches match; same D2 source |
