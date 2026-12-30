# Lessons for every deck

## How to judge an idea
- **Hand traps count at their first good target.** "The second Arsenal Falcon loses to Ash Blossom" is true but pointless: the first Arsenal Falcon has the same effect, and the opponent had several better Ash targets before that. If Ash was there, it is gone. (Philipp, Dec 26 2026)
- **Going first, traps are not the problem.** Trap locks such as Jinzo do not solve anything for a player who builds the first board. (Philipp, Dec 25 2026)
- **A card that needs a second card to do anything is a brick.** Odd-Eyes Vortex Dragon needed an Amazoness Pendulum in the Extra Deck just for its negate: not worth it. (Philipp, Dec 26 2026)
- **A backup starter is worth more than the last percent.** It is the second way in when the main engine gets stopped. (Philipp, Dec 26 2026)
- **OCG boards do not port over.** Many need cards that are forbidden in the TCG, for example Saryuja Skull Dread or Cross-Sheep. Check with `./lab card` first.
- **Before targeting a boss monster, check what Summoned it.** The protection is often written on the other card, for example on Accel Synchro Stardust Dragon. (Dec 26 2026)
- **An unaffected boss does not beat a wipe if its materials have to survive first.** Count the bodies on the field before it arrives, and compare it with what the same bodies already make. (Philipp, Dec 28 2026)

## Mistakes of the agent, so they do not happen again
- Rakshasa was explained as "three names". It counts monsters, not names. Always quote the text before counting anything.
- "Checked by a small script" only meant zones and copies. Only the engine checks chains and timing.
- Zones were ignored on the opponent's turn. Five full Main Monster Zones turn off every "Special Summon, then …" trap.
- A better line was only tested against the opponent's play from the real game. Without the kill he would have played differently and been far ahead. Test against the best answer. (Philipp, Dec 26 2026)
- Lines were built from scratch although a YCS champion's guide for the same deck was already linked in the deck README. Watch the best existing guide first, then look for improvements. (Philipp, Dec 31 2026)
