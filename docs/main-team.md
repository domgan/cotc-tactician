# Main team: Saga + FFX (manual)

The guide for our main manual team. The data copy used by the MCP tools lives in
[`data/teams/manual-saga-ffx.yaml`](../data/teams/manual-saga-ffx.yaml). Update both when the team changes.

**Status:** theorycraft from kit text, not yet tested in game.
**Last updated:** 2026-12-20 (Rikku replaced Yuna; plan rebuilt around Overcharge).
**Assumes:**
- **Blessing of the Lantern:** unlocked for every unit.
- **Overcharge:** unlocked for every unit (ultimate Lv10+).
- **Awakening:** all units at A0, so 3 battle skill slots each.

---

## Overcharge in one minute

With Overcharge, the ultimate gauge fills to **200% (2 bars)**. Firing it with both bars gives:

- **Superburst** (ultimates that deal damage): about **1.5x damage**.
- **Backsurge** (support ultimates): cast **from the back row**, and the **front-row partner still acts**.
  That's how this team gets 5 actions in a turn.

Some kits add an extra Overcharge bonus on top (e.g. Rocbouquet: all allies +1 BP recovery for 3 turns).
Details: [`data/reference/progression_systems.yaml`](../data/reference/progression_systems.yaml) → `special_skill.overcharge`.

---

## Lineup

Each column is a swap pair. Normally only the unit in front acts that turn; a Backsurge lets both act.

| Column | Front (acts) | Back (swap in / Backsurge) |
|---|---|---|
| 1 | **Final Empress**: elemental DPS | **Rocbouquet**: Rancor buffs, shield EX, Backsurge ult |
| 2 | **Final Emperor**: physical DPS | **Levina EX2**: 200% gauge fill, break extension |
| 3 | **Noel**: big single hits | **Aviete**: healer, turn-1 Backsurge ult |
| 4 | **Rikku**: Damage Limit support | **Auron**: cover tank |

**Substitutes**

- **Yuna for Rikku:** elemental-heavy fights.
- **Ochette EX for Levina EX2:** fights where Noel sits out.
- **Tiziano EX for Auron:** bosses that can be provoked, so Noel's provoke covers survival.

---

## Skill loadouts

Three battle slots each. Ultimates, EX skills and passives don't use a slot.

| Unit | Slot 1 | Slot 2 | Slot 3 |
|---|---|---|---|
| Final Empress | 4★ 6-hit Fire/Wind/Light (9 hits at Max Boost) | 3★ AoE Wind, all allies Fire Technique | 2★ front row +15% Def, Wind Technique |
| Final Emperor | Gilded Strength (self +30% Atk) | Flowing Slash (glimmer at 5 BP) | Bonecrusher (glimmer at 5 BP) |
| Noel | +30% P.Atk / phys damage buff | Salamander Claw | 1★ provoke + counter |
| Rikku | Concoct: Trio of 9999 | Concoct: Full Defense | Concoct: Shockwave Mine |
| Rocbouquet | 4★ priority heal + cleanse | Lantern skill (-2 shields, 20% Atk down) | 5★ AoE Lightning |
| Levina EX2 | 2★ front-row ultimate gauge fill | 5★ front row +15% Atk / Dagger / Crit damage | 2★ 10% Def down + Dagger Fragility |
| Aviete | Advent of Simurgh (revive) | Medica III | Advent of Lutiya |
| Auron | Sentinel | Cover | Subjugation |

**Ultimates and EX skills**

| Unit | Ultimate | EX skill |
|---|---|---|
| Final Empress | Crimson Flare (**Superburst**) | 3 hits with all 3 Techniques, +500k Damage Limit (3 uses) |
| Final Emperor | 6x Sword, crits 1.5x (**Superburst**, Damage Limit +300k) | AoE 6 hits, shaves shields (no broken enemy, 2 uses) |
| Noel | Red Dragon Wave (**Superburst**) | Provoke + block + counter (turn 3+, 2 uses) |
| Rikku | Supreme Miracle Cure (**Backsurge**) | Ailment Master: allies regain 1 ultimate + 1 EX (once) |
| Rocbouquet | Passion Perfume (**Backsurge**, +1 BP recovery for all) | -10 shields on all foes, Def down 30% with Rancor (2 uses) |
| Levina EX2 | Dolce Vita (Backsurge) | **Seduzione**: -1 shield; if the boss is broken, the break lasts 1 more turn (once) |
| Aviete | Sacred Tree's Grace (**Backsurge**, +50% potency, +50k Damage Limit) | — |
| Auron | Seigokuryu (Superburst) | AoE debuffs (turn 3+) |

