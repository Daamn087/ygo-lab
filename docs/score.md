# Score: which choice was better? (draft)

> **Work in progress.** The score is a hint, not a verdict. Everybody here can improve it, see "Help to improve it" at the end. Always say that it is a draft when you show a score to somebody.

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
- **score**: +100 means you won this turn, -100 means you lost, 0 is even. It is not a win chance.
- **you win / you lose**: how often the duel ended this turn.
- **Where it comes from**: the same result split into factors, in "cards ahead". One hand card is 1.0.
- **Last lines**: the best two choices, and whether the answer depends on a guessed weight. Below 10 points it is too close to call.
- `--real` adds the hand from the game. That is hindsight and only one hand, so it moves by about 10 points from luck alone.
- `--hands` and `--playouts` make it slower and steadier.

## What counts
Winning or losing the duel beats everything. Otherwise `ygolab/value.py` adds up, for you minus for them:

| Factor | Weight in hand cards | From |
|---|---|---|
| 1000 LP | 1.0, and below 2000 LP another 1.8 per missing 1000 | measured |
| card in hand | 1.0 | measured |
| monster | 2.3, Tokens 0 | measured |
| Set card | 1.2 | measured |
| face-up Continuous, Equip or Field card | 0.8 | measured |
| lock or floodgate on the field | +1.9 | measured, rough |
| card in the GY with an effect there | 0.6 | measured, rough |
| your turn is next | 2.0 | measured |
| negate that is ready (field or Set) | +2.0 | **guess** |
| other disruption that is ready (destroy, banish, bounce) | +1.2 | **guess** |
| hand trap | +0.7 | **guess** |
| can attack for the win next turn, if nobody responds | +2.0 | **guess** |

"+" comes on top of the card itself. The measured weights come from 1,416 tournament duels in [YGO-Turns](https://huggingface.co/datasets/Rifa456/YGO-Turns) (da Silva Santos et al., CC BY 4.0), refit with `uv run tools/fit_value.py`. On 349 other duels these factors rate the winning board higher in 73% of the pairs, the old card count in 68%. All those duels are from formats before 2008, so modern cards may shift the numbers.

What a card can do is read from the tags in its EDOPro script, see `roles()`.

## How it works
Every unknown card is replaced by a random card from the assumed list. For each hand and choice, a tree search plays the rest of the turn for both sides on the engine. It does not try every combination, it tries many and spends most of its time on the good ones. All choices get the same hands.

## What it cannot do
- It stops at the end of the turn. The next turn counts only through the factors above.
- Conditions are not read: a negate counts even if its condition is not met or it cannot answer what the opponent plays.
- Every negate counts the same, and a third one as much as the first.
- It does not know if a hand plays or bricks, only how many cards and hand traps are in it.
- Both sides of the search see each other's hands, so neither bluffs nor walks into a trap.
- Random hands ignore hints from how the opponent played.
- The assumed list decides a lot. Try a second list when the result is close, and say which list was used.
- Do not use it in the middle of a combo, or for cards without a tested script.

## Help to improve it
Changes go through a pull request, see "Working together" in `AGENTS.md`. Good places to start:
- **A score looks wrong to you**: open an issue with the line file, the choice you would make and the reason. No code needed.
- **Guessed weights**: `GUESSED` in `ygolab/value.py`. Say why your number is better, best with a spot where it matters.
- **What a card can do**: `roles()` in `ygolab/value.py`, for example a negate that is not found or whose condition is ignored.
- **Newer duels** for the measured weights: `tools/fit_value.py`.
- **The search**: `Search` in `ygolab/score.py`, for example the next turn, or players who do not see each other's hands.
