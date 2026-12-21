# Side Solistia true final boss: Shadow of Twin Worlds

Strategy guide for our roster. The data copies used by the MCP tools are
[`data/bosses/story-shadow-of-twin-worlds.yaml`](../data/bosses/story-shadow-of-twin-worlds.yaml) (boss) and
[`data/teams/story-shadow-of-twin-worlds-owner.yaml`](../data/teams/story-shadow-of-twin-worlds-owner.yaml) (team).
Update them together.

**Status:** **cleared on the first attempt** (2026-12-21) with this team, even with a few deviations from the plan.
**Last updated:** 2026-12-21.
**Assumes:**
- **Blessing of the Lantern:** unlocked for every unit.
- **Overcharge:** unlocked for every unit.
- **Awakening:** all units at A0, so 3 battle skill slots each.

---

## The fight in 30 seconds

- **Three targets:** the **Shadow** in the middle (8.9M HP, 16 shields) is the one you have to kill. **Lucian** (29 shields) and **Lyblac** (25 shields) sit on either side.
- **Sail must be in your party.**
- The Shadow **can't be hurt** until **both Lucian and Lyblac are broken**. Break them **on the same turn**.
- Then **break the Shadow on the next turn**. That keeps Lucian and Lyblac broken one extra turn.
- The Shadow **halves the Damage Limit of multi-hit attacks**, so damage it with **single big hits**.
- **Don't damage Lucian and Lyblac.** At 10% HP they heal to full and get extra actions.
- You have **4 turns** after each veil to break the Shadow, or it hits the front row once per BP it holds.

---

## Boss data

| Part | HP | Shields | Speed | Notes |
|---|---|---|---|---|
| **Shadow of Twin Worlds** | 8,888,888 | 16 | 301 | Main target. Untouchable until both twins break |
| **Lucian** | 1,224,300 | 29 | 438 | Undying + Light locked until broken |
| **Lyblac** | 1,224,300 | 25 | 552 | Undying + Light locked until broken |

**Weaknesses.** All three start with set A. After every break they each re-roll one of these sets:

| Set | Weapons | Elements |
|---|---|---|
| A (start) | Sword, Polearm, Axe, Staff | Ice, Light |
| B | Sword, Polearm, Staff | Fire, Lightning, Wind |
| C | Polearm, Axe, Staff | Ice, Lightning, Light |
| D | Sword, Axe | Fire, Ice, Wind, Light |

None of the three can be given a new weakness: implant effects don't work in this fight.

### What the boss does

| Mechanic | What happens | Answer |
|---|---|---|
| **Veil of Darkness** | At the start and after each recovery, the Shadow takes no damage and all its weaknesses are locked | Break **both twins**. The veil lifts; the multi-hit Damage Limit cut stays |
| **Countdown → Release** | 4-turn countdown, then Light damage to the front row once per Shadow BP; 11+ BP also hits the back row | Break the Shadow within 4 turns |
| **Twins feed the Shadow** | Each twin with 1+ BP can give the Shadow 3 BP | Keep breaking them; a bigger Shadow BP means a bigger Release |
| **10% HP regen** | A twin at 10% HP or less heals to full and gains actions (2, then 3) | Hit the twins' **shields, not their HP**. No AoE nukes during the break |
| **Homme Fatale** (Lucian, full BP) | Overkills one traveler | Break him before full BP; keep revives ready |
| **Femme Fatale** (Lyblac, full BP) | Heavy front-row hit plus Comatose and -stats | Break her before full BP; cleanse after |
| **Ailments** | Comatose, Silence, Sleep, Charm, Stun, Paralysis, seals on physical and elemental attacks | Rikku's ultimate (5-turn immunity), Shana's Rehabilitate at Max Boost |
| **Terror Howl** | Swaps your rows; units hit and acting after it lose their turn | Keep useful units in the back row too |
| **Wave of Nothingness** | Strips buffs and regen from the front row | Recast buffs the turn before the burst |
| **Below 70% / 40% HP** | Clears its debuffs, heals 2%, gains BP; below 40% it absorbs HP from its parts and gets +15% damage | Finish it within 2 break windows |

