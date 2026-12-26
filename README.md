# ygo-lab

Philipp's Yu-Gi-Oh! deck research: exact card texts, rulings, combo lines played on the real EDOPro engine, and what we learned per deck. TCG only.

## Start

```sh
./lab setup          # once per machine: cards, engine and scripts (about 250 MB, stays in data/)
./lab --help
```

Needs Python 3.10+ and git, nothing else.

## Everyday commands

| Question | Command |
|---|---|
| What does the card do, is it legal? | `./lab card "gallant granite"` |
| Is there a card that does xyz? | `./lab find "from your Deck" "Winged Beast" --kind xyz` |
| How does it rule? | `./lab ruling "Magnet Bonding"`, `--with "other card"` |
| Is this list legal? | `./lab deck decks/amazoness-magnet/deck.txt` |
| Take over a DuelingBook list | `./lab import 21428373 --into decks/amazoness-magnet/deck.txt` |
| How often do I open it? | `./lab odds decks/amazoness-magnet/deck.txt "amazoness_starter>=1 and non_engine>=1"` |
| Does the combo work? | `./lab play decks/amazoness-magnet/lines/spellcaster.line` |
| What does Ash do to it? | `./lab interrupt decks/amazoness-magnet/lines/spellcaster.line "Ash Blossom"` |
| Watch it in EDOPro | `./lab play … --replay my-line.yrp`, then put the file in EDOPro's `replay` folder |
| What does a set mean for us? | `./lab set "Immortal Phoenix"` |
| New cards, texts, banlist | `./lab update` |

`find` takes regular expressions on the card text. It hides forbidden, OCG-only and unreleased cards; `--upcoming` adds announced TCG sets, `--all` shows everything.

## Folders

- `decks/<name>/`: `deck.txt`, `README.md` (plan, what worked, what did not), `lines/*.line`
- `rulings/`: our own rulings notes with a confidence label
- `lessons.md`: what holds for every deck, and rejected ideas
- `sets/`: announced sets and change reports
- `docs/lines.md`: how to write a combo line
- `AGENTS.md`: how agents work here
- `ygolab/`: the code, `tests/`: `python3 -m unittest`
