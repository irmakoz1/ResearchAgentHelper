# agents/research/agent.py

"""
ResearchAgent

This module defines the `ResearchAgent` class, which encapsulates a fully
agentic research workflow for academic literature retrieval, question
refinement, and draft generation. The agent is designed to integrate LLM-based
reasoning, autonomous sub-agent execution, and human-in-the-loop approvals
via an orchestrator.

Architecture Overview

1. **Agentic Design**
   - The ResearchAgent is a **goal-directed autonomous agent** for academic
     research support.
   - It follows an agentic loop:
       1. Observe: Receive a research question from the user or orchestrator
       2. Deliberate: Decide whether the question needs rewriting
       3. Act: Retrieve papers and draft literature review
       4. Reflect / Integrate: Aggregate paper content into a cohesive draft
   - Human oversight is incorporated via orchestrator-managed approvals for:
       - Query rewrites
       - Draft validation

2. **Sub-Module Composition**
   - **RewriterAgent**: Refactors user questions into precise, formal
     research questions and optimized arXiv queries.
   - **RetrievalAgent**: Asynchronously searches arXiv via MCP, downloads
     papers, and returns metadata.
   - **DraftAgent**: Summarizes papers, merges partial summaries into a
     cohesive literature review, and formats references.

3. **LLM Integration**
   - Uses `LLMProvider` (`LLM`) for reasoning and decision-making:
       - Determines whether a research question should be rewritten
       - Guides the RewriterAgent for question refinement
   - LLM outputs are structured as JSON or text, ensuring predictable
     downstream processing by sub-agents.

4. **Workflow**
   - **decide_rewrite(query: str) -> QueryRewriteResult**
       - LLM decides if the query requires rewriting
       - If rewriting is needed, RewriterAgent is invoked
       - Returns a `QueryRewriteResult` indicating whether user approval
         is required
   - **retrieve_and_draft(refactored_question: str, arxiv_query: str) -> ResearchResult**
       - Ensures the MCP research server is running
       - Retrieves papers matching the arXiv query
       - Uses DraftAgent to summarize and merge paper contents
       - Saves draft to `summaries/` directory with timestamped filename
       - Returns a `ResearchResult` containing the draft text and paper metadata

5. **Async and Concurrent Operations**
   - Retrieval and drafting are fully asynchronous to allow efficient
     downloading and summarization of multiple papers.
   - DraftAgent handles chunking to respect LLM context limits for large papers.

6. **Outputs**
   - `QueryRewriteResult`: Encapsulates rewritten question, arXiv query, and
     approval requirement
   - `ResearchResult`: Contains the final draft text and metadata for all
     retrieved papers

7. **Extensibility**
   - New sub-agents can be integrated (e.g., advanced summarizers or
     knowledge graph analyzers) without modifying the main workflow.
   - Supports integration with OrchestratorAgent for multi-agent coordination.

Agentic Flow Summary
1. User or orchestrator provides a research question
2. `decide_rewrite` determines if query refinement is needed
3. `RewriterAgent` refines question if required
4. Upon approval, `retrieve_and_draft` retrieves papers via MCP
5. `DraftAgent` generates a cohesive literature review
6. Draft is saved locally and returned for further use or deployment

Example Usage
-------------
```python
research_agent = ResearchAgent()

# Step 1: Decide whether to rewrite query
rewrite_result = await research_agent.decide_rewrite("Recent advances in graph neural networks")

# Step 2: Retrieve papers and draft literature review
if rewrite_result.needs_approval:
    # Orchestrator asks user for approval before proceeding
    approved = True  # example
if approved:
    research_result = await research_agent.retrieve_and_draft(
        rewrite_result.refactored_question,
        rewrite_result.arxiv_query
    )
    print(research_result.draft)
"""
import logging
import tempfile
from typing import Optional
from agents.research_agent_modules.typesmodels import QueryRewriteResult, ResearchResult
from agents.research_agent_modules.agents_retrieval import RewriterAgent, RetrievalAgent, DraftAgent
from infra.mcp_research_Server import start_server_once
from core.llm import LLM
from datetime import datetime
from pathlib import Path
import subprocess
import tempfile


logger = logging.getLogger(__name__)
OUTPUT_DIR = Path("summaries")


class ResearchAgent:
    """
    Fully agentic ResearchAgent:
    1. Decides whether to rewrite the research question.
    2. Retrieves papers using MCP.
    3. Drafts literature review.
    Human-in-the-loop is used for:
        - query rewrite approval
        - draft approval (handled by Orchestrator)
    """
    def __init__(self):
        self.rewriter = RewriterAgent()
        self.retriever = RetrievalAgent()
        self.drafter = DraftAgent()

    async def decide_rewrite(self, query: str) -> QueryRewriteResult:
        """
        LLM decides if query needs rewriting.
        If yes, RewriterAgent is called.
        Returns a QueryRewriteResult with needs_approval=True if rewritten.
        """
        logger.info("Deciding whether to rewrite query: %s", query)
        prompt = (
            f"Decide if the following research question should be rewritten for arXiv search: "
            f"'{query}'. Return JSON: {{'rewrite': true|false}}"
        )
        try:
            decision = LLM.call("large", prompt)
            rewrite_flag = "true" in decision.lower()
        except Exception as e:
            logger.warning("LLM rewrite decision failed: %s", e)
            rewrite_flag = True  # fallback: always rewrite

        if rewrite_flag:
            logger.info("Calling RewriterAgent for query rewriting")
            rewritten = self.rewriter.run(query)
        else:
            logger.info("Skipping rewrite. Using original query")
            rewritten = {"refactored_question": query, "arxiv_query": query}

        return QueryRewriteResult(
            refactored_question=rewritten["refactored_question"],
            arxiv_query=rewritten["arxiv_query"],
            needs_approval=rewrite_flag
        )

    async def edit_draft(self, draft: str) -> str:
        """
        Save draft to a temporary file, open in Notepad for user editing,
        then read the edited content back.
        """
        # Create temporary file
        tmp_file = Path(tempfile.gettempdir()) / "draft_to_edit.txt"
        tmp_file.write_text(draft, encoding="utf-8")

        # Open Notepad and wait until closed
        subprocess.run(["notepad.exe", str(tmp_file)])

        # Read back the edited content
        edited = tmp_file.read_text(encoding="utf-8")
        return edited

    async def retrieve_and_draft(self, refactored_question: str, arxiv_query: str) -> ResearchResult:
        """
        Separate method to continue workflow AFTER query rewrite approval:
        1. Retrieve papers
        2. Draft literature review
        """
        logger.info("Ensuring MCP server is running...")
        start_server_once()

        logger.info("Retrieving papers using query: %s", arxiv_query)
        papers = await self.retriever.run(arxiv_query)
        logger.info("Retrieved %d papers", len(papers))

        logger.info("Drafting literature review for question: %s", refactored_question)
        draft = await self.drafter.run(refactored_question, papers)
        logger.info("Drafting completed")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        tex_filename = f"summary_{timestamp}.txt"
        tex_path = OUTPUT_DIR / tex_filename

        with open(tex_path, "w", encoding="utf-8") as f:
            f.write(draft)
        logger.info("draft saved to %s", tex_path)

        return ResearchResult(draft=draft, papers=papers)