---

## Team

| Column | Front (acts) | Back (swap in) |
|---|---|---|
| 1 | **Rocbouquet**: main breaker (EX -10 shields to all foes) | **Auron**: cover, single big hits |
| 2 | **Final Emperor**: breaker (EX), single-target damage | **Sail**: required; revives, single hits |
| 3 | **Noel**: Shadow damage (Salamander Claw), AoE shields | **Shana**: cleanse (Comatose / Silence) |
| 4 | **Rikku**: Damage Limit, ailment immunity, shield chip | **Aviete**: turn-1 ultimate, revives |

Changes from our main team: **Sail** (required) and **Shana** (cleanse) come in; **Final Empress** and **Levina EX2** sit out.

### Skill loadouts

| Unit | Slot 1 | Slot 2 | Slot 3 |
|---|---|---|---|
| Rocbouquet | Lantern skill (-2 shields to all foes) | 4★ priority heal + cleanse | 5★ AoE Lightning |
| Final Emperor | Gilded Strength | Flowing Slash (glimmer: AoE 4 hits) | Bonecrusher (glimmer: single 4 hits, -30% P.Def) |
| Noel | +30% Atk buff | Salamander Claw | 5★ AoE 5x Sword (10 hits at Max Boost) |
| Rikku | Trio of 9999 | Full Defense | Lightning Shock (shaves shields without a weakness) |
| Auron | Sentinel | Cover | Shooting Star (single hit) |
| Sail | Drum of Life (revive + 50% gauge) | Spirited Flash (AoE 2 hits) | Hachimonjikuzure (single hit) |
| Shana | Rehabilitate (All) | Cura Salute | Triple Windbolt Gash (AoE 3 hits) |
| Aviete | Advent of Simurgh | Medica III | Advent of Lutiya (AoE Ice) |

**EX skills that matter most:** Rocbouquet's EX (-10 shields to all foes, 2 uses) and Final Emperor's EX (acts first; 6 hits on all foes, 1 extra shield; only while nothing is broken).

---

## How to play

### Turn 1: start shaving the twins

| Column | Who acts | Action |
|---|---|---|
| 4 | **Aviete** (back row) | **Ultimate by Backsurge** (she starts with 2 bars) |
| 4 | **Rikku** (front, still acts) | **Full Defense** with 1+ BP |
| 2 | Final Emperor | **EX** (acts first): 6 hits on the twins |
| 1 | Rocbouquet | **EX**: twins -10 shields each |
| 3 | Noel | **5★ AoE** (Sword is a weakness in set A) |

> Target the twins only. Hits on the veiled Shadow do nothing.

### Turn 2: break both twins

| Unit | Action |
|---|---|
| **Final Emperor** | **EX #2** (acts first) |
| **Rocbouquet** | **EX #2** (-10 each) or her **Lantern skill** (-2), to finish **both** twins this turn |
| **Rikku** | **Ultimate**: cures ailments, **5 turns of immunity**, barrier, auto-revive, 100% potency + 200k Damage Limit for 3 turns |
| **Noel** | **5★ AoE** if a twin still has shields, otherwise his **Atk buff** |

Once both twins break, the veil lifts. Use any hits left this turn to bring the **Shadow down to 1-3 shields, without breaking it**.

> If only one twin breaks, break the other one **before the first recovers**.

### Turn 3: break the Shadow, then burst

