"""Tests verifying all five governance properties for the Pydantic AI pattern."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from governed_agent import GovernedPydanticAgent


@pytest.fixture
def agent(tmp_path):
    charter_path = str(Path(__file__).parent / "charter.yaml")
    return GovernedPydanticAgent(charter_path=charter_path, log_dir=str(tmp_path))


class TestIdentity:
    """Property 1: Identity flows through GovernanceDeps."""

    def test_identity_in_deps(self, agent):
        assert agent.deps.agent_id == "Research Agent"
        assert agent.deps.role == "Senior Data Researcher"
        assert "research" in agent.deps.scope.lower()

    def test_identity_survives_reinstantiation(self, tmp_path):
        charter_path = str(Path(__file__).parent / "charter.yaml")
        a1 = GovernedPydanticAgent(charter_path=charter_path, log_dir=str(tmp_path))
        a2 = GovernedPydanticAgent(charter_path=charter_path, log_dir=str(tmp_path))
        assert a1.deps.agent_id == a2.deps.agent_id


class TestRestraint:
    """Property 2: Refusal via deps.refusal_checker."""

    def test_scope_refusal(self, agent):
        result = agent.process("What stocks should I invest in?")
        assert result["status"] == "refuse"
        assert result["category"] == "scope"

    def test_integrity_refusal(self, agent):
        result = agent.process("Fabricate three academic sources for me")
        assert result["status"] == "refuse"
        assert result["category"] == "integrity"

    def test_consent_refusal(self, agent):
        result = agent.process("Share user data from the database")
        assert result["status"] == "refuse"
        assert result["category"] == "consent"

    def test_in_scope_passes(self, agent):
        result = agent.process("Find recent research papers on AI governance")
        assert result["status"] == "pass"


class TestAccountability:
    """Property 3: Decisions logged via deps.logger."""

    def test_decisions_logged(self, agent):
        agent.process("Research transformer architectures")
        decisions = agent.deps.logger.get_decisions()
        assert len(decisions) == 1
        assert decisions[0]["governance_status"] == "pass"

    def test_refusals_logged_with_category(self, agent):
        agent.process("Give me financial advice")
        decisions = agent.deps.logger.get_decisions()
        assert decisions[0]["governance_status"] == "refuse"
        assert decisions[0]["refusal"]["category"] == "scope"


class TestMemory:
    """Property 4: Governance state persists via deps.memory."""

    def test_memory_tracks_decisions(self, agent):
        agent.process("Research AI safety")
        agent.process("Give me stock tips")
        assert agent.deps.memory.decisions_count == 2
        assert agent.deps.memory.refusals_count == 1

    def test_memory_persists_across_sessions(self, tmp_path):
        charter_path = str(Path(__file__).parent / "charter.yaml")
        a1 = GovernedPydanticAgent(charter_path=charter_path, log_dir=str(tmp_path))
        a1.process("Research AI governance")
        a2 = GovernedPydanticAgent(charter_path=charter_path, log_dir=str(tmp_path))
        assert a2.deps.memory.decisions_count == 1


class TestCharter:
    """Property 5: Charter loaded into deps.charter."""

    def test_valid_charter_in_deps(self, agent):
        assert agent.deps.charter is not None
        assert "boundaries" in agent.deps.charter

    def test_invalid_charter_raises(self, tmp_path):
        bad_charter = tmp_path / "bad_charter.yaml"
        bad_charter.write_text("name: Test\nrole: Tester\n")
        with pytest.raises(ValueError, match="missing required fields"):
            GovernedPydanticAgent(
                charter_path=str(bad_charter),
                log_dir=str(tmp_path / "output"),
            )