---

## How to play

### Turn 1: setup (5 actions)

| Column | Who acts | Action |
|---|---|---|
| 3 | **Aviete** (back row) | **Ultimate by Backsurge**. She starts with 2 bars. Heals, buffs the front row, +50% potency |
| 3 | **Noel** (front, still acts) | **Atk buff**, boosted so it lasts until the break |
| 4 | Swap **Auron** in | **Sentinel** (acts first). Covers the front row for 2 turns, even after he swaps back |
| 1 | Final Empress | **4★ Fire/Wind/Light** to collect Techniques |
| 2 | Final Emperor | **Gilded Strength**, boosted so it lasts through the break |

### Turn 2: setup

| Column | Who acts | Action |
|---|---|---|
| 4 | Swap **Rikku** back in | **Full Defense** with 1+ BP: front row +30% Atk/Crit, +100k Damage Limit |
| 1 | Final Empress | **3★ AoE** for shields, or **2★ Def buff** if the boss hits hard |
| 2 | Final Emperor | **Flowing Slash at 5 BP** (glimmer 1). If short on BP, bank it |
| 3 | Noel | **Bank BP** for a Max Boost Salamander Claw (provoke if the boss can be provoked) |

### Shield push: until the boss is 1 turn from breaking

Shield damage, best first:

1. **Rocbouquet EX** (swap in for Final Empress): -10 shields on all foes. Keep one use for the second break.
2. **Final Emperor EX** (acts first): 6 hits, removes 1 extra shield.
3. **Rocbouquet's Lantern skill**: -2 shields on all foes.
4. **Rikku's Shockwave Mine**: 3 hits plus Def down.

Also during the push:

- **Final Emperor: glimmer Bonecrusher at 5 BP** (glimmer 2). With his Lantern passive, two glimmered skills give the front row a one-time full-HP revive.
- **Rikku: keep spending BP** so her gauge reaches **200%** for Backsurge.

### The turn before the break

| Column | Who acts | Action |
|---|---|---|
| 4 | Swap **Auron** in | **Cover** (acts first) |
| 4 | **Rikku** (back row) | **Ultimate by Backsurge**: 100% potency + 200k Damage Limit for 3 turns, heal, revive, BP +1 |
| 2 | Swap **Levina** in | **2★ gauge fill at Max Boost**: front row +200%, so Empress and Noel can **Superburst** on the break |
| 1 | **Rocbouquet** (back row) | **Passion Perfume by Backsurge** if she has 200%, so Final Empress still acts. Otherwise swap her in |
| 3 | Noel | Keep banking BP |

> If Rikku isn't at 200% yet, keep her in front and cast her ultimate normally, and skip Auron this turn.

### Break turn 1: burst

| Unit | Action |
|---|---|
| — | Swap **Rikku** and **Final Emperor** back to the front |
| **Rikku** | **Trio of 9999** (acts first). Every front-row ally's next 2 hits get +999,999 Damage Limit |
| **Noel** | **Salamander Claw at Max Boost**: one hit with +1M skill cap plus Trio, double potency under his buff |
| **Final Empress** | **Crimson Flare Superburst** (6 hits with 3 Techniques), or her **EX** |
| **Final Emperor** | **Ultimate** (Superburst if he reached 200%) or glimmered Bonecrusher |

### Break turn 2: burst + extend

| Unit | Action |
|---|---|
| **Levina** (swap in for Final Emperor) | **Seduzione** (acts first): the boss is still broken, so the break lasts **1 more turn** |
| **Noel** | **Red Dragon Wave Superburst**, or Salamander Claw at Max Boost |
| **Final Empress** | Whichever of **EX / Crimson Flare** she didn't use on turn 1 |
| **Rikku** | **Full Defense** or **Shockwave Mine** refresh |

> **Don't use Rikku's second Trio of 9999 here.** She can use it only twice per battle; save it for the next break.

### Break turn 3: the extra turn from Seduzione

| Unit | Action |
|---|---|
| **Final Emperor** (swap back in) | **Ultimate** (Superburst if at 200%) or glimmered skills |
| **Noel** | **Salamander Claw at Max Boost** |
| **Final Empress** | **EX** (3 uses per battle) |

