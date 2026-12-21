# Aoi inner tourney (the island fight)

Strategy guide for our roster. The data copies used by the MCP tools are
[`data/bosses/arena-aoi-ura.yaml`](../data/bosses/arena-aoi-ura.yaml) (boss) and
[`data/teams/arena-aoi-ura-owner.yaml`](../data/teams/arena-aoi-ura-owner.yaml) (team).
Update them together.

**Status:** theorycraft from kit text plus Game8 / NiaDB / Reddit, not yet tested.
**Last updated:** 2026-12-21.
**Assumes:**
- **Blessing of the Lantern:** unlocked for every unit.
- **Overcharge:** unlocked for every unit.
- **Awakening:** all units at A0, so 3 battle skill slots each.

**Which fight:** the side story **"Letter from the Island"**, which unlocks after you win the Aoi Cup in Montwise's Underground Arena. The Aoi Cup final (Lv70, 285,660 HP, 17 shields) is the easy one; this guide is for the **Lv100 rematch on the southern islands**.

---

## The fight in 30 seconds

- **10,490,040 HP, 42 shields**, 2 actions per turn, **can't be provoked**.
- **Weak to Dagger, Axe, Bow, Ice, Wind, Dark**, and **the weaknesses never change**. Sword, Polearm, Staff, Tome, Fan, Fire, Lightning and Light are resisted.
- **Turns 1-2:** no stance. That's the **best break window**: aim to break her on turn 2.
- **Defensive stance:** multi-hit damage is reduced, she **dodges physical or elemental** (it alternates), and **clears your debuffs at the end of every turn**. **Don't break her here.**
- **Offensive stance:** brutal attacks, and she **counters** one damage type with a 6-hit AoE that ignores defenses. Break her **at the start** of this stance, using the type she **isn't** countering.
- **Read her buff icon every turn.** It tells you which type she dodges or counters.

---

## Boss data

| | |
|---|---|
| HP | 10,490,040 |
| Shields | 42 |
| Speed | 438 (faster than everyone in our team except Levina EX2) |
| P.Def / E.Def | 504 / 504 |
| Actions per turn | 2 |
| Provoke | Immune: use cover |

### Her stances (read the icon)

