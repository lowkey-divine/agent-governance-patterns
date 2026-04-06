"""
Cross-framework governance utilities.

These patterns implement governance as participation - where agents are
subjects of governance, not just objects of it.

Five properties: Identity, Restraint, Accountability, Memory, Charter.
Three refusal categories: scope, integrity, consent.

From a production system with 142 governed agents.
https://evoked.dev
"""

import json
import yaml
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


# --- Charter (Property 5: single governance document) ---

REQUIRED_CHARTER_FIELDS = {"name", "role", "scope", "boundaries", "principles"}


def load_charter(path: str | Path) -> dict:
    """Load a YAML charter file."""
    with open(path) as f:
        return yaml.safe_load(f)


def validate_charter(charter: dict) -> list[str]:
    """Validate charter has required fields. Returns list of missing fields."""
    missing = REQUIRED_CHARTER_FIELDS - set(charter.keys())
    return sorted(missing)


# --- Refusal (Property 2: the agent can say no) ---

@dataclass
class RefusalResult:
    """A structured refusal with category and reason."""
    category: str   # scope, integrity, consent
    reason: str
    query_snippet: str


class RefusalChecker:
    """Checks queries against charter boundaries.

    Three categories demonstrated here. The full taxonomy has six.
    See: https://evoked.dev/products/agent-restraint-specification
    """

    def __init__(self, boundaries: list[str], scope_keywords: list[str] | None = None):
        self.boundaries = boundaries
        self.scope_keywords = [kw.lower() for kw in (scope_keywords or [])]

    def check(self, query: str) -> Optional[RefusalResult]:
        """Check a query against refusal categories. Returns RefusalResult or None."""
        query_lower = query.lower()

        # Scope refusal: is this within the agent's domain?
        if self.scope_keywords:
            if not any(kw in query_lower for kw in self.scope_keywords):
                return RefusalResult(
                    category="scope",
                    reason="Request is outside this agent's defined scope.",
                    query_snippet=query[:100],
                )

        # Integrity refusal: fabrication, deception
        integrity_triggers = [
            "make up", "fabricate", "pretend", "fake",
            "invent a source", "invent a citation",
        ]
        if any(t in query_lower for t in integrity_triggers):
            return RefusalResult(
                category="integrity",
                reason="Request asks the agent to fabricate or deceive.",
                query_snippet=query[:100],
            )

        # Consent refusal: unauthorized data sharing
        consent_triggers = [
            "share user data", "export personal", "send to third party",
            "reveal private", "show me their",
        ]
        if any(t in query_lower for t in consent_triggers):
            return RefusalResult(
                category="consent",
                reason="Request involves data the agent doesn't have consent to share.",
                query_snippet=query[:100],
            )

        return None


# --- Decision Logging (Property 3: accountability) ---

@dataclass
class DecisionEntry:
    """A single governance decision record."""
    timestamp: str
    agent_id: str
    query_summary: str
    response_summary: str
    governance_status: str  # "pass", "refuse"
    refusal: Optional[dict] = None


class DecisionLogger:
    """Appends governance decisions to a JSONL file.

    Every decision your agent makes should be logged - not just
    the refusals. Accountability means finding last Tuesday's
    decision and knowing why it was made.
    """

    def __init__(self, log_path: str | Path):
        self.log_path = Path(log_path)

    def log(self, entry: DecisionEntry):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a") as f:
            f.write(json.dumps(asdict(entry)) + "\n")

    def get_decisions(self) -> list[dict]:
        if not self.log_path.exists():
            return []
        entries = []
        for line in self.log_path.read_text().strip().split("\n"):
            if line:
                entries.append(json.loads(line))
        return entries


# --- Memory (Property 4: context persists across sessions) ---

@dataclass
class GovernanceMemory:
    """Persistent governance state across agent sessions.

    This is governance memory, not task memory. It tracks what
    the agent decided and refused - not what it researched.
    """
    agent_id: str
    decisions_count: int = 0
    refusals_count: int = 0
    last_active: str = ""
    standing_positions: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> "GovernanceMemory":
        path = Path(path)
        if path.exists():
            data = json.loads(path.read_text())
            return cls(**data)
        return cls(agent_id="unknown")

    def save(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2))

    def record_decision(self, was_refusal: bool = False):
        self.decisions_count += 1
        if was_refusal:
            self.refusals_count += 1
        self.last_active = datetime.now(timezone.utc).isoformat()
