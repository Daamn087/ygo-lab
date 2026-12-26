# How to work in this repo

Read `lessons.md` first, then the README of the deck in question. `README.md` lists the commands.

## Never from memory
- Card text, legality and stats come from `./lab card` and `./lab find`, never from memory.
- TCG only. OCG-only and forbidden cards are not options. Cards of an announced set are fine, with their date.
- A combo is only "working" after `./lab play` says OK. Say so when a line is not played yet ("on paper").

## Confidence of a ruling
Name the label whenever a ruling matters for the answer.
1. **TCG**: printed TCG text, rulebook, official Konami TCG source, or a judge's answer.
2. **Engine**: EDOPro plays it this way. Very reliable, but fan-made, and close to Japanese rulings.
3. **OCG**: Japanese Q&A from `./lab ruling`. Usually the same in the TCG, never binding.
4. **Unclear**: no source, or the sources disagree. Ask a judge before a deck depends on it.

The engine does not know about TCG and OCG differences. Look at `rulings/` for the known ones. At an event the head judge decides.

## Legal is not enough: does it make sense?
Before suggesting a line or a card, check it like a strong player:
- What does it add to the end board, compared to the simpler line? Name it.
- Is it reachable at that point: enough zones, copies, unused once-per-turn effects?
- Which hand traps are still realistic? One that had an equal or better target earlier would already have been used.
- Is the card still good when it is drawn, or a brick?
- Going first or second, and against which deck?

## Keep the knowledge current
- Philipp says something does not work or makes no sense: write the idea, the reason and the scope (this deck or every deck) down right away, in the deck README or `lessons.md`.
- New ruling: one line in `rulings/` that starts with `- [Label]` and has the full card names, so `./lab card` finds it.
- New working line: save it as a `.line` file with `expect` checks, so updates can test it again.
- After a list change: `./lab import … --into …`, then play all lines of that deck.
- Commit and push after each change. The repo is private.
