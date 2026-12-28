# ygo-lab

Shared Yu-Gi-Oh! deck research: exact card texts, rulings, combo lines played on the real EDOPro engine, and what we learned per deck. TCG only.

![End board of a combo line, replayed in EDOPro](report/replay-end.png)

## New here?

You mostly talk to your AI, and it uses the tools in this repo.

1. Accept the GitHub invitation.
2. Use an AI agent that **runs commands on your computer**, for example Claude Code, Codex or Cursor. A chat with only a GitHub connector can read the notes, but it cannot look up cards or play combos.
3. You need git and Python 3.10 or newer, on macOS or Linux. **On Windows, do everything inside WSL.**
4. Get the project:

   ```sh
   git clone https://github.com/Daamn087/ygo-lab.git
   cd ygo-lab
   ./lab setup      # cards, engine and scripts, about 250 MB, stays in data/
   ```

5. Open your AI in that folder and send this:

   > Read AGENTS.md and follow it. I am new here: ask me what you need for my player file, create it, then help me add my first deck from this DuelingBook link: …

Then just ask, for example:
- "Is there a card that Special Summons a Winged Beast from the Deck?"
- "Does this combo work, and what happens if they have Ash Blossom?"
- "Make me a replay of it." To watch it, install EDOPro and put the file in its `replay` folder.
- "That makes no sense, because …" Your AI saves the reason, so nobody gets the same bad idea again.

Your decks belong to you, and other people's decks to them. The details are in `AGENTS.md` under "Working together".

## Everyday commands

| Question | Command |
|---|---|
| What does the card do, is it legal? | `./lab card "gallant granite"` |
| Is there a card that does xyz? | `./lab find "from your Deck" "Winged Beast" --kind xyz` |
| How does it rule? | `./lab ruling "Magnet Bonding"`, `--with "other card"` |
| Is this list legal? | `./lab deck decks/amazoness-magnet/deck.txt` |
| Take over a DuelingBook list | `./lab import 21428373 --into decks/amazoness-magnet/deck.txt` |
| What happened in a DuelingBook game? | `./lab db save`, then `./lab db show 88275272 1 --as Name`. See `docs/replays.md` |
| How often do I open it? | `./lab odds decks/amazoness-magnet/deck.txt "amazoness_starter>=1 and non_engine>=1"` |
| Does the combo work? | `./lab play decks/amazoness-magnet/lines/spellcaster.line` |
| What does Ash do to it? | `./lab interrupt decks/amazoness-magnet/lines/spellcaster.line "Ash Blossom"` |
| Watch it in EDOPro | `./lab play … --replay my-line.yrp`, then put the file in EDOPro's `replay` folder |
| Play against my AI | Host a LAN room in EDOPro, then `./lab duel join decks/amazoness-magnet/deck.txt`. See `docs/duel.md` |
| Show me only the important spot, with notes | `./lab scene my.line`. See `docs/lines.md` |
| Which answer was better here? (**draft**) | `./lab score my.line`. See "Work in progress" below |
| What does a set mean for us? | `./lab set "Immortal Phoenix"` |
| New cards, texts, banlist | `./lab update` |

`find` takes regular expressions on the card text. It hides forbidden, OCG-only and unreleased cards; `--upcoming` adds announced TCG sets, `--all` shows everything.

## Work in progress

**The score (`./lab score`) is a draft, not a final verdict.** It rates each choice at one spot from -100 to +100. Some of its weights are guesses, others come from duels before 2008, and it stops at the end of the turn. Use it as a hint, and trust a good argument more than the number.

Everybody here can improve it: `docs/score.md` lists what is missing and where to change it.

## Folders

- `players/<name>.md`: who plays here, and their preferences
- `decks/<name>/`: `deck.txt`, `README.md` (owner, plan, what worked, what did not), `lines/*.line`
- `rulings/`: our own rulings notes with a confidence label
- `lessons.md`: what holds for every deck, and rejected ideas
- `sets/`: announced sets. Reports from `./lab update` land in `sets/changes/` and stay on your machine
- `docs/replays.md`: how to review a DuelingBook replay
- `docs/lines.md`: how to write a combo line
- `docs/score.md`: how to compare your choices at one spot (draft)
- `docs/duel.md`: how the AI plays a live duel in EDOPro
- `AGENTS.md`: how agents work here
- `ygolab/`: the code, `tests/`: `python3 -m unittest`
