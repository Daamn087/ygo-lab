# Amazoness Magnet

Owner: Philipp.

Candidate for YCS Utrecht (Feb 5-7 2027), after Immortal Phoenix (Jan 28 2027). List: `deck.txt`, from https://www.duelingbook.com/deck?id=21428373. First real games: DuelingBook, Dec 25 2026, 2-2 against Elfnote Ars Magna.

## Idea
The Amazoness cards are the main engine because they play through interruption best. The Magnet package is as small as possible: Beta, both Sigmas, 1 Linear, 2 Magnet Bonding. The two halves reach each other:
- **Amazoness to Magnet:** two Level 4s (Fighter + Alluring Dance, or two Fighters) make Gallant Granite, which adds Linear.
- **Magnet to Amazoness:** Linear + Plasma make Raidraptor - Arsenal Falcon, which Summons Alluring Dance from the Deck. This is the backup when the first starter is stopped, and it does not use the Normal Summon.

## End board, in this order of importance
1. Dramatic Rescue Set (always search it first)
2. Rakshasa Formation Set
3. Extra bodies go into I:P Masquerena. Make W:P Fancy Ball from her on their turn, because its negate only works in the turn it is Summoned.

## Lines, all played on the engine
| File | Start | Ends on |
|---|---|---|
| `spellcaster`, `war-chief` | one card | Swordmaster, Squeeze, I:P, Set Rescue + Rakshasa + Bonding |
| `dance` | one card | Swordmaster, Squeeze, Granite, the same 3 Set cards |
| `fighter`, `princess` | one card | Swordmaster, I:P, Set Rescue + Rakshasa. For Fighter this is the option when Rakshasa matters more |
| `fighter-returns` | one Fighter | Swordmaster, Squeeze, Granite, Set Rescue + Bonding. Default for one Fighter |
| `linear`, `bonding` | one card, no Normal Summon | Swordmaster, I:P, Set Rescue + Rakshasa + Bonding, Alluring Dance in hand |
| `number-75` | one Spellcaster | Number 75 on Summon 4, then Swordmaster, Squeeze, Granite, Set Rescue + Bonding |
| `fast-granite` | one Spellcaster | Granite on Summon 4 with Linear and Rescue in hand |
| `spellcaster-their-turn` | full board | clears two monsters and two backrow |
| `nibiru-at-the-end` | full board | after Nibiru the 3 Set cards still clear their field and take Nibiru |
| `number-75-vs-nibiru` | | Number 75 turns Nibiru into a draw for both |
| `dodge-imperm` | Spellcaster + Alluring Dance | Dance chained to Impermanence, both searches resolve |
| `purge-from-hand` | | Purge locks I:P, Plasma unlocks her |

## Good to know
- War Chief as the starter keeps the Normal Summon free. Prefer him over Spellcaster if you hold both.
- Squeeze also triggers when the opponent Special Summons from the hand, so Fighter is not always needed.
- Watch the zones on their turn. Fighter + Flux + a revived Plasma fill the field, and then Rescue and Rakshasa are off.
- With Bonding Set and Linear still under Squeeze, use Squeeze first so that Flux has materials.
- After a late Nibiru, use Rakshasa before Flux, so that there is a zone to steal into.

## Matchups

### Elfnote Ars Magna
From a review of four games with Philipp, Dec 26 2026. Card texts unless it says engine.
- **Ash Blossom goes on the Finite and the Infinite by default on a small board.** It stops the search, usually for the Division and the Union, and the tripled ATK. The banish itself is cost and still happens. With a strong own board, waiting for Medius the Pure can be right.
- That triple is a real kill: Medius + Finite into Purification Power Patron, then Mediclius with 9000 ATK (engine: 8600 damage into Spellcaster).
- Do not save Ash for Medius for too long: with Ars Magna Academic Arcane Apparition Acropolis his effect cannot be negated, and the Corruption and the Purification searches it. Impermanence is dead there too.
- Ghost Ogre belongs on the search of Ars Magna "Citrinitas": destroying it stops the effect. On Medius the effect still resolves.
- S:P Little Knight alone survives the turn but does not win it: Medius attacks over her.
- Elfnote Power Patron can be chained below a second effect, so Ash cannot reach its search.

