# agents/orchestrator.py

''' In the case LLM fails, a fallback script to safeguard the system'''
import asyncio
import tempfile
import subprocess
import platform
import logging
from typing import Optional
from core.llm import LLM, render_template
from agents.researchagent import ResearchAgent
from agents.deployment_agent import DeploymentAgent
import os
from datetime import datetime
from pathlib import Path


logger = logging.getLogger(__name__)


class OrchestratorAgent:
    """
    Fully agentic orchestrator with human-in-the-loop:
    - Decides which agent(s) to call (research, deployment, both)
    - Handles research question input from user
    - Delegates research workflow to ResearchAgent
    - Delegates deployment workflow to DeploymentAgent
    - Manages query rewrite approval and draft approval
    """
    def __init__(self):
        self.research_agent = ResearchAgent()
        self.deployment_agent = DeploymentAgent()
        self.pending_action: Optional[str] = None
        self.pending_payload: Optional[dict] = None

    async def _draft_editor_tool(self, draft_text: str, research_question: str) -> str:
        """Opens draft in system editor, saves edited draft with timestamp and first word of research question."""
        first_word = research_question.strip().split()[0].lower()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"draft_{first_word}_{timestamp}.txt"

        # Ensure drafts folder exists
        os.makedirs("drafts", exist_ok=True)
        filepath = os.path.join("drafts", filename)

        # Write initial draft to file
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(draft_text)

        # Open editor
        editor = "notepad" if platform.system() == "Windows" else "nano"
        subprocess.run([editor, filepath])

        # Read edited draft
        with open(filepath, "r", encoding="utf-8") as f:
            updated_text = f.read()

        logger.info("Edited draft saved to %s", filepath)
        return updated_text

    async def _deployment_flow(self):
        """
        Handles full deployment workflow by delegating to DeploymentAgent.
        - Asks for doc type and summary file
        - Runs LaTeX generation, insertion, review/edit, approval, compile PDF
        - Returns assistant message with file paths
        """
        doc_type = input(
            "Enter document type (master_thesis / research_report / dissertation / research_proposal): "
        ).strip().lower()

        summary_file = input("Enter summary file name (from 'summaries/' folder): ").strip()

        result = await self.deployment_agent.run(doc_type=doc_type, summary_file=summary_file)

        tex_file = result.get("tex_file")
        pdf_file = result.get("pdf_file")

        return {
            "role": "assistant",
            "content": (
                f"Deployment workflow complete.\n"
                f"LaTeX file: {tex_file}\n"
                f"PDF file: {pdf_file}\n\n"
            )
        }


    async def handle_user_message(self, message: str) -> dict:
        # Handle pending research actions first
        if self.pending_action == "await_research_question":
            research_question = message.strip()
            if not research_question:
                return {"role": "assistant", "content": "Please provide a research question to proceed."}

            logger.info("Received research question. Deciding rewrite...")
            rewrite_result = await self.research_agent.decide_rewrite(research_question)

            if rewrite_result.needs_approval:
                # Ask user to approve rewritten question
                self.pending_action = "approve_rewritten_question"
                self.pending_payload = {
                    "refactored_question": rewrite_result.refactored_question,
                    "arxiv_query": rewrite_result.arxiv_query
                }
                return {
                    "role": "assistant",
                    "content": (
                        f"I propose rewriting your research question as:\n\n"
                        f"**Question:** {rewrite_result.refactored_question}\n"
                        f"**arXiv Query:** {rewrite_result.arxiv_query}\n\n"
                        "Do you approve this rewritten question? (y/n)"
                    )
                }
            else:
                result = await self.research_agent.retrieve_and_draft(
                    rewrite_result.refactored_question,
                    rewrite_result.arxiv_query
                )
                self.pending_action = "approve_draft"
                self.pending_payload = {"draft": result.draft, "papers": result.papers, "research_question": research_question}
                return {
                    "role": "assistant",
                    "content": (
                        f"Draft completed. Here's the literature review:\n\n{result.draft}\n\n"
                        "Do you approve this draft? (y/n)"
                    )
                }

        if self.pending_action == "approve_draft":
            if message.lower().startswith("y"):
                logger.info("User approved draft. Workflow complete.")
                approved_draft = self.pending_payload["draft"]
                self.pending_action = None
                self.pending_payload = None
                return {
                    "role": "assistant",
                    "content": f"Draft approved and saved.\n\n{approved_draft}\n\nAnything else you want me to do?"
                }
            else:
                logger.info("User rejected draft. Triggering draft editor tool...")
                research_question = self.pending_payload.get("research_question", "draft")
                edited_draft = await self._draft_editor_tool(
                    self.pending_payload["draft"],
                    research_question
                )
                self.pending_action = None
                self.pending_payload = None
                return {
                    "role": "assistant",
                    "content": f"Draft edited and saved.\n\n{edited_draft}\n\nAnything else you want me to do?"
                }

        # Agentic intent detection
        intent_prompt = render_template("""
Decide which agent should handle the user message.
Return JSON only with {"agent": "research" | "deployment" | "both" | "none"}.
Message: "{{ msg }}"
""", {"msg": message})

        try:
            intent_resp = LLM.call("small", intent_prompt)
            agent_decision = intent_resp.lower()
        except Exception as e:
            logger.warning("LLM intent detection failed: %s", e)
            agent_decision = "none"

        # Research path
        if "research" in agent_decision or "both" in agent_decision:
            self.pending_action = "await_research_question"
            return {
                "role": "assistant",
                "content": "You selected research. Please provide your research question to proceed."
            }

        # Deployment path
        if "deployment" in agent_decision or "both" in agent_decision:
            deployment_response = await self._deployment_flow()
            return deployment_response

        # None handling
        return {
            "role": "assistant",
            "content": (
                "I couldn't detect what you want to do. "
                "Please clarify if you want research, deployment, or both."
            )
        }
