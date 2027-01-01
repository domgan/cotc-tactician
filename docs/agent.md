# The planning agent

`cotc-tactician plan` plans a boss fight from the terminal. It is also a small, complete example of
[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview). The code is in `src/agent/`.

**Using Cursor? You don't need this.** Claude there already does the planning with the MCP tools. The agent is for planning
without Cursor, and for learning how such an agent works.

## Try it

```bash
uv sync --extra agent
export ANTHROPIC_API_KEY="your-key"
export COTC_MODEL="anthropic:model-name"   # or openai:..., google_genai:...
uv run cotc-tactician plan --boss arena-tikilen
```

- The key comes from the model provider and is billed separately from Cursor.
- One try sends roughly 15,000 to 35,000 tokens, and a plan can take up to 3 tries.
- `--extra agent` alone removes other extras you installed. Use `uv sync --all-extras` to keep everything.
- Other providers work too, with their own package. For a local model: `uv pip install langchain-ollama` and
  `COTC_MODEL="ollama:model-name"`. It needs a large context window.

## Why a graph?

A single model call gives one answer, right or wrong. This agent's answer goes through a check first, and mistakes go back to
the model:

```mermaid
flowchart TD
    research[research] --> draft[draft]
    draft --> check[check]
    check -->|"mistakes, fewer than 3 tries"| draft
    check -->|"no mistakes, or 3 tries used"| review[review]
    review -->|you ask for changes| draft
    review -->|you accept| finish[end]
```

| Step | What it does | Uses the model? |
|---|---|---|
| **research** | Collects the boss, example teams and kits of units you own | No |
| **draft** | Writes the team and turns | **Yes** |
| **check** | Runs the plan checker | No |
| **review** | Pauses and waits for you | No |

Only one step uses the model. The rest is normal code, so the rules are checked the same way every time.

## The four ideas in LangGraph

All of them are in `src/agent/graph.py`.

**1. State** is a dictionary that every step can read. Ours is `AgentState`: the boss, the collected data, the last draft, the
check result and the number of tries.

**2. Nodes** are the steps. A node is a function that gets the state and returns only what changed:

```python
def _check(self, state):
    check = check_plan(plan, ...)
    return {"check": check, "problems": check["errors"]}
```

**3. Edges** connect the steps. A conditional edge is a function that picks the next one. This single line is the loop:

```python
def _after_check(self, state):
    return "draft" if state["problems"] and state["tries"] < MAX_TRIES else "review"
```

**4. Interrupts and checkpoints** make the pause possible. `interrupt(...)` stops the graph and hands the plan to the command.
A checkpointer has saved the state, so `Command(resume=...)` continues from there with your answer. We keep checkpoints in
memory, so closing the terminal ends the session.

## What it can't do

- **It doesn't know if a plan wins.** The checker finds plans that can't be played. Damage, survival and turn order are yours to
  judge, and the output lists what wasn't checked.
- **After 3 tries it shows the plan with its remaining mistakes**, clearly marked.
- It gets at most 20 units, chosen by the example teams and the boss's weaknesses. Want another unit? Ask for it in the review;
  if its kit wasn't included, the model has to say so.

## Ideas to try yourself

1. Change `MAX_TRIES` and see how often the third try helps.
2. Add a node after `check` that compares the plan with an example team.
3. Replace `InMemorySaver` with a SQLite checkpointer, so a session survives closing the terminal.

Tests in `tests/test_agent.py` use a scripted model, so you can experiment without paying for calls.
