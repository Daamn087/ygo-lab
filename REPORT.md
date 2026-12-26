# Report, night of Dec 26 2026

## In short
Done, all steps. The EDOPro engine trial worked, including replays that open in EDOPro. Nothing has been tested in real games.

![End board of the main line in EDOPro](report/replay-end.png)

## What was built
- `./lab`: card search, legality, rulings, odds, DuelingBook import, set and update reports. See `README.md`.
- Combo lines on the real EDOPro engine, with hand trap tests at every point and replay export.
- `decks/amazoness-magnet` (your current list with 40 cards), `decks/k9-amazoness`, `rulings/`, `lessons.md`.
- The skill `ygo-lab` and a short pointer in `~/brain`. Six card-level paragraphs left the brain.

## Checked
- 14 of 14 combo lines play on the engine.
- 12 automatic tests pass.
- The generated replay ran to the end in EDOPro 41.0.2 (Linux version on a virtual screen, same version as yours).
- `./lab update` ran. The report for new cards was checked with a simulated older database.
- A fresh copy from GitHub: setup took 26 seconds, all tests passed.

## What the engine taught us
- Rakshasa counts monsters, not names. My earlier explanation was wrong.
- Full zones on their turn turn off Rescue and Rakshasa (Fighter + Flux + revived Plasma).
- Squeeze also triggers when the opponent Special Summons from the hand.
- After a Nibiru on the finished board, the three Set cards still clear their field and take Nibiru.
- Purge from the hand turns I:P off, but Plasma turns her back on.
- Fighter returned by his own Rescue Summons himself again on the engine, which gives a bigger board from one Fighter.

## Problems and decisions
- macOS did not allow screenshots, so EDOPro was tested in a container. Your installation got no changes except the new files `ygo-lab … .yrp` in the replay folder.
- Your EDOPro data is from October 2025. Start it once and let it update before you open the replays, otherwise it does not know the new cards.
- The engine follows mostly Japanese rulings. Every ruling has a label: TCG, Engine, OCG or Unclear.
- DuelingBook sometimes refuses the import ("Missing token"). Trying again a few seconds later worked.
- K9 is only moved over. Its lines are still on paper.

## Questions for you
1. Can you ask a judge: does "return to the hand" count as "added to your hand, except by drawing it" for Fighter? **Answered by Philipp on Dec 26 2026: yes, it counts.**
2. Your side deck still has the old parking-spot cards. Build it next? Suggestion: yes, against Elfnote, Angelechy and Toon.

## Next steps
- Watch the main line as a replay and say what makes no sense.
- Run `./lab update` after the next banlist and on Jan 28 2027, when Immortal Phoenix is out.
