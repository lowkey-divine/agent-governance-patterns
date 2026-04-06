# Governance Patterns for LangGraph

In LangGraph, governance IS the graph. Each property maps to a node.

## How LangGraph Does Governance

| LangGraph Primitive | Governance Property | What to Add |
|--------------------|-------------------|-------------|
| State schema fields | Identity | Agent ID, role, scope in `GovernedState` |
| Conditional edges | Restraint | Route to `pass` or `refuse` based on governance check |
| Graph nodes | Accountability | `log_decision` and `log_refusal` nodes |
| State persistence | Memory | Save governance memory after every execution |
| State + checkpointer | Charter | Charter hash in state for drift detection |

## The Governance Graph

```
START -> load_charter -> governance_check -> [pass] -> agent_node -> log_decision -> END
                                          -> [refuse] -> log_refusal -> END
```

The conditional edge at `governance_check` is the refusal point. The agent never sees a query that governance has already refused.

## Quick Start

```bash
pip install -r requirements.txt
python governed_agent.py       # see it run
pytest test_governance.py -v   # 12 tests, all five properties
```

## What the Example Demonstrates

`governed_agent.py` executes the governance graph sequentially. In production with LangGraph, this would be a compiled `StateGraph` with `add_node()` and `add_conditional_edges()`. The governance nodes are purely deterministic - they don't need an LLM. Only the agent node calls the model.

This means governance adds zero latency to the LLM call. The refusal check, decision logging, and memory persistence all happen in the graph around the model, not inside it.

## Why Would You Want Your Agent to Refuse?

An agent that cannot refuse is an agent you cannot trust. When a research agent declines to give financial advice, it is not being limited - it is demonstrating that it knows what it is.

These patterns implement three refusal categories. The [full taxonomy has six](https://evoked.dev/products/agent-restraint-specification).
