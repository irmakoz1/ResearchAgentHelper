# core/orchestrator1.py
"""
OrchestratorAgent Module

This module defines the `OrchestratorAgent`, an autonomous agentic controller
designed to coordinate multiple specialized agents (research and deployment)
while maintaining human-in-the-loop oversight. The agentic design allows
dynamic reasoning, multi-step decision making, and tool selection based on
user inputs and LLM guidance.

Architecture Overview

1. **Agentic Paradigm**
   - The orchestrator embodies an **agentic architecture**, where the agent:
       - Observes user inputs (messages)
       - Deliberates on which tool or workflow to invoke
       - Executes actions via specialized sub-agents
       - Monitors and reacts to intermediate results
       - Seeks user feedback or approval when necessary
   - This design enables autonomous, goal-directed behavior while retaining
     human oversight for safety-critical steps.

2. **Sub-Agent Integration**
   - **ResearchAgent**: Handles iterative research workflows:
       - Refines or rewrites research questions
       - Performs literature retrieval and paper analysis
       - Generates drafts for user review
   - **DeploymentAgent**: Handles deployment workflows:
       - Generates LaTeX templates and inserts literature/references
       - Compiles PDFs and manages file outputs
   - Each sub-agent is encapsulated, allowing the orchestrator to focus on
     higher-level reasoning and tool coordination.

3. **LLM-Driven Decision Making**
   - User messages are interpreted by a shared LLM (`LLMProvider`), which
     acts as the agent’s **reasoning module**.
   - The LLM decides:
       - Which tool or workflow to invoke
       - How to format arguments for tool execution
       - When clarification from the user is needed
   - LLM outputs are expected in strict JSON format (`tool` + `args` or `content`),
     enforcing safe and predictable tool selection.

4. **Pending Action & Human-in-the-Loop Mechanism**
   - Pending actions allow the orchestrator to **pause autonomous execution**
     until user input is received:
       - Approving or editing research drafts
       - Approving rewritten research questions
       - Providing missing document types or summary files
       - Responding to clarification requests
   - This mechanism ensures safe agentic behavior, combining autonomy with
     deliberate human oversight.

5. **Workflow Orchestration**
   - Workflows are **asynchronous and sequential**, supporting:
       - Multi-step reasoning: research → deployment
       - Iterative feedback loops with the user
       - Dynamic branching based on pending actions and approvals
   - Tool registry (`self.tools`) allows flexible integration of new
     agentic capabilities or external tools.

6. **Logging and Observability**
   - Tracks all decisions, user approvals, and workflow steps.
   - Ensures transparency of agentic reasoning and outputs.
   - Facilitates debugging, auditing, and traceability.

7. **Extensibility**
   - New agents or workflows can be added by updating the tool registry.
   - Pending actions can handle new intermediate states or approvals.
   - LLM prompts can be adapted to reason over novel tools or objectives.

8. State Machine

    pending_action → what the system is waiting for

    pending_payload → context needed to resume

    If a pending action exists, the orchestrator: does not ask the LLM, reacts deterministically. Pending actions always override LLM reasoning.
    self.pending_action = None: Default state. LLM is allowed to reason. Entry point for research, deployment, clarification.Triggered in: handle_user_message()

 Flow Summary
1. User sends message → Orchestrator observes
2. Orchestrator queries LLM → LLM decides which tool to invoke
3. Sub-agent executes workflow (research or deployment)
4. Orchestrator evaluates results:
   - If approval required → Pending action → Wait for user
   - Else → Continue to next tool or complete workflow
5. Final output returned to user

Example Usage
-------------
```python
orchestrator = OrchestratorAgent()
response = await orchestrator.handle_user_message("Generate a master thesis PDF using summary 'my_summary.txt'")
print(response["content"])
"""


import asyncio
import logging
from typing import Optional, Dict
from inspect import signature
from core.llm import LLM
from agents.researchagent import ResearchAgent
from agents.deployment_agent import DeploymentAgent
from agents.research_agent_modules.typesmodels import QueryRewriteResult, ResearchResult

import json

logger = logging.getLogger(__name__)

