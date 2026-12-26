# Live duels

The agent takes a seat in an EDOPro room and plays like any other player. It only gets what EDOPro sends to that seat, so your hand and Set cards stay hidden from it. Every duel is saved under `data/duels/` as a log with the reasons for the decisions, plus the replay.

Only play against people who know that an AI is in the seat. No public or ranked rooms.

## Open the room in EDOPro
1. LAN + AI, then Host.
2. Time limit 0. The agent needs longer than a human for some decisions.
3. Turn on "Don't check deck" if a list has cards that are not out yet.
4. Password only if you tell the agent. It can join before or after the room is open.
5. Choose your deck, Ready, and Start when the agent is ready too.

## Commands
| Command | |
|---|---|
| `./lab duel join decks/x/deck.txt` | take a seat. `--host`, `--port`, `--password`, `--name`, `--second` |
| `./lab duel do "summon A" "activate A" "pick B" --why "reason"` | one or more decisions |
| `./lab duel wait`, `show` | wait for the next decision, or look at the board |
| `./lab duel watch` | pass now and keep passing until an activation, Summon, attack, Battle Phase, End Phase or chat message |
| `./lab duel say "text"` | chat in the room |
| `./lab duel quit` | surrender and leave |

Each command returns what happened since the last one, the board, and the open decision with numbered choices. The first time the opponent uses a card, its text is in the log.

## Steps
Steps are the ones from `lines.md` without `opp:`, `expect`, `cannot` and `note`. In addition:

| Step | Meaning |
|---|---|
| `3` | choice number 3 |
| `pick 1; 3` | several numbers. `pick` names the whole selection |
| `done`, `cancel` | finish or leave a selection, where offered |
| `zone 3`, `zone emz`, `zone st 2`, `zone opp 1` | placement. `st` is a Spell & Trap Zone |
| `order 2 1` | order of simultaneous effects |
| `announce Spellcaster; Fairy` | Types, Attributes, numbers or a card name |
| `counters 1 0 2` | counters to remove per card |

A plan of several steps stops as soon as the opponent does something, or a step is not possible, and says what was not played. On your own turn, chances to chain that the plan does not mention are passed and logged as "not used". So play step by step whenever such a chance matters.

A wrong choice is refused before it reaches EDOPro, because EDOPro ends the duel after an illegal answer. The exception is `announce` with a card name: check the condition yourself.
