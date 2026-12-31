# Guide template

Copy into `docs/<short-name>.md`. Worked examples: `docs/shadow-of-twin-worlds.md`, `docs/aoi-island.md`.

```markdown
# <Boss name> (<which fight>)

Strategy guide for our roster. The data copies used by the MCP tools are
[`data/bosses/<id>.yaml`](../data/bosses/<id>.yaml) (boss) and
[`data/teams/<team-id>.yaml`](../data/teams/<team-id>.yaml) (team). Update them together.

**Status:** theorycraft ... / cleared on <date>.
**Last updated:** <date>.
**Assumes:** Blessing of the Lantern and Overcharge unlocked for every unit; A0 (3 battle slots).

**Which fight:** <quest / location / level, and how it differs from similar fights>.

---

## The fight in 30 seconds
- 4-6 bullets: HP/shields, weaknesses, the one gimmick that decides the fight, the break plan.

## Boss data
| Part | HP | Shields | Speed | Notes |
Weakness table (and rotation sets if any). Mechanic table: | Mechanic | What happens | Answer |
For stance/counter bosses: an icon table (| Her buff says | Meaning | What you do |).

## Team
| Column | Front (acts) | Back (swap in) |
Why it works (3-4 bullets). Substitutes (one line).

### Skill loadouts
| Unit | Slot 1 | Slot 2 | Slot 3 |

### Gear
| Unit | Weapon | Accessories | Pet | Easier alternatives |

## How to play
One section per turn/phase: ### Turn N: <goal>, then | Unit | Action | with the action in bold.
Blockquote (>) warnings for the mistake that loses the run.

## Emergency answers
| Problem | Fix |

## Sources
Linked list: wiki, NiaDB, Reddit threads (with usernames).

## To verify in game
- [ ] One checkbox per unconfirmed assumption.
```
