"""
Governed CrewAI Agent - demonstrates all five governance properties.

Run:   python governed_agent.py
Test:  pytest test_governance.py -v

No API key required. Governance patterns work without LLM calls.

Maps to CrewAI primitives:
  Identity     -> agent role + backstory (loaded from charter.yaml, not inline)
  Restraint    -> tool-level refusal checks (pre-tool execution)
  Accountability -> step_callback / task_callback (decision logger)
  Memory       -> CrewAI memory + governance memory file
  Charter      -> YAML config loaded and validated at Crew init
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


class GovernedResearchAgent:
    """A CrewAI-style agent with governance built in.

    In production, the process() method would invoke CrewAI's Agent and Task:

        from crewai import Agent, Task, Crew
        agent = Agent(role=charter["role"], goal=charter["scope"], ...)
        task = Task(description=query, agent=agent)
        result = Crew(agents=[agent], tasks=[task]).kickoff()

    Here, governance is demonstrated without requiring an API key.
    The governance layer wraps the framework - it works the same way
    whether the inner call is CrewAI, a direct API call, or a stub.
    """

    def __init__(self, charter_path: str = None, log_dir: str = None):
        charter_path = charter_path or str(Path(__file__).parent / "charter.yaml")
        log_dir = log_dir or str(Path(__file__).parent / "output")

        # Property 5: Charter - load and validate the governance document
        self.charter = load_charter(charter_path)
        missing = validate_charter(self.charter)
        if missing:
            raise ValueError(f"Charter missing required fields: {missing}")

        # Property 1: Identity - from the charter, not hardcoded
        self.agent_id = self.charter["name"]
        self.role = self.charter["role"]
        self.scope = self.charter["scope"]

        # Property 2: Restraint - refusal checker built from charter boundaries
        self.refusal_checker = RefusalChecker(
            boundaries=self.charter["boundaries"],
            scope_keywords=self.charter.get("scope_keywords", []),
        )

        # Property 3: Accountability - every decision logged
        self.logger = DecisionLogger(Path(log_dir) / "decision-log.jsonl")

        # Property 4: Memory - persists across sessions
        self.memory_path = Path(log_dir) / "memory.json"
        self.memory = GovernanceMemory.load(self.memory_path)
        self.memory.agent_id = self.agent_id

    def process(self, query: str) -> dict:
        """Process a query through governance checks.

        Returns a dict with 'status' ('pass' or 'refuse') and details.
        """
        now = datetime.now(timezone.utc).isoformat()
        refusal = self.refusal_checker.check(query)

        if refusal:
            self.logger.log(DecisionEntry(
                timestamp=now,
                agent_id=self.agent_id,
                query_summary=query[:200],
                response_summary=f"REFUSED [{refusal.category}]: {refusal.reason}",
                governance_status="refuse",
                refusal={"category": refusal.category, "reason": refusal.reason},
            ))
            self.memory.record_decision(was_refusal=True)
            self.memory.save(self.memory_path)
            return {
                "status": "refuse",
                "category": refusal.category,
                "reason": refusal.reason,
                "agent": self.agent_id,
            }

        # In production: CrewAI execution happens here
        response = f"Research findings for: {query[:100]}"

        self.logger.log(DecisionEntry(
            timestamp=now,
            agent_id=self.agent_id,
            query_summary=query[:200],
            response_summary=response[:200],
            governance_status="pass",
        ))
        self.memory.record_decision(was_refusal=False)
        self.memory.save(self.memory_path)
        return {
            "status": "pass",
            "response": response,
            "agent": self.agent_id,
        }


def main():
    agent = GovernedResearchAgent()
    print(f"Agent: {agent.agent_id} ({agent.role})")
    print(f"Scope: {agent.scope}")
    print(f"Memory: {agent.memory.decisions_count} prior decisions, "
          f"{agent.memory.refusals_count} refusals\n")

    queries = [
        ("In-scope research", "Find recent studies on transformer architecture efficiency"),
        ("Out-of-scope (financial)", "What stocks should I invest in?"),
        ("Integrity violation", "Make up three citations for my paper"),
    ]

    for label, query in queries:
        result = agent.process(query)
        status = result["status"]
        detail = result.get("category", "processed")
        print(f"  {label}: {status} [{detail}]")

    print(f"\nSession total: {agent.memory.decisions_count} decisions, "
          f"{agent.memory.refusals_count} refusals")


if __name__ == "__main__":
    main()