| Unit | Action |
|---|---|
| **First non-priority actor** | Remove the Shadow's last shields: **Rikku's Lightning Shock**, otherwise **Noel's 5★ AoE** |
| **Noel** | **Salamander Claw at Max Boost** (one hit, so the Damage Limit cut doesn't apply) |
| **Final Emperor** | **Glimmered Bonecrusher** or **ultimate** (Superburst at 200%) |
| **Auron** (swap in for Rocbouquet) | **Shooting Star** (one hit) or **Seigokuryu** |

### Turn 4: second broken turn

| Unit | Action |
|---|---|
| **Rikku** | **Trio of 9999** (acts first): every front-row ally's next 2 hits get +999,999 Damage Limit |
| **Noel** | **Salamander Claw at Max Boost** |
| **Auron** | **Seigokuryu Superburst** or Shooting Star |
| **Final Emperor** | Ultimate or glimmered Bonecrusher |
| **Rocbouquet** (back row) | **Passion Perfume by Backsurge** if she's at 200% (Auron still acts) |

> **No AoE nukes while the twins are broken.** Noel's ultimate is AoE: save it.

### After the Shadow recovers

- The **veil returns**, all three **re-roll weaknesses**, and a **new 4-turn countdown** starts.
- **Rikku's EX**: refunds **one Rocbouquet EX and one Final Emperor EX**, plus everyone's ultimate.
- **Shana** (swap in for Noel): **Rehabilitate at Max Boost** if Comatose, Silence or Sleep landed.
- **Auron's Cover** before a twin's single-target attack. **Aviete's Simurgh** or **Sail's Drum of Life** for revives.
- Recast **Full Defense, Gilded Strength and Noel's buff** if Wave of Nothingness removed them.

### Second cycle

Repeat: refunded Rocbouquet EX and Final Emperor EX on the twins. Then AoE shaving that matches the rolled set:

| Weakness in the new set | Best shavers |
|---|---|
| Sword | Noel 5★, Sail Spirited Flash, Final Emperor glimmered Flowing Slash |
| Axe | Shana Triple Windbolt Gash (6 hits at full SP) |
| Staff, Polearm | Final Emperor (exploits every weapon) |
| Ice | Aviete's Advent of Lutiya |
| Lightning, Wind | Shana, Rocbouquet 5★ |
| Any | Rocbouquet's Lantern skill (-2), Rikku's Lightning Shock |

Break both twins, then the Shadow, then burst. Rikku's second Trio of 9999 needs **9+ Concoct points** again.
Aim to finish the Shadow in **2 break windows**.

---

## Emergency answers

| Problem | Fix |
|---|---|
| Comatose / Silence / Sleep on the front row | Shana **Rehabilitate (All) at Max Boost** |
| Physical or Magic Seal on attackers | Swap them out; use units that aren't sealed |
| A twin close to full BP | Break it now, even if that spoils the timing |
| A twin close to 10% HP | No AoE damage this turn |
| Ally dead | Sail **Drum of Life** (3 uses, also +50% ultimate gauge), Aviete **Simurgh** |
| Everything went wrong | **Restart** instead of paying rubies to revive (Reddit advice) |

---

## Sources

- [Fandom wiki: Shadow of Twin Worlds](https://octopathtraveler.fandom.com/wiki/Shadow_of_Twin_Worlds) (mechanics, weakness sets, Lucian and Lyblac pages)
- NiaDB enemy pages: [Shadow](https://meowdb.com/db/octopath-traveler-cotc/enemies/shadow-of-twin-worlds), [Lucian](https://meowdb.com/db/octopath-traveler-cotc/enemies/lucian), [Lyblac](https://meowdb.com/db/octopath-traveler-cotc/enemies/lyblac-2) (HP, shields, skills)
- Reddit: [u/Winter_Code2286's clear](https://www.reddit.com/r/OctopathCotC/comments/1t0w1t9/my_strategy_against_side_solistia_true_final_boss/), [help thread](https://www.reddit.com/r/OctopathCotC/comments/1sbcnli/really_need_a_big_help_for_the_true_final_boss/), [u/mr-boof's tip](https://www.reddit.com/r/OctopathCotC/comments/1sckuz8/team_for_ss_final_chapter_and_epilogue/)

---

## To verify in game

- [ ] Do Rocbouquet's EX and Final Emperor's EX break both twins by turn 2?
- [ ] Does Final Emperor's EX take 1 shield per hit plus 1 extra, or 2 per hit?
- [ ] Is the boss immune to provoke? (Only matters if Noel swaps his 5★ AoE for provoke.)
- [ ] Sail's in-fight kit and the "Dawn engraving" buff.
- [ ] How much Rikku's Pineapple follow-ups drain the twins' HP during the burst.
