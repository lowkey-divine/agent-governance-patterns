# Governance Patterns for Pydantic AI

Pydantic AI's type system makes governance enforceable at the compiler level.

## How Pydantic AI Does Governance

| Pydantic AI Primitive | Governance Property | What to Add |
|----------------------|-------------------|-------------|
| `RunContext` + typed deps | Identity | `GovernanceDeps` dataclass carries charter |
| Tool checks via deps | Restraint | `check_refusal()` using `ctx.deps` in every tool |
| `result_validator` | Accountability | Log every response through a validator |
| `deps.memory` | Memory | `GovernanceMemory` loaded into deps |
| `@agent.instructions` | Charter | Dynamic instruction renders charter into system prompt |

## Quick Start

```bash
pip install -r requirements.txt
python governed_agent.py       # see it run
pytest test_governance.py -v   # 12 tests, all five properties
```

## What the Example Demonstrates

`governed_agent.py` uses a `GovernanceDeps` dataclass as the single object that threads governance through the entire agent lifecycle. In Pydantic AI, this is passed to every tool and validator via `RunContext[GovernanceDeps]`. The type system enforces that governance is always available - you can't accidentally skip it.

This is the key Pydantic AI advantage: governance isn't a convention you hope people follow. It's a type constraint the system enforces.

## Why Would You Want Your Agent to Refuse?

An agent that cannot refuse is an agent you cannot trust. When a research agent declines to give financial advice, it is not being limited - it is demonstrating that it knows what it is.

These patterns implement three refusal categories. The [full taxonomy has six](https://evoked.dev/products/agent-restraint-specification).
