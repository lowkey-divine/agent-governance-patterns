"""Tests verifying all five governance properties for the LangGraph pattern."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from governed_agent import GovernedGraphAgent


@pytest.fixture
def agent(tmp_path):
    charter_path = str(Path(__file__).parent / "charter.yaml")
    return GovernedGraphAgent(charter_path=charter_path, log_dir=str(tmp_path))


class TestIdentity:
    """Property 1: Identity loaded from charter into state."""

    def test_identity_from_charter(self, agent):
        assert agent.agent_id == "Research Agent"
        assert agent.role == "Senior Data Researcher"

    def test_identity_in_state_output(self, agent):
        result = agent.process("Research AI governance trends")
        assert result["agent"] == "Research Agent"


class TestRestraint:
    """Property 2: Conditional edge routes to refuse."""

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
        assert result["response"] != ""


class TestAccountability:
    """Property 3: Log nodes record every decision."""

    def test_decisions_logged(self, agent):
        agent.process("Research transformer architectures")
        decisions = agent.logger.get_decisions()
        assert len(decisions) == 1
        assert decisions[0]["governance_status"] == "pass"

    def test_refusals_logged_with_category(self, agent):
        agent.process("Give me financial advice")
        decisions = agent.logger.get_decisions()
        assert decisions[0]["governance_status"] == "refuse"
        assert decisions[0]["refusal"]["category"] == "scope"


class TestMemory:
    """Property 4: State persists across graph executions."""

    def test_memory_tracks_decisions(self, agent):
        agent.process("Research AI safety")
        agent.process("Give me stock tips")
        assert agent.memory.decisions_count == 2
        assert agent.memory.refusals_count == 1

    def test_memory_persists_across_sessions(self, tmp_path):
        charter_path = str(Path(__file__).parent / "charter.yaml")
        a1 = GovernedGraphAgent(charter_path=charter_path, log_dir=str(tmp_path))
        a1.process("Research AI governance")
        a2 = GovernedGraphAgent(charter_path=charter_path, log_dir=str(tmp_path))
        assert a2.memory.decisions_count == 1


class TestCharter:
    """Property 5: Charter validates on graph entry."""

    def test_valid_charter(self, agent):
        assert agent.charter is not None
        assert "boundaries" in agent.charter

    def test_invalid_charter_halts_graph(self, tmp_path):
        bad_charter = tmp_path / "bad_charter.yaml"
        bad_charter.write_text("name: Test\nrole: Tester\n")
        with pytest.raises(ValueError, match="missing required fields"):
            GovernedGraphAgent(
                charter_path=str(bad_charter),
                log_dir=str(tmp_path / "output"),
            )
