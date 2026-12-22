# Glossary - Gegege no Kitarou: Youkai Donjara

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (Kitaro-san). Name order: Western (given name first).
- Romanisation source: official English (Drawn & Quarterly's Kitaro manga), else an earlier fan patch, else Hepburn
  without macrons.
- Credits: English.
- Register / flavour: plain, natural English; light Japanese flavour (yokai, honorifics). Sound: "Waaah!", "Heh heh...".
- Abbreviations: none; full names and terms everywhere, engine changes before shortening.

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...', ・・・ -> ..., ！？ -> ?!
- Voices: Kitaro - polite, earnest, calls Medama Oyaji "Father". Medama Oyaji - old-fashioned elder. Nezumi Otoko -
  sleazy, "Heh heh...".

## Characters
Seeded from the owner's Fukkatsu! Tenma Daiou patch (D8). Phase 4 checked against extracted script text: `鬼太郎`
appears in `yaku_01`; the remaining character names are not in script text (portraits/tiles on Character Select), kept
here for consistency across graphics/future checks.

| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 鬼太郎 | Kitaro | | in script (`yaku_01`) | Kitarou |
| 目玉のオヤジ | Medama Oyaji | | Kitaro's eyeball father | Daddy Eyeball |
| とうさん | Father | | Kitaro to Medama Oyaji | |
| ねずみ男 | Nezumi Otoko | | | Rat Man, Ratman |
| 猫娘 | Neko Musume | | | Cat Girl |
| 子泣きじじい | Konaki Jiji | | | |
| 砂かけばばあ | Sunakake Babaa | | | |
| ぬらりひょん | Nurarihyon | | | |
| バックベアード | Backbeard | | | |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|

## Items / skills / terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 妖怪 | yokai | | plural yokai | youkai |
| ドンジャラ | Donjara | | Bandai's mahjong-like tile game | |
| フリープレイ | Free Play | | mode name (`select_00`) | |
| トーナメント | Tournament | | mode name (`select_01`, `tourn`) | |
| ペアマッチ | Pair Match | | mode name (`select_02`) | |
| パタパタじんとり | Pata-Pata Territory | | mode name (`select_03`) | |
| トライアスロンモード | Triathlon Mode | | secret mode (`select_04`, `tourn_win_special`) | |
| ベーシック | Basic | | tournament difficulty (`select_06`) | |
| スペシャル | Special | | tournament/yaku tier (`select_06`, `yaku`) | |
| ターン | turn | | Options & Pata-Pata | |
| コイン | coin | | plural coins (`slotb`, `gfx/`) | |
| リーチ | REACH | | badge in Donjara play (picture) | Riichi |
| 決勝 | Finals | | bracket label (picture) | |
| 準決勝 | Semifinals | | bracket label (picture) | |
| 決勝進出 | Finalist! | | tournament results (picture) | |
| 予選落ち | Eliminated | | tournament results (picture) | |
| おしまい | Finished! | | end of Pair Match and Pata-Pata (picture) | |

## Decisions from earlier batches
Phase 6 (2026-12-22); the kana here also occur inside other words, so they are rules, not term rows:
- パイ: "tile", plural "tiles" (`Tiles left`), never "pai".
- てん: "points" for an amount won or lost; てんすう and ごうけいてん: "score", "total score".
- よせん: "preliminaries". A-Dブロック: "A Block" to "D Block".
- Bスロット / Bの: "Slot B" (`Slot B Game`, `the coins from Slot B`).
- 1-4位: "No. 1" to "No. 4", not "1st": the game stamps the digit and ties share it.
- Pのばんです: "P's turn"; the game draws the player's number in front of the P.