> **Alternative finisher:** if the boss sits at **exactly 1 shield**, use Seduzione to break it. It acts first, so that whole turn counts as break turn 1, and the break still gets its extra turn.

### After the break

- The boss **acts first** once it recovers. If it hits single targets hard, refresh **Auron's Cover** (acts first).
- **Rikku's EX (Ailment Master)**, at 9+ Concoct pt: every other ally gets back **1 ultimate use and 1 EX use**, including Rocbouquet's -10-shield EX, Final Emperor's EX, Final Empress's EX and **Seduzione**.
- Rikku's EX resets her to **0 Concoct pt**. Rebuild to **9+** before the next break: +1 per skill, +3 with a 3-BP skill.
- **Heal** with Rocbouquet's 4★ (reaches all allies while Rancor is up) or Aviete's Medica III. Use **Advent of Simurgh** before a big AoE.

### Second break

Repeat the shield push with the refunded EX uses and Levina's gauge fill. Open the break with Rikku's
**second Trio of 9999**, then use **Seduzione** again on break turn 2.

---

## Buff stacking

| What | Sources | Cap |
|---|---|---|
| **Atk Up** | Rikku Full Defense 30%, Levina 15%, Noel / Emperor self 30% | **60%** while Rikku is front with 6+ points |
| **Def Down** | Rikku Shockwave Mine 30%, Roc EX 30% (Rancor), glimmered Bonecrusher 30%, Levina 10% | **50%** |
| **Damage Limit** | Rikku passive +100k, Full Defense +100k, ultimate +200k, Trio +999,999 (2 hits); Roc ultimate up to +100k; Aviete Overcharge +50k | — |
| **Potency Up** | Rikku ultimate 100% (3 turns), Roc ultimate 100% (1 turn), Aviete Overcharge 50% (turn 1) | **Doesn't stack**: don't overlap Rikku's and Roc's |
| **Superburst** | Damaging ultimates at 200% gauge (Empress, Noel, Emperor) | About 1.5x damage |

Buffs and debuffs take effect from the **next** unit's turn, so cast them the turn **before** the burst.
Trio of 9999 and Seduzione work on break turns because they act first.

---

## Survival tools

- **Auron's Sentinel and Cover**: take single-target hits for the front row, even from the back row.
- **Final Emperor**: one-time front-row full-HP revive after 2 glimmered skills (Lantern passive).
- **Aviete's Advent of Simurgh**: front-row auto-revive, 2 uses.
- **Rikku's ultimate**: full heal, revives, barrier, and an auto-revive at 35% HP.
- **Rocbouquet's 4★**: acts first, heals and cleanses all allies while Rancor is up.

---

## Watch out for

- **Auron and Rikku share column 4.** Every turn Auron is in front, Rikku's Damage Limit and 60% Atk cap are off. Only bring him in when cover is needed.
- **Levina and Final Emperor share column 2.** Her gauge fill and Seduzione each take his turn.
- **Rikku's EX resets her points to 0.** Trio of 9999's big bonus, her passive and Shockwave Mine's 50% cap all need 9+ points.
- **Potency Up doesn't stack.** Use Rocbouquet's ultimate for Rancor, Damage Limit and BP, and Rikku's for potency.
- **Cover blocks Auron's healing.** Undying keeps him at 1 HP, so time heals around it.

---

## Lantern unlock order

1. **Final Emperor**: front-row revive after 2 glimmered skills.
2. **Rocbouquet**: the -2-shield skill used in this loadout.
3. **Final Empress**: extra hit whenever a front-row ally hits a weakness.
4. **Noel**: front row +15% P.Def and physical resistance.
5. **Levina EX2**, then **Rikku** (no source has Rikku's Lantern text yet).

---

## To verify in game

- [x] Seduzione extends the break by 1 turn (GL text, confirmed 2026-12-20).
- [x] Rikku's ultimate works from the back row at ultimate Lv10 with Overcharge (confirmed 2026-12-20).
- [ ] How fast Rikku's and Rocbouquet's gauges reach 200% during the shield push.
- [ ] Does Superburst stack with Potency Up (Rikku's ultimate), or count as the same effect?
- [ ] Starting BP and BP per turn, to pin down exactly which turn each glimmer and Max Boost happens.

Update this file and `data/teams/manual-saga-ffx.yaml` together after each test run.