## Open
- 2 Magnet Bonding or 2 Linear: Bonding keeps Flux when it is the starter, Linear needs no search. Track hands where the first Amazoness starter was stopped.
- Non-engine for the meta, and the whole Side Deck. Ghost Belle & Haunted Mansion probably belongs in it for the mirror: she negates Rakshasa from the GY and the GY effect of Rescue (`mirror-belle-*`; Philipp, Dec 28 2026).

## Rejected
| Idea | Why |
|---|---|
| Tellusion the Magna Warrior | feels like a brick and is not needed |
| Odd-Eyes Absolute into Vortex | only works with an Amazoness Pendulum brick in the Deck |
| Second Arsenal Falcon line | the first Falcon already does the same, no reason to repeat it |
| Jinzo trap lock | traps are no threat when going first |
| Traptrix Pinguicula into Sera and Pudica | Philipp does not like the engine (Dec 31 2026) |
| Majespecter Unicorn - Kirin for Draco - Ryu | not worth a brick, only Droll & Lock Bird is a good target (Philipp, Dec 31 2026) |
| Making W:P on the own turn | the negate is gone by the time it matters |
| Gouki The Powerload Ogre in the mirror | needs four bodies, so Rakshasa wipes them first; with that many S:P, Unicorn, Accesscode is better; one attacker puts no pressure on the opponent (Philipp, Dec 28 2026) |

## Ideas not tried yet
- Synchro, Plant and Rock bridges (asked by Philipp, Dec 30 2026; played on the engine with `deck-plant-test.txt`, not in the real list, no real games yet). They also use the two Level 4s, all from one card:
  - Cyber Slash Harpie Lady from Alluring Dance + Fighter, without a Tuner (`cyber-slash`): returns a monster whenever a Spell/Trap is activated, also our own. Cost: 1 Extra Deck slot, no Main Deck card. Also in OCG lists that placed.
  - Traptrix Pinguicula into Traptrix Sera (`sera`): every Normal Trap (Rescue, Impermanence, Purge) Summons Traptrix Pudica from the Deck, who banishes a Special Summoned monster. Cost: 2 Extra Deck slots, 1 Pudica, 1 other Traptrix to search is optional.
  - Both (`cyber-slash-sera`, `purge-sera`): GY Rescue brings Fighter back for the second pair. One Rescue removes three monsters. Costs Rakshasa, because Swordmaster Summons the second Fighter instead of Princess.
  - Cyber Slash + Princess make Adamancipator Luminous (`luminous`): puts a monster that uses its effect on top of the Deck (does not negate), and her Token is the Tribute for Swordmaster. Rakshasa revives Cyber Slash. Cost: 2 Extra Deck slots.
  - Meliae of the Trees from Spellcaster + Princess sends Hellebore the Rikka Fairy, who Tributes Meliae and so triggers Draco - Ryu (`meliae-hellebore`). Costs 3 bricks.
  - Baromet the Sacred Sheep Shrub puts a used Rescue back into the Deck and draws 1 (`baromet`).
  - On paper only: the new Rikka Main Deck cards lock into Plant monsters, Teardrop the Rikka Empress is not in the TCG set. All Predaplants are DARK, so Spellcaster and Tri-Mirror cannot fuse into them. Adamancipator Main Deck cards need many Rocks to excavate, and Granite already has a better search in Linear.
