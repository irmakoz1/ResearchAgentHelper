# agents/orchestrator.py
import asyncio
import tempfile
import subprocess
import platform
import logging
from typing import Optional, List, Dict
from core.llm import LLM, render_template
from agents.researchagent import ResearchAgent
from agents.deployment_agent import DeploymentAgent
from datetime import datetime
import os
from pathlib import Path


logger = logging.getLogger(__name__)

class OrchestratorAgent:
    """
    Tool-driven orchestrator:
    - Selects tools (research, deployment) based on user intent
    - Handles approvals for draft / LaTeX
    - Aggregates results for 'both' workflows
    """
    def __init__(self):
        self.research_agent = ResearchAgent()
        self.deployment_agent = DeploymentAgent()
        self.pending_action: Optional[str] = None
        self.pending_payload: Optional[dict] = None

        # Tool registry
        self.tools = {
            "research": self.research_workflow,
            "deployment": self.deployment_workflow
        }

    # Helper methods
    async def _draft_editor_tool(self, draft_text: str, research_question: str) -> str:
        first_word = research_question.strip().split()[0].lower()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"draft_{first_word}_{timestamp}.txt"
        os.makedirs("drafts", exist_ok=True)
        filepath = os.path.join("drafts", filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(draft_text)

        editor = "notepad" if platform.system() == "Windows" else "nano"
        subprocess.run([editor, filepath])

        with open(filepath, "r", encoding="utf-8") as f:
            updated_text = f.read()

        logger.info("Edited draft saved to %s", filepath)
        return updated_text

    # Deployment workflow
    async def _validate_input(self, user_input: str, input_type: str) -> bool:
        """
        Use a small LLM to check if input is valid.
        Returns True if valid, False if not.
        """
        prompt = f"""
You are a helpful assistant validating user input.
Check if the following input is valid for {input_type}.
Respond ONLY with "valid" or "invalid".

Input: "{user_input}"
"""
        try:
            resp = LLM.call("small", prompt).strip().lower()
            return "valid" in resp
        except Exception as e:
            logger.warning("LLM validation failed: %s", e)
            return False

    async def deployment_workflow(self) -> dict:
        # Validate doc_type
        valid_doc_types = ["master_thesis", "research_report", "dissertation", "research_proposal"]
        while True:
            doc_type = input(
                f"Enter document type ({'/'.join(valid_doc_types)}): "
            ).strip().lower()
            if doc_type in valid_doc_types and await self._validate_input(doc_type, "doc_type"):
                break
            print(f"Invalid document type. Please enter one of: {', '.join(valid_doc_types)}.")

        # Validate summary_file
        summaries_dir = Path("summaries")
        while True:
            summary_file = input("Enter summary file name (from 'summaries/' folder): ").strip()
            summary_path = summaries_dir / summary_file
            if summary_path.exists() and await self._validate_input(summary_file, "summary_file"):
                break
            print(f"Invalid summary file name. Make sure the file exists in '{summaries_dir}'.")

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

    # Research workflow
    async def research_workflow(self, research_question: Optional[str] = None) -> dict:
        if not research_question:
            self.pending_action = "await_research_question"
            return {
                "role": "assistant",
                "content": "Please provide your research question to proceed."
            }

        # Decide if rewrite needed
        rewrite_result = await self.research_agent.decide_rewrite(research_question)
        if rewrite_result.needs_approval:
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

    # Handle user approvals
    async def _handle_pending(self, message: str) -> Optional[dict]:
        if self.pending_action == "approve_draft":
            if message.lower().startswith("y"):
                approved_draft = self.pending_payload["draft"]
                self.pending_action = None
                self.pending_payload = None
                return {"role": "assistant", "content": f"Draft approved and saved.\n\n{approved_draft}\n\n"}
            else:
                edited_draft = await self._draft_editor_tool(
                    self.pending_payload["draft"],
                    self.pending_payload.get("research_question", "draft")
                )
                self.pending_action = None
                self.pending_payload = None
                return {"role": "assistant", "content": f"Draft edited and saved.\n\n{edited_draft}\n\n"}

        if self.pending_action == "approve_rewritten_question":
            if message.lower().startswith("y"):
                # Continue research workflow with approved rewrite
                rewrite_question = self.pending_payload["refactored_question"]
                self.pending_action = None
                return await self.research_workflow(rewrite_question)
            else:
                self.pending_action = None
                self.pending_payload = None
                return {"role": "assistant", "content": "Rewritten question rejected. Please provide a new research question."}

        if self.pending_action == "await_research_question":
            self.pending_action = None
            return await self.research_workflow(message)

        return None

    # Main user message handler
    async def handle_user_message(self, message: str) -> dict:
    # Check if awaiting user input for pending workflow
        pending_result = await self._handle_pending(message)
        if pending_result:
            return pending_result

    # Decide which tools to use
        intent_prompt = render_template(
            """
    Decide which agent should handle the user message. Options: research, deployment, both, none.
    Return JSON only: {"agent": "research" | "deployment" | "both" | "none"}
    Message: "{{ msg }}"
    """,
            {"msg": message}
        )

        try:
            intent_resp = LLM.call("small", intent_prompt)
            agent_decision = intent_resp.lower()
        except Exception as e:
            logger.warning("LLM intent detection failed: %s", e)
            agent_decision = "none"

        results: List[dict] = []

        if "both" in agent_decision:
            # Run research first
            research_msg = await self.research_workflow()
            results.append(research_msg)

        # If research workflow is pending user input, return now
            if self.pending_action is not None:
                return research_msg

        # Only run deployment after research is fully completed
            deployment_msg = await self.deployment_workflow()
            results.append(deployment_msg)
            return {
                "role": "assistant",
                "content": "\n".join([r["content"] for r in results])
            }

        if "research" in agent_decision:
            research_msg = await self.research_workflow()
            return research_msg

        if "deployment" in agent_decision:
            deployment_msg = await self.deployment_workflow()
            return deployment_msg

        return {
            "role": "assistant",
            "content": "I couldn't detect what you want to do. Please clarify if you want research, deployment, or both."
        }