class OrchestratorAgent:
    """
    Orchestrator handles:
    - User messages
    - Pending approvals / clarifications
    - Sequential workflows for research, deployment, or both
    """
    def __init__(self):
        self.research_agent = ResearchAgent()
        self.deployment_agent = DeploymentAgent()
        self.pending_action: Optional[str] = None
        self.pending_payload: Optional[Dict] = None

        # Tool registry
        self.tools = {
            "research_workflow": self.research_workflow,
            "deployment_workflow": self.deployment_workflow
        }

    # Pending handler
   # HANDLE PENDING ACTIONS
    async def _handle_pending(self, message: str) -> Optional[Dict]:
    # Draft approval
        if self.pending_action == "approve_draft":
            if message.lower().startswith("y"):
                draft = self.pending_payload["draft"]
                self.pending_action = None
                self.pending_payload = None
                return {"role": "assistant", "content": f"Draft approved and saved.\n\n{draft}\n\n"}
        # User wants to edit draft
            edited = await self.research_agent.edit_draft(self.pending_payload["draft"])
            self.pending_action = None
            self.pending_payload = None
            return {"role": "assistant", "content": f"Draft edited and saved.\n\n{edited}\n\n"}

    #  Rewritten question approval
        if self.pending_action == "approve_rewritten_question":
            if message.lower().startswith("y"):
                # User approved rewrite → continue workflow
                rq = self.pending_payload["refactored_question"]
                self.pending_action = None
                self.pending_payload = None
                return await self.research_workflow(rq)
            else:
            # User rejected rewrite → ask for new question (skip rewrite)
                self.pending_action = "await_research_question"
                self.pending_payload = {"skip_rewrite": True}
                return {"role": "assistant", "content": "Rewrite rejected. Please provide a new research question."}

    #  Await new research question
        # Await new research question
        if self.pending_action == "await_research_question":
            skip_rewrite = self.pending_payload.get("skip_rewrite", False) if self.pending_payload else False

            self.pending_action = None
            self.pending_payload = None

    # Always route through research workflow
    # RewriterAgent decides whether rewrite is needed
            return await self.research_workflow(
                research_question=message,
                skip_rewrite=skip_rewrite
        )

    #  Deployment workflow
        if self.pending_action == "await_doc_type":
            self.pending_payload = {"doc_type": message}
            self.pending_action = "await_summary_file"
            return {"role": "assistant", "content": "Please provide the summary file name (from 'summaries/' folder):"}

        if self.pending_action == "await_summary_file":
            doc_type = self.pending_payload.get("doc_type")
            self.pending_action = None
            self.pending_payload = None
            return await self.deployment_workflow(doc_type=doc_type, summary_file=message)

        if self.pending_action == "await_clarification":
            self.pending_action = None
            return await self.handle_user_message(message)

        return None

    # Main handler
    async def handle_user_message(self, message: str) -> Dict:
        """
    LLM-driven dynamic workflow orchestrator.
    Decisions about which tools to call are made dynamically by the LLM.
    Pending actions pause execution for human approval.
        """

    # Step 0: Handle any pending actions first
        pending_result = await self._handle_pending(message)
        if pending_result:
            return pending_result

    # Step 1: Build LLM prompt with available tools
        tool_list = ", ".join(self.tools.keys())
        prompt = (
            f"You are an autonomous orchestrator.\n"
            f"Available tools: {tool_list}\n"
            f"Decide dynamically which tool(s) to call based on the user message.\n"
            f"Deployment tool for now always generates latex and deploys to pdf.\n"
            f"You may call tools multiple times, skip tools, or ask for clarification.\n"
            f"Include relevant tool outputs in your reasoning.\n"
            f"Respond ONLY in JSON format: "
            f"{{'tool': 'tool_name', 'args': {{}}}} or {{'content': 'final message'}}.\n"
            f"User message: {message}"
        )

        conversation_history = []

        while True:
            # Step 2: Ask LLM what to do next
            resp_text = LLM.call("large", prompt)
            try:
                resp_json = json.loads(resp_text)
            except Exception:
                return {"role": "assistant", "content": resp_text}

        # Step 3: If LLM returned content only, it's final message
            if "content" in resp_json:
                return {"role": "assistant", "content": resp_json["content"]}

        # Step 4: If LLM wants to call a tool
            if "tool" in resp_json:
                tool_name = resp_json["tool"]
                args = resp_json.get("args", {})

                if tool_name not in self.tools:
                    self.pending_action = "await_clarification"
                    return {"role": "assistant", "content": f"Unknown tool requested: {tool_name}. Please clarify."}

            # Filter args to match function signature
                sig = signature(self.tools[tool_name])
                valid_args = {k: v for k, v in args.items() if k in sig.parameters}

            # Step 5: Call the tool (agent) asynchronously
                result = await self.tools[tool_name](**valid_args)

            # Step 6: Check for pending actions (approvals, missing info)
                if self.pending_action:
                    return {"role": "assistant", "content": result["content"]}

            # Step 7: Feed tool output back to LLM for next decision
                prompt += f"\nTool output from {tool_name}:\n{result['content']}\n"
                conversation_history.append(result["content"])
                continue

        # Step 8: If LLM did not specify a tool or content, fallback
            return {"role": "assistant", "content": resp_text}



    # Research workflow as an independent LLM-tool
    async def research_workflow(self, research_question: str = None, skip_rewrite: bool = False) -> Dict:
        """
    ResearchAgent tool:
    - Rewrites question if needed
    - Retrieves papers from MCP
    - Generates draft summary
    Returns output for LLM orchestration, pending actions for approvals.
        """
        if not research_question:
        # Missing question → ask user
            self.pending_action = "await_research_question"
            self.pending_payload = {"skip_rewrite": skip_rewrite}
            return {"role": "assistant", "content": "Please provide your research question."}

    # Step 1: Optionally rewrite
        if not skip_rewrite:
            rewrite_result: QueryRewriteResult = await self.research_agent.decide_rewrite(research_question)
            if rewrite_result.needs_approval:
                self.pending_action = "approve_rewritten_question"
                self.pending_payload = {
                    "refactored_question": rewrite_result.refactored_question,
                    "arxiv_query": rewrite_result.arxiv_query
                }
                return {"role": "assistant", "content": (
                    f"Proposed rewritten question:\n**Question:** {rewrite_result.refactored_question}\n"
                    f"**arXiv Query:** {rewrite_result.arxiv_query}\nDo you approve this? (y/n)"
                )}
            research_question = rewrite_result.refactored_question
            arxiv_query = rewrite_result.arxiv_query
        else:
            arxiv_query = research_question

    # Step 2: Retrieve papers & generate draft
        result: ResearchResult = await self.research_agent.retrieve_and_draft(research_question, arxiv_query)

    # Step 3: Set pending approval for draft
        self.pending_action = "approve_draft"
        self.pending_payload = {
            "draft": result.draft,
            "papers": result.papers,
            "research_question": research_question
        }

        return {"role": "assistant", "content": (
            f"Draft summary ready:\n\n{result.draft}\n\nDo you approve this draft? (y/n)"
        )}
    # Deployment workflow as an independent LLM-tool
    async def deployment_workflow(self, doc_type: str = None, summary_file: str = None) -> Dict:
        """
    DeploymentAgent tool:
    - Generates LaTeX based on user input
    - Compiles PDF
    Returns output for LLM orchestration.
        """
        if not doc_type:
            self.pending_action = "await_doc_type"
            return {"role": "assistant", "content": "Please provide the document type (proposal,master thesis, research article..)."}
        if not summary_file:
            self.pending_action = "await_summary_file"
            self.pending_payload = {"doc_type": doc_type}
            return {"role": "assistant", "content": "Please provide the summary file. This should exist in /summaries folder. Type with the file extension."}

        self.pending_action = "deployment_running"
        result = await self.deployment_agent.run(doc_type=doc_type, summary_file=summary_file)
        self.pending_action = None
        self.pending_payload = None

        return {"role": "assistant", "content": (
            f"Deployment complete.\nLaTeX file: {result.get('tex_file')}\nPDF file: {result.get('pdf_file')}\n"
        )}