- Bridges from the two Level 4s and from Swordmaster's Tribute (asked by Philipp, Dec 30 2026; played on the engine with `deck-tribute-test.txt`, not in the real list, no real games yet). All from one card. They replace the Magnet half, because they use the same two Level 4s:
  - Evilswarm Exciton Knight into Fiendsmith's Requiem (`exciton-desirae`): Requiem Tributes herself for Fiendsmith Engraver, Engraver + Princess make Sequence, Sequence fuses Desirae from the GY. Swordmaster, Desirae with 2 negates, Rescue, Rakshasa. Cost: 1 Main Deck card, 3 more Extra Deck slots. With Lacrima the Crimson Tears as a second Main Deck card Desirae has 3 negates (`exciton-desirae-three`).
  - Majespecter Draco - Ryu is triggered by every Tribute, also by Requiem's cost. On their turn Swordmaster's Tribute brings Majespecter Unicorn - Kirin, who returns a monster (`draco-kirin`). On the own turn Majespecter Toad - Ogama Sets Majespecter Tempest (`draco-tempest`).
  - Both together (`requiem-draco`, `requiem-draco-their-turn`): Swordmaster, Draco - Ryu, Desirae with 2 negates, Tempest, Rescue. 14 Summons, so weak to Nibiru: Tempest is dead without a WIND Spellcaster.
  - Droll & Lock Bird from the Deck: Alluring Dance returns her on the own turn (`draco-droll`). Swordmaster negates himself for it, but then becomes material for Augusta, so it costs nothing and Rescue stays Set (Philipp, Dec 30 2026). Alternative without negating him: `requiem-droll-rescue`, which uses up Rescue.
  - Xyz Armor Torpedo and Favorite HERO Shining Flare Wingman with Proxy F Magician draw 3 cards, with Daigusto Emeral 4 (Philipp's line, `emeral-four-draws`). Both cost Swordmaster.
- Rank 5 in the mirror, Faisan + War Chief (Dec 28 2026, played on the engine, not in the real list). One Spellcaster is enough: add Fighter, he Sets Rescue, Rescue on Swordmaster Summons War Chief, Spellcaster + Fighter make Faisan. Wind-Up Arsenal Zenmaioh targets both Set cards (`mirror-zenmaioh-*`), Vallon answers Rakshasa and takes a Set card with him (`mirror-vallon-*`), K9-ØØ "Hound" survives only the destruction (`mirror-hound-vs-rakshasa`). None of them is as safe as Crooked Cook on the way to Zeus.
- Number 59: Crooked Cook into Divine Arsenal AA-ZEUS - Sky Thunder for the mirror going second (Philipp's Zeus idea, Dec 28 2026, `mirror-crooked-cook-*` and `mirror-zeus-*`, played on the engine, not in the real list): one Fighter makes Cook, who ignores Rescue, Rakshasa and Swordmaster as the only card on the field. Keep Spells/Traps in the hand until after the battle. He needs a target with less than 2300 ATK. Traptrix Pinguicula (`mirror-pinguicula-zeus`) has 2500 ATK but loses to Rakshasa.
- Breaking the mirror board going second (Dec 28 2026, `mirror-*` lines, played on the engine, not in the real list): Tornado Dragon from one Fighter forces a Set card, own Rescue on Swordmaster in response to Rakshasa stops the destruction. The opponent only responds at the end of these lines, not in the middle.
- Recycling Amazoness Dramatic Rescue for the grind and the mirror (Dec 28 2026, played on the engine with `deck-recycle-test.txt`, not in the real list): Eyelluring Mirror Wall Sets it again in every Standby Phase (`mirror-wall-recycle`), Shamanite Shamanknight attaches a banished one, which goes to the GY when he leaves the field (`shamanknight-recycle`, `shamanknight-their-turn`).
- Rikka Queen Strenna, Tributed for a Rank 5+ Plant Xyz (asked by Philipp, Dec 29 2026; `strenna-*`, played on the engine with `deck-strenna-test.txt`, not in the real list). Best Tribute outlet: Amazoness Swordmaster, already in the deck. On their turn he negates one monster and Strenna becomes Teardrop the Rikka Queen, who Tributes another (`strenna-swordmaster`). On the own turn she becomes Sacred Tree Beast, Hyperyton with a monster negate ready (`strenna-hyperyton`). Also possible: Tribute Summon of War Chief (`strenna-war-chief`), Nerva the Power Patron of Creation (`strenna-nerva`), Decode Talker Integration (`strenna-integration`). Cost: 2 Extra Deck slots, and the two Level 4s no longer make Gallant Granite, so no Magnet half from them.
- Topologic Bomber Dragon: every Special Summon on their turn (Rescue, Fighter, Rakshasa) wipes the field, own monsters in Main Monster Zones too.
- Speedroid Terrortop into Invoker as an extra way to Fighter, good with Number 75.
- Elegant Tri-Mirror in the GY fuses with hand traps: Droll or Veiler + Alluring Dance = Possessed Destiny - Wynn; Ghost Ogre + an Xyz = Axon Kicker Oracle; Nibiru + War Chief = Flux Ochsenfeld.
- Guide for the pure Amazoness part: Trif Gaming, https://www.youtube.com/watch?v=Hgg0o1O-I9s
