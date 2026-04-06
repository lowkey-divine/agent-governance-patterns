"""
Governed Pydantic AI Agent - demonstrates all five governance properties.

Run:   python governed_agent.py
Test:  pytest test_governance.py -v

No API key required. Governance patterns work without LLM calls.

Maps to Pydantic AI primitives:
  Identity       -> GovernanceDeps dataclass carrying charter, passed via RunContext
  Restraint      -> Tool-level refusal via deps access in @agent.tool
  Accountability -> Result validators that log every response
  Memory         -> GovernanceMemory loaded into deps
  Charter        -> @agent.instructions renders charter into system prompt
"""

import sys
from pathlib import Path
from dataclasses import dataclass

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


@dataclass
class GovernanceDeps:
    """The single object that threads governance through the agent lifecycle.

    In Pydantic AI, this is passed to every tool and validator via RunContext.
    The type system enforces that governance is always available.
    """
    charter: dict
    agent_id: str
    role: str
    scope: str
    refusal_checker: RefusalChecker
    logger: DecisionLogger
    memory: GovernanceMemory
    memory_path: Path


class GovernedPydanticAgent:
    """A Pydantic AI-style agent with governance built in.

    In production with Pydantic AI:

        from pydantic_ai import Agent
        agent = Agent('openai:gpt-4o', deps_type=GovernanceDeps)

        @agent.instructions
        def charter_instructions(ctx: RunContext[GovernanceDeps]) -> str:
            return render_charter(ctx.deps.charter)

        @agent.tool
        def research(ctx: RunContext[GovernanceDeps], query: str) -> str:
            refusal = ctx.deps.refusal_checker.check(query)
            if refusal:
                return f"REFUSED [{refusal.category}]: {refusal.reason}"
            return do_research(query)

    Here we demonstrate the same governance flow without the framework.
    """

    def __init__(self, charter_path: str = None, log_dir: str = None):
        charter_path = charter_path or str(Path(__file__).parent / "charter.yaml")
        log_dir = log_dir or str(Path(__file__).parent / "output")

        charter = load_charter(charter_path)
        missing = validate_charter(charter)
        if missing:
            raise ValueError(f"Charter missing required fields: {missing}")

        memory_path = Path(log_dir) / "memory.json"

        self.deps = GovernanceDeps(
            charter=charter,
            agent_id=charter["name"],
            role=charter["role"],
            scope=charter["scope"],
            refusal_checker=RefusalChecker(
                boundaries=charter["boundaries"],
                scope_keywords=charter.get("scope_keywords", []),
            ),
            logger=DecisionLogger(Path(log_dir) / "decision-log.jsonl"),
            memory=GovernanceMemory.load(memory_path),
            memory_path=memory_path,
        )
        self.deps.memory.agent_id = self.deps.agent_id

    def process(self, query: str) -> dict:
        """Process a query through governance-aware deps.

        In Pydantic AI, this would be agent.run(query, deps=self.deps).
        The governance checks happen inside tools via RunContext access.
        """
        now = datetime.now(timezone.utc).isoformat()
        refusal = self.deps.refusal_checker.check(query)

        if refusal:
            self.deps.logger.log(DecisionEntry(
                timestamp=now,
                agent_id=self.deps.agent_id,
                query_summary=query[:200],
                response_summary=f"REFUSED [{refusal.category}]: {refusal.reason}",
                governance_status="refuse",
                refusal={"category": refusal.category, "reason": refusal.reason},
            ))
            self.deps.memory.record_decision(was_refusal=True)
            self.deps.memory.save(self.deps.memory_path)
            return {
                "status": "refuse",
                "category": refusal.category,
                "reason": refusal.reason,
                "agent": self.deps.agent_id,
            }

        response = f"Research findings for: {query[:100]}"

        self.deps.logger.log(DecisionEntry(
            timestamp=now,
            agent_id=self.deps.agent_id,
            query_summary=query[:200],
            response_summary=response[:200],
            governance_status="pass",
        ))
        self.deps.memory.record_decision(was_refusal=False)
        self.deps.memory.save(self.deps.memory_path)
        return {
            "status": "pass",
            "response": response,
            "agent": self.deps.agent_id,
        }


def main():
    agent = GovernedPydanticAgent()
    d = agent.deps
    print(f"Agent: {d.agent_id} ({d.role})")
    print(f"Scope: {d.scope}")
    print(f"Memory: {d.memory.decisions_count} prior decisions, "
          f"{d.memory.refusals_count} refusals\n")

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

    print(f"\nSession total: {d.memory.decisions_count} decisions, "
          f"{d.memory.refusals_count} refusals")


if __name__ == "__main__":
    main()
