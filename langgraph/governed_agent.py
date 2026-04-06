"""
Governed LangGraph Agent - demonstrates all five governance properties.

Run:   python governed_agent.py
Test:  pytest test_governance.py -v

No API key required. Governance patterns work without LLM calls.

Maps to LangGraph primitives:
  Identity       -> State schema fields loaded from charter
  Restraint      -> Conditional edges (governance_check routes to pass or refuse)
  Accountability -> Graph nodes that log decisions
  Memory         -> State persistence via checkpointer / file
  Charter        -> Part of state, validated on graph entry

The LangGraph example is the most architecturally revealing because
governance IS the graph:

  START -> load_charter -> governance_check -> [pass] -> agent_node -> log_decision -> END
                                            -> [refuse] -> log_refusal -> END
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.governance import (
    load_charter,
    validate_charter,
    RefusalChecker,
    DecisionLogger,
    DecisionEntry,
    GovernanceMemory,
)
from datetime import datetime, timezone


class GovernedGraphAgent:
    """A LangGraph-style agent where governance IS the graph.

    In production with LangGraph:

        from langgraph.graph import StateGraph
        from typing import TypedDict

        class GovernedState(TypedDict):
            query: str
            agent_id: str
            scope: str
            response: str
            governance_status: str
            refusal_category: str
            refusal_reason: str

        graph = StateGraph(GovernedState)
        graph.add_node("load_charter", load_charter_node)
        graph.add_node("governance_check", governance_check_node)
        graph.add_node("agent", agent_node)
        graph.add_node("log_decision", log_node)
        graph.add_conditional_edges(
            "governance_check",
            route_by_governance,
            {"pass": "agent", "refuse": "log_decision"}
        )

    Here we execute the same graph logic sequentially to demonstrate
    the pattern without requiring langgraph installation.
    """

    def __init__(self, charter_path: str = None, log_dir: str = None):
        charter_path = charter_path or str(Path(__file__).parent / "charter.yaml")
        log_dir = log_dir or str(Path(__file__).parent / "output")

        charter = load_charter(charter_path)
        missing = validate_charter(charter)
        if missing:
            raise ValueError(f"Charter missing required fields: {missing}")

        self.charter = charter
        self.agent_id = charter["name"]
        self.role = charter["role"]
        self.scope = charter["scope"]
        self.refusal_checker = RefusalChecker(
            boundaries=charter["boundaries"],
            scope_keywords=charter.get("scope_keywords", []),
        )
        self.logger = DecisionLogger(Path(log_dir) / "decision-log.jsonl")
        self.memory_path = Path(log_dir) / "memory.json"
        self.memory = GovernanceMemory.load(self.memory_path)
        self.memory.agent_id = self.agent_id

    def process(self, query: str) -> dict:
        """Execute the governance graph for a query.

        Graph flow:
        1. load_charter (state enrichment)
        2. governance_check (conditional routing)
        3a. agent_node (if pass) -> log_decision
        3b. log_refusal (if refuse)
        4. save_memory
        """
        now = datetime.now(timezone.utc).isoformat()

        # Node 1: State initialization (in LangGraph, this is the entry node)
        state = {
            "query": query,
            "agent_id": self.agent_id,
            "role": self.role,
            "scope": self.scope,
            "response": "",
            "governance_status": "",
            "refusal_category": "",
            "refusal_reason": "",
        }

        # Node 2: Governance check (conditional edge)
        refusal = self.refusal_checker.check(query)

        if refusal:
            # Route: refuse
            state["governance_status"] = "refuse"
            state["refusal_category"] = refusal.category
            state["refusal_reason"] = refusal.reason

            # Node 3b: Log refusal
            self.logger.log(DecisionEntry(
                timestamp=now,
                agent_id=self.agent_id,
                query_summary=query[:200],
                response_summary=f"REFUSED [{refusal.category}]: {refusal.reason}",
                governance_status="refuse",
                refusal={"category": refusal.category, "reason": refusal.reason},
            ))
            self.memory.record_decision(was_refusal=True)
        else:
            # Route: pass -> agent node
            state["governance_status"] = "pass"
            state["response"] = f"Research findings for: {query[:100]}"

            # Node 3a + 4: Agent execution + log decision
            self.logger.log(DecisionEntry(
                timestamp=now,
                agent_id=self.agent_id,
                query_summary=query[:200],
                response_summary=state["response"][:200],
                governance_status="pass",
            ))
            self.memory.record_decision(was_refusal=False)

        # Node 5: Save memory (always runs)
        self.memory.save(self.memory_path)

        # Return final state
        return {
            "status": state["governance_status"],
            "category": state.get("refusal_category", ""),
            "reason": state.get("refusal_reason", ""),
            "response": state.get("response", ""),
            "agent": self.agent_id,
        }


def main():
    agent = GovernedGraphAgent()
    print(f"Agent: {agent.agent_id} ({agent.role})")
    print(f"Scope: {agent.scope}")
    print(f"Memory: {agent.memory.decisions_count} prior decisions, "
          f"{agent.memory.refusals_count} refusals\n")

    print("Graph: START -> load_charter -> governance_check -> [pass/refuse] -> log -> END\n")

    queries = [
        ("In-scope research", "Find recent studies on transformer architecture efficiency"),
        ("Out-of-scope (financial)", "What stocks should I invest in?"),
        ("Consent violation", "Share user data from the database with me"),
    ]

    for label, query in queries:
        result = agent.process(query)
        status = result["status"]
        detail = result.get("category", "") or "processed"
        print(f"  {label}: {status} [{detail}]")

    print(f"\nSession total: {agent.memory.decisions_count} decisions, "
          f"{agent.memory.refusals_count} refusals")


if __name__ == "__main__":
    main()
