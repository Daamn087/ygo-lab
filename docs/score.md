# Score: which choice was better?

`./lab score my.line` compares every legal choice at one spot, over many hands the opponent could have.

```
start: base.line                  # the real game, with a 'scene' step before the spot
opp_list: opponent.txt            # the decklist you assume for the opponent
opp_known: Amazoness Princess     # cards in their hand at the scene that you know about at the spot

steps:
spot
```

Put `spot` directly before your choice. Every step between `scene` and `spot` may only use cards from `opp_known`, because the other cards in their hand are replaced.

## Read the result
- **score**: your cards minus theirs at the end of this turn. Field, Set cards and hand count 1 each, Extra Deck and Ritual Monsters 1.5, Tokens 0.3, and 2000 LP count as one card. Winning or losing the duel counts 10.
- **best in**: how often this choice was the best one or within 0.25 of it. Ties count for both, so the sum can be more than 100%.
- **Last line**: the best two choices. Trust the words more than the decimals.
- `--real` adds the hand from the game. That is hindsight.
- `--hands` and `--playouts` make it slower and steadier.

## How it works
Every unknown card is replaced by a random card from the assumed list. For each hand and choice, a tree search plays the rest of the turn for both sides on the engine. All choices get the same hands.

## What it cannot do
- It is not a win chance. It stops at the end of the turn and does not know what comes next.
- All cards count the same: a dead card in hand is worth as much as a hand trap. A lock or a floodgate counts only through what it stops this turn.
- Both sides of the search see each other's hands, so neither bluffs nor walks into a trap.
- Random hands ignore hints from how the opponent played.
- The assumed list decides a lot. Try a second list when the result is close, and say which list was used.
- Do not use it in the middle of a combo, or for cards without a tested script.
