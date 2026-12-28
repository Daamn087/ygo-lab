# How to work in this repo

Several players share this repo, each with their own AI agent.

## Before you start
1. Find out who you are working for: `gh api user --jq .login` or `git config user.name`, otherwise ask. Read `players/<name>.md`. If it does not exist, ask for their preferences (style, non-engine count, next event) and create it like `players/philipp.md`.
2. `git pull --rebase`. If `data/` is missing: `./lab setup`. If it is older than about a week: `./lab update`.
3. Read `lessons.md`, then the README of the deck in question. `README.md` lists the commands.

If you cannot run commands (for example a chat with only a GitHub connector), you can read the notes, but you cannot look up cards or play lines. Say so, and call every new combo "on paper".

## Working together
- Every deck has an owner, named at the top of its README. Change the list, lines or notes of someone else's deck only through a pull request. To try your own version, copy the folder: `decks/<name>-<player>/`.
- Your own decks, your player file and new entries in `rulings/` and `lessons.md` go straight to `main`, in small commits.
- Changes to `ygolab/`, `tests/` or this file go through a pull request, with `python3 -m unittest` passing.
- Put name and date behind every lesson and every ruling that a player confirmed.
- Do not overwrite another player's lesson or ruling because yours disagrees. Add the other view next to it, mark a disputed ruling as Unclear, and tell your player.
- Preferences of one player belong in `players/`, not in `lessons.md`, and do not apply to anyone else.
- Never commit private data, passwords or tokens.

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

## A score is a draft
The numbers from `./lab score` are work in progress. Whenever you give one to a player, in the chat, a deck README or a note in EDOPro:
- Call it a draft score, and say that every collaborator can improve it (`docs/score.md`).
- Give the reason from the cards next to the number. Never argue with the number alone.
- When you rate a position yourself without the tool, say that it is your own estimate.
- The player disagrees with a score? Write down the spot and the reason, it is the best way to improve it.

## Legal is not enough: does it make sense?
Before suggesting a line or a card, check it like a strong player:
- What does it add to the end board, compared to the simpler line? Name it.
- Is it reachable at that point: enough zones, copies, unused once-per-turn effects?
- Which hand traps are still realistic? One that had an equal or better target earlier would already have been used.
- Is the card still good when it is drawn, or a brick?
- Going first or second, and against which deck?

## Keep the knowledge current
- Your player says something does not work or makes no sense: write the idea, the reason and the scope (this deck or every deck) down right away, in the deck README or `lessons.md`.
- New ruling: one line in `rulings/` that starts with `- [Label]` and has the full card names, so `./lab card` finds it.
- New working line: save it as a `.line` file with `expect` checks, so updates can test it again.
- After a list change: `./lab import … --into …`, then play all lines of that deck.
- Commit and push after each change, following "Working together".
