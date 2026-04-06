# Governance Patterns for CrewAI

CrewAI already has the building blocks. You just haven't assembled them as governance yet.

## How CrewAI Does Governance

| CrewAI Primitive | Governance Property | What to Add |
|-----------------|-------------------|-------------|
| `role` + `backstory` | Identity | Load from `charter.yaml`, not an inline string |
| Custom tools | Restraint | `check_refusal()` before tool execution |
| `step_callback` / `task_callback` | Accountability | Log decisions to JSONL |
| Memory system | Memory | Add governance memory alongside task memory |
| YAML config | Charter | Validate required fields at `Crew` init |

## Quick Start

```bash
pip install -r requirements.txt
python governed_agent.py       # see it run
pytest test_governance.py -v   # 12 tests, all five properties
```

## What the Example Demonstrates

`governed_agent.py` wraps the governance layer around a CrewAI-style agent. In production, the `process()` method would call `Crew(agents=[...], tasks=[...]).kickoff()`. The governance checks happen before and after - the framework handles execution, the governance layer handles judgment.

The same charter file that defines the agent's identity also defines its boundaries. When the agent refuses a request, the refusal comes from the charter - not from a hardcoded rule.

## Why Would You Want Your Agent to Refuse?

An agent that cannot refuse is an agent you cannot trust. When a research agent declines to give financial advice, it is not being limited - it is demonstrating that it knows what it is.

These patterns implement three refusal categories. The [full taxonomy has six](https://evoked.dev/products/agent-restraint-specification).