| Stance | Her buff says | Meaning | What you do |
|---|---|---|---|
| **Defensive** | **Skyflow Insight (Phys.)** | Dodges **physical** attacks | Elemental only (or Rocbouquet's shield removal) |
| **Defensive** | **Skyflow Insight (Elem.)** | Dodges **elemental** attacks | Physical only |
| **Offensive** | **Fleeting Moonshade (Phys.)** | **Counters** physical attacks (6-hit AoE) | No physical, including follow-ups |
| **Offensive** | **Fleeting Moonshade (Elem.)** | **Counters** elemental attacks | **Break her now** with physical |

### Turn timeline (Game8 JP)

| Turns | Stance | What happens |
|---|---|---|
| **1-2** | None | Front-row hit + P.Def down; Silence on the front row. **Break on turn 2.** |
| **3-5** | Defensive | Dodges alternate (3: elemental, 4: physical, 5: elemental); turn 5 brings **Celestial Shimmer** (6-hit AoE that **halves your buffs**) |
| **6-7** | Offensive | Turn 6 counters **physical**, turn 7 counters **elemental**; heavy AoE + Silence |
| **After a break** | Cycle | Defensive 4 turns (2 once she's below about half HP), then offensive 2 turns |

Below 30% HP she adds **Weaken Strike**: locks **both** physical and elemental attacks for 3 turns.

---

## Team

| Column | Front (acts) | Back (swap in) |
|---|---|---|
| 1 | **Noel**: Dagger nukes (Salamander Claw) | **Rocbouquet**: shield removal (EX -10) |
| 2 | **Final Emperor**: priority shield EX, burst | **Auron**: cover |
| 3 | **Levina EX2**: Dagger Fragility, break extension | **Shana**: Undying EX, Silence cleanse |
| 4 | **Rikku**: Damage Limit, ailment immunity | **Aviete**: turn-1 ultimate, revives |

Noel and Rocbouquet share a column because they never need the same turn: Rocbouquet shaves shields, Noel bursts.

**Why this works on Aoi**

- **Dagger is always a weakness.** Noel's **Salamander Claw** is a **single Dagger hit**, so multi-hit reduction never touches it.
- **Levina's Dagger Fragility.** It lands on Aoi at battle start: **+50% Dagger damage** and **+1 shield** per Dagger weakness hit.
- **Shield removal that ignores weakness.** Rocbouquet's EX (-10) and Final Emperor's EX (6 hits +1) take off most of the 42 shields in 2 turns.
- **A 3-turn break.** Levina's **Seduzione** stretches the break by 1 turn.

**Substitutes:** **Osvald EX** for Auron if you want a Dark (elemental) nuke for her physical-counter turns; **Cecil** if you prefer his cover.

### Skill loadouts

| Unit | Slot 1 | Slot 2 | Slot 3 |
|---|---|---|---|
| Noel | +30% Atk buff | Salamander Claw | 2★ AoE 3x Sword (exploits **Wind/Bow**) |
| Final Emperor | Gilded Strength | Flowing Slash (glimmer: AoE 4 hits) | Bonecrusher (glimmer: -30% P.Def) |
| Levina EX2 | 3★ random 4x Dagger | 2★ front-row gauge fill | 4★ Dagger nuke (300 SP; huge with break extension) |
| Rikku | Trio of 9999 | Full Defense | Lightning Shock |
| Rocbouquet | Lantern skill (-2 shields) | 4★ priority heal + cleanse | 2★ 3x Dark |
| Auron | Sentinel | Cover | Subjugation |
| Shana | Rehabilitate (All) | Cura Salute | Triple Windbolt Gash (Axe) |
| Aviete | Advent of Simurgh | Medica III | Advent of Lutiya (Ice) |

> Noel's 5★ AoE is Sword without a weakness exploit, so **Sword is resisted and it removes no shields here**. Use his 2★ AoE, which exploits Wind.

---

## How to play

### Turn 1: start the break (no stance yet)

| Column | Who acts | Action |
|---|---|---|
| 4 | **Aviete** (back row) | **Ultimate by Backsurge** (starts with 2 bars) |
| 4 | **Rikku** (front, still acts) | **Full Defense** with 1+ BP |
| 1 | Swap **Rocbouquet** in | **EX**: -10 shields |
| 2 | Final Emperor | **EX** (acts first): 6 hits + 1 extra shield |
| 3 | Levina | **3★ random 4x Dagger** (2 shields per hit with Fragility) |

### Turn 2: break

| Unit | Action |
|---|---|
| **Final Emperor** | **EX #2** (acts first) |
| **Rikku** | **Ultimate**: 5-turn ailment immunity, barrier, auto-revive, 100% potency + 200k Damage Limit for 3 turns |
| **Levina** | **2★ gauge fill at Max Boost**: front row +200% (Superburst ready) |
| **Rocbouquet** | **EX #2** (-10) to **break** her (Aoi acts before Roc this turn) |

> If she isn't broken by the end of turn 2, **don't break her on turns 3-5** (defensive stance). Shave her low and break at the start of the offensive stance instead.

### Turn 3: break turn 2

| Unit | Action |
|---|---|
| — | Swap **Noel** in for Rocbouquet |
| **Rikku** | **Trio of 9999** (acts first) |
| **Levina** | **Seduzione** (acts first): she's still broken, so the break lasts **1 more turn** |
| **Noel** | **Salamander Claw at Max Boost** |
| **Final Emperor** | **Ultimate Superburst** |

### Turn 4: the extra break turn

| Unit | Action |
|---|---|
| **Levina** | **4★ Dagger nuke**: with Break Turn Extension on Aoi it gets **+600k Damage Limit and casts twice** |
| **Noel** | **Salamander Claw at Max Boost** |
| **Final Emperor** | Glimmered Bonecrusher or ultimate |
| **Rikku** | **Full Defense** refresh. **Save the second Trio** |

### Defensive stance (after she recovers)

- **Read the icon every turn** and only use the type she **isn't** dodging.
- **Rikku's EX**: refunds **Rocbouquet's EX, Final Emperor's EX and Seduzione**, plus ultimates.
- **Shave her down to a few shields, but don't break her** in this stance. Rocbouquet's EX and Lantern skill remove shields without an attack type.
- **Celestial Shimmer** (6-hit AoE, buffs halved): heal with Shana's **Cura Salute** / Aviete's **Medica III**, then recast buffs.
- **Silence**: Shana's **Rehabilitate at Max Boost**.
- Debuffs vanish at the end of each defensive turn, so debuff her **on the turn you need it**, not before.

### Offensive stance: the second break

1. **The turn before:** Shana's **EX** (all allies **Undying**) or **Rikku's ultimate**.
2. On the turn her buff reads **Fleeting Moonshade (Elem.)** (she counters **elemental**): open with **Final Emperor's EX** (acts first, physical) to **break** her before she attacks.
3. Keep **Rocbouquet in the back row** that turn: her follow-up is Wind (elemental) and would trigger the counter.
4. **Burst:** **Trio of 9999 #2**, Salamander Claw, Superbursts, and **Seduzione** again if Rikku's EX refunded it.

> If her **first** offensive turn counters **physical**, just survive it (Undying, Cover, heals) and break on the next turn.

---

## Emergency answers

| Problem | Fix |
|---|---|
| Silence on the front row | Shana **Rehabilitate (All) at Max Boost**; Rikku's ultimate gives 5 turns of immunity |
| Buffs halved (Celestial Shimmer / Blossoms) | Recast Full Defense, Gilded Strength, Noel's buff before the burst |
| Big offensive-stance turn coming | Shana **EX** (Undying for everyone), Auron **Sentinel**, Rikku ultimate barrier |
| Ally dead | Aviete **Simurgh** (auto-revive), Rikku's ultimate (revives both rows) |
| Below 30%: Weaken Strike locked both attack types | Shana Rehabilitate; let ultimates and follow-ups do the work |
| Turn-2 break failed badly | **Restart.** The rest of the fight is much harder without the early break |

---

## Sources

- [Reddit: advice on beating Aoi on the island](https://www.reddit.com/r/OctopathCotC/comments/1susd5y/any_advice_on_beating_aoi_on_the_island/) (u/mr-boof, u/BoltGSR, u/BrickSuccessful4703)
- [Reddit: how Aoi's stances work](https://www.reddit.com/r/OctopathCotC/comments/1szld3h/how_do_aois_stances_work/)
- [NiaDB: Aoi enemy data](https://meowdb.com/db/octopath-traveler-cotc/enemies/aoi) (stats, weaknesses, GL skill names)
- Game8 JP (stance timeline), [Fandom wiki: Aoi](https://octopathtraveler.fandom.com/wiki/Aoi) and the "Invitation to the Tourney" quest page

---

## To verify in game

- [ ] Does Levina's battle-start Dagger Fragility land on Aoi?
- [ ] Do Rocbouquet's EX + Final Emperor's EX + Levina's 3★ break her by turn 2?
- [ ] Does Rocbouquet's EX (shield removal, no damage) trigger her counter?
- [ ] Does the stance timeline match Game8 (turns 3-5 defensive, 6-7 offensive)?
- [ ] Does Seduzione's extension enable Levina's 4★ bonus (Break Turn Extension)?
