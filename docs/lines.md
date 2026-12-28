# Combo lines

A line is a text file that the EDOPro engine plays step by step. The engine asks for every decision and the file answers. If a step is not legal, the line stops and prints what would be legal.

```
title: One Spellcaster, full board
deck: ../deck.txt                 # default
hand: Forbidden Spell; Infinite Imperm; Ash Blossom; Fuwalos; Droll
draw: Magnet Bonding              # optional, your next draws
opp_hand: Goblindbergh            # optional, full names, filled up with vanilla monsters
opp_deck: Goblindbergh
start: spellcaster.line           # optional, continue where this line ends
drop: 2                           # leave out its last 2 steps

steps:
summon Forbidden Spell
activate Forbidden Spell
pick War Chief
```

Card names can be shortened as long as they fit only one card of both decks. All five starting cards have to be named, so a line cannot win with a card nobody mentioned.

| Step | Meaning |
|---|---|
| `summon X`, `set X`, `setmonster X`, `reposition X` | normal actions |
| `special X` | Summon without an effect: Link, Xyz, Synchro, or a card that Summons itself |
| `activate X` | effect or card. `activate X @gy`, `@hand`, `@field`, `@set` for the place, `activate X : part of the text` for one of several effects |
| `pick A; B` | choose cards, also with `@deck`, `@gy`, `@opp`, `@material` |
| `option text`, `yes`, `no` | answer a question |
| `zone emz`, `zone emz2`, `zone 3`, `position defense` | placement, otherwise a sensible default |
| `announce 7` | declare a number, card, Type or Attribute |
| `battle`, `attack X`, `main2`, `end` | phases |
| `opp: …` | the same steps for the opponent |
| `pass` | knowingly skip a chance to chain |
| `note text` | comment in the log, and in the chat of a scene |
| `scene` | a scene starts here, see below |
| `spot` | the choice that `./lab score` compares, see `docs/score.md` |
| `expect field: A; B` | has to be exactly this. Also `set`, `backrow`, `hand`, `gy`, `banished`. `expect hand has: A` allows more |
| `expect summons 4` | Summons this turn, for Nibiru |
| `cannot activate X` | the test fails if this is legal |

Chained effects are written in the order you activate them. Optional effects that no step asks for are skipped; `./lab play -v` shows them.

`expect` and `cannot` look at the board when no chain is resolving. A `cannot` directly after a Fusion or Special Summon skips your own trigger effects, so put it before that Summon.

If a draw after a search matters, add `shuffle: 1` to the head. The deck is then really shuffled; other numbers give other draws.

## Scenes: jump to the spot, with notes
`./lab scene my.line` writes two files for EDOPro. The replay starts at the `scene` step and shows every `note` in the chat. The puzzle with the same name (Solo mode, Puzzles, folder ygo-lab) starts on the same board, and you play both sides yourself. Its notes stop as soon as you leave the line. The replay needs the puzzle file, so keep both.

- Put `scene` in an open Main Phase of the first player, best right before `end` one turn earlier. Only the board is taken over, not effects that are used or still applied that turn.
- Put a `note` directly after the step it talks about. Short sentences: the chat shows 85 characters per line.
- If a note has the word "score" in it, the scene starts with a note that the score is a draft.
- EDOPro writes `[Script Error]` in front of the notes. That is only its label for text from scripts.

## Limits
- The engine follows the scripts of Project Ignis. New cards can still have wrong scripts; compare with the card text.
- The deck is not shuffled, so replays always look the same.
- `interrupt` stops at the first step that is no longer legal. It shows the weak points, not the best way to continue.
