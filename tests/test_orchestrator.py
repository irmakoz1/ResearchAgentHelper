import pytest
import builtins
from unittest.mock import AsyncMock
from pathlib import Path

from agents.deployment_agent import DeploymentAgent
from core.orchestrator_main import OrchestratorAgent

# ----------------------------
# Dummy functions for agents
# ----------------------------

import pytest
from orchestrator import OrchestratorAgent


@pytest.mark.asyncio
async def test_await_research_question_flow(mocker):
    orch = OrchestratorAgent()

    # Trigger pending state
    resp = await orch.research_workflow()
    assert orch.pending_action == "await_research_question"
    assert "research question" in resp["content"].lower()

    # Mock research workflow continuation
    mocker.patch.object(
        orch,
        "research_workflow",
        return_value={"role": "assistant", "content": "RESEARCH DONE"}
    )

    # User provides the research question
    resp2 = await orch.handle_user_message("What is retrieval augmented generation?")
    assert resp2["content"] == "RESEARCH DONE"
    assert orch.pending_action is None

@pytest.mark.asyncio
async def test_approve_rewritten_question_yes(mocker):
    orch = OrchestratorAgent()

    orch.pending_action = "approve_rewritten_question"
    orch.pending_payload = {
        "refactored_question": "Improved question",
        "arxiv_query": "cat:cs.AI"
    }

    mocker.patch.object(
        orch,
        "research_workflow",
        return_value={"role": "assistant", "content": "DRAFT CREATED"}
    )

    resp = await orch.handle_user_message("y")
    assert resp["content"] == "DRAFT CREATED"
    assert orch.pending_action is None
    assert orch.pending_payload is None


@pytest.mark.asyncio
async def test_approve_rewritten_question_no():
    orch = OrchestratorAgent()

    orch.pending_action = "approve_rewritten_question"
    orch.pending_payload = {
        "refactored_question": "Improved question",
        "arxiv_query": "cat:cs.AI"
    }

    resp = await orch.handle_user_message("n")
    assert "rewrite rejected" in resp["content"].lower()
    assert orch.pending_action is None
    assert orch.pending_payload is None

@pytest.mark.asyncio
async def test_approve_draft_yes():
    orch = OrchestratorAgent()

    orch.pending_action = "approve_draft"
    orch.pending_payload = {"draft": "FINAL DRAFT"}

    resp = await orch.handle_user_message("y")
    assert "approved" in resp["content"].lower()
    assert "FINAL DRAFT" in resp["content"]
    assert orch.pending_action is None

@pytest.mark.asyncio
async def test_deployment_doc_type_flow():
    orch = OrchestratorAgent()

    orch.pending_action = "await_doc_type"

    resp = await orch.handle_user_message("technical_report")
    assert orch.pending_action == "await_summary_file"
    assert "summary file" in resp["content"].lower()


@pytest.mark.asyncio
async def test_deployment_summary_file_triggers_run(mocker):
    orch = OrchestratorAgent()

    orch.pending_action = "await_summary_file"
    orch.pending_payload = {"doc_type": "paper"}

    mocker.patch.object(
        orch.deployment_agent,
        "run",
        return_value={"tex_file": "out.tex", "pdf_file": "out.pdf"}
    )

    resp = await orch.handle_user_message("summary1.json")
    assert "deployment workflow complete" in resp["content"].lower()
    assert orch.pending_action is None


@pytest.mark.asyncio
async def test_deployment_blocks_input():
    orch = OrchestratorAgent()
    orch.pending_action = "deployment_running"

    resp = await orch.handle_user_message("can you do something else?")
    assert "please wait" in resp["content"].lower()
