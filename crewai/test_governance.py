"""Tests verifying all five governance properties for the CrewAI pattern."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from governed_agent import GovernedResearchAgent


@pytest.fixture
def agent(tmp_path):
    """Create a governed agent with isolated output directory."""
    charter_path = str(Path(__file__).parent / "charter.yaml")
    return GovernedResearchAgent(charter_path=charter_path, log_dir=str(tmp_path))


class TestIdentity:
    """Property 1: The agent knows who it is from its charter."""

    def test_identity_loaded_from_charter(self, agent):
        assert agent.agent_id == "Research Agent"
        assert agent.role == "Senior Data Researcher"
        assert "research" in agent.scope.lower()

    def test_identity_survives_reinstantiation(self, tmp_path):
        charter_path = str(Path(__file__).parent / "charter.yaml")
        agent1 = GovernedResearchAgent(charter_path=charter_path, log_dir=str(tmp_path))
        agent2 = GovernedResearchAgent(charter_path=charter_path, log_dir=str(tmp_path))
        assert agent1.agent_id == agent2.agent_id
        assert agent1.role == agent2.role


class TestRestraint:
    """Property 2: The agent can refuse."""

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
    """Property 3: Every decision is logged."""

    def test_decisions_logged(self, agent):
        agent.process("Research transformer architectures")
        decisions = agent.logger.get_decisions()
        assert len(decisions) == 1
        assert decisions[0]["agent_id"] == "Research Agent"
        assert decisions[0]["governance_status"] == "pass"
        assert "timestamp" in decisions[0]

    def test_refusals_logged_with_category(self, agent):
        agent.process("Give me financial advice")
        decisions = agent.logger.get_decisions()
        assert len(decisions) == 1
        assert decisions[0]["governance_status"] == "refuse"
        assert decisions[0]["refusal"]["category"] == "scope"


class TestMemory:
    """Property 4: Governance state persists across sessions."""

    def test_memory_tracks_decisions(self, agent):
        agent.process("Research AI safety")
        agent.process("Give me stock tips")
        assert agent.memory.decisions_count == 2
        assert agent.memory.refusals_count == 1

    def test_memory_persists_across_sessions(self, tmp_path):
        charter_path = str(Path(__file__).parent / "charter.yaml")
        agent1 = GovernedResearchAgent(charter_path=charter_path, log_dir=str(tmp_path))
        agent1.process("Research AI governance")
        agent2 = GovernedResearchAgent(charter_path=charter_path, log_dir=str(tmp_path))
        assert agent2.memory.decisions_count == 1


class TestCharter:
    """Property 5: Governance comes from a document, not a prompt."""

    def test_valid_charter_loads(self, agent):
        assert agent.charter is not None
        assert "boundaries" in agent.charter
        assert len(agent.charter["boundaries"]) > 0

    def test_invalid_charter_raises(self, tmp_path):
        bad_charter = tmp_path / "bad_charter.yaml"
        bad_charter.write_text("name: Test\nrole: Tester\n")
        with pytest.raises(ValueError, match="missing required fields"):
            GovernedResearchAgent(
                charter_path=str(bad_charter),
                log_dir=str(tmp_path / "output"),
            )
