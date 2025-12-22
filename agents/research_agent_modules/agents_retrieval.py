
""""
Research Modules Suite

This module defines a set of high-level, LLM-powered sub-agents designed to
perform  multi-step research workflows, culminating in a
cohesive literature review. Each module encapsulates a specific responsibility,
allowing modular, agentic behavior where the orchestrator or user can
compose complex workflows dynamically.

Architecture Overview


1. **Agentic Design**
   - Each agent (`PerceptionAgent`, `RewriterAgent`, `RetrievalAgent`, `DraftAgent`)
     implements a specialized cognitive function in the research process.
   - Supports **multi-step reasoning loops**:
       - Observe (user input or prior output)
       - Deliberate (LLM reasoning / query rewriting)
       - Act (retrieve papers, summarize, merge)
       - Reflect / Integrate (merge partial summaries)
   - Human oversight or orchestrator-level control can be added via pending
     actions in the orchestrator layer.

2. **Agents and Responsibilities**
   - **PerceptionAgent**: Extracts key concepts and generates arXiv search
     queries from user questions. Serves as the first step in understanding
     research context.
   - **RewriterAgent**: Refactors user questions into precise, formal
     research questions and optimized search queries.
   - **RetrievalAgent**: Searches arXiv via MCPWrapper, downloads papers, and
     returns metadata. Handles asynchronous retrieval and error recovery.
   - **DraftAgent**:
       - Loads paper contents asynchronously.
       - Summarizes papers individually in literature-review style using
         chunking to respect model context limits.
       - Merges partial summaries into a coherent, integrated literature review.
       - Generates formatted references with inline citations.

3. **LLM Integration**
   - Each agent leverages the `LLMProvider` (`LLM`) to:
       - Generate structured JSON outputs (concepts, queries, summaries)
       - Summarize content in formal academic style
       - Merge multiple partial outputs into cohesive summaries
   - Templates are rendered via `jinja2` to dynamically inject paper content,
     research questions, and identifiers.

4. **Async and Concurrent Workflow**
   - Retrieval and summarization operations are asynchronous, allowing
     concurrent downloads and summaries of multiple papers.
   - Chunking strategy in `DraftAgent` ensures large papers fit within LLM
     context limits.
   - Final literature review integrates all paper summaries with consistent
     citations.

5. **MCP (Modular Compute Platform) Integration**
   - `RetrievalAgent` and `DraftAgent` interact with MCP tools via
     `MCPWrapper` to:
       - Search and download papers
       - Read paper content for summarization
   - Decouples compute-intensive tasks from the agent logic, enabling
     distributed and scalable execution.

6. **Outputs**
   - Structured JSON for intermediate steps (`PerceptionAgent` and `RewriterAgent`)
   - Lists of paper metadata (`RetrievalAgent`)
   - Full literature review with inline citations and references (`DraftAgent`)

7. **Extensibility**
   - New agents can be added by subclassing `AgentTool` and implementing `run`.
   - Existing agents can be composed in orchestrators for complex workflows.
   - Supports multiple research workflows, from simple query analysis to
     full literature review generation.

Agentic Flow Summary
--------------------
1. User provides a research question
2. **RewriterAgent** refines the question for clarity and search optimization
3. **RetrievalAgent** searches arXiv, downloads papers, and returns metadata
4. **DraftAgent** summarizes papers, merges summaries, and produces
   a cohesive literature review with references
5. Orchestrator or user can approve drafts or request edits, completing
   the agentic loop

Example Usage
-------------
```python
from core.research_agents import PerceptionAgent, RewriterAgent, RetrievalAgent, DraftAgent

rewriter = RewriterAgent()
retrieval = RetrievalAgent()
draft = DraftAgent()

refactored = rewriter.run("What are recent advances in graph neural networks?")
papers = await retrieval.run(refactored["arxiv_query"])
literature_review = await draft.run(refactored["refactored_question"], papers)

print(literature_review)
"""
import asyncio, json, threading, time, uvicorn
from typing import Any, Dict, List

from jinja2 import Template
from langchain_ollama import ChatOllama
from langchain.messages import HumanMessage
import asyncio
import json
import time
import tempfile
import subprocess
import platform
import os


from jinja2 import Template
from langchain_ollama import ChatOllama
from langchain.messages import HumanMessage

import asyncio
import json
from typing import Dict, List

from core.llm import LLM, render_template, CONFIG
from infra.mcp_wrapper import MCPWrapper
from agents.research_agent_modules.typesmodels import AgentTool
import logging

logger = logging.getLogger(__name__)

#  AGENTS

class PerceptionAgent(AgentTool):
    TEMPLATE = """
Extract up to four key scientific concepts (one word each) from the question.
Also generate a concise arXiv search query.
Return JSON only:
{
  "concepts": [list of keywords],
  "arxiv_query": string
}
Question: "{{ question }}"
"""
    def run(self, query: str) -> dict:
        try:
            return json.loads(LLM.call("small", render_template(self.TEMPLATE, {"question": query})))
        except Exception:
            return {"concepts": query.split()[:3], "arxiv_query": query}

class RewriterAgent(AgentTool):
    TEMPLATE = """
You are a scientific query agent.

Your task:
1. Rewrite the user question into a precise, formal research question.
2. Generate an optimized arXiv search query using key technical terms, not more than 10 words

Return JSON EXACTLY with:
{
  "refactored_question": string,
  "arxiv_query": string
}

User question:
"{{ question }}"
"""
    def run(self, query: str) -> dict:
        prompt = render_template(self.TEMPLATE, {"question": query})
        try:
            result = json.loads(LLM.call("large", prompt))
            return {
                "refactored_question": result.get("refactored_question", query),
                "arxiv_query": result.get("arxiv_query", query),
            }
        except Exception:
            return {"refactored_question": query, "arxiv_query": query} #it asks again and again



class RetrievalAgent(AgentTool):
    async def run(self, query: str) -> list[dict]:
        """
        1. Search arXiv using MCP
        2. Download all retrieved papers into arxiv_storage using handle_download
        3. Return paper metadata only (no content)
        """
        async with MCPWrapper("retrieval") as mcp:

            #  1. Search
            search_result = await mcp.call(
                "handle_search",
                {"arguments": {
                    "query": query,
                    "max_results": CONFIG["max_retrieval_candidates"]
                }}
            )

            if not search_result or not search_result.content:
                return []

            try:
                search_data = json.loads(search_result.content[0].text)
                papers = search_data.get("papers", [])
            except Exception:
                logger.warning("[RetrievalAgent] Failed to parse search results")
                return []

            #  2. Download each paper
            for paper in papers:
                paper_id = paper.get("id")
                if not paper_id:
                    continue

                try:
                    await mcp.call(
                        "handle_download",
                        {"arguments": {"paper_id": paper_id}}
                    )
                    logger.info(f"[DOWNLOADED] {paper_id}")
                except Exception as e:
                    logger.warning(f"[DOWNLOAD ERROR] {paper_id}: {e}")

            logger.info(f"[INFO] Retrieved & downloaded {len(papers)} papers")
            return papers



class DraftAgent(AgentTool):
    def __init__(self, max_tokens_per_chunk: int = 7500):
        # max_tokens_per_chunk = safe fraction of model context length
        self.max_tokens_per_chunk = max_tokens_per_chunk

    # Load paper contents from MCP
    async def _load_paper_contents(self, papers: List[Dict]) -> List[Dict]:
        async with MCPWrapper("draft") as mcp:
            tasks = [self._read_single_paper(mcp, paper) for paper in papers]
            return await asyncio.gather(*tasks)

    async def _read_single_paper(self, mcp, paper: Dict) -> Dict:
        paper_id = paper["id"]
        content = paper.get("abstract", "")
        try:
            result = await mcp.call("handle_read_paper", {"arguments": {"paper_id": paper_id}})
            if result and result.content:
                data = json.loads(result.content[0].text)
                if data.get("status") == "success":
                    content = data.get("content", content)
        except Exception as e:
            logger.warning(f"[READ ERROR] {paper_id}: {e}")
        return {**paper, "content": content}

    # Decide chunking dynamically
    def _chunk_single_paper(self, paper: Dict) -> List[str]:
        words = paper["content"].split()
        # If paper is smaller than max tokens, don't chunk
        if len(words) <= self.max_tokens_per_chunk:
            return [" ".join(words)]
        return [
            " ".join(words[i:i + self.max_tokens_per_chunk])
            for i in range(0, len(words), self.max_tokens_per_chunk)
        ]

    # Summarize single paper synchronously
    def _summarize_single_paper_sync(self, query: str, paper: Dict) -> str:
        chunks = self._chunk_single_paper(paper)
        partial_summaries = []

        for chunk in chunks:
            prompt = render_template("""
You are an expert academic summarizer.

Task:
- Summarize the paper content in literature-review style with  [{{ paper_id }}] mentioned once.
- Focus on methods, results, limitations, and contributions.
- For every fact, append an inline citation in the format [{{ paper_id }}].
- Do NOT mention the research question explicitly.

Paper title: {{ title }}
Research context: "{{ q }}"

Content:
{{ content }}

Summary:
""", {"q": query, "content": chunk, "paper_id": paper["id"], "title": paper["title"]})
            partial_summaries.append(LLM.call("large", prompt))

        if len(partial_summaries) == 1:
            return partial_summaries[0]

        merge_prompt = render_template("""
You are an expert academic summarizer.

Task:
- Merge the following partial summaries into a single coherent paper summary.
- Retain ALL inline citations [{{ paper_id }}] for different papers.
- Do not refer to the paper as 'first', 'second', etc. Just mention [{{ paper_id }}] as citation.
- Discuss overall methods, results, limitations, and trends.
- Use formal academic language.
- Structure with introduction, body, and conclusion.

Partial summaries:
{{ summaries | tojson }}

Final paper summary:
""", {"summaries": partial_summaries, "paper_id": paper["id"]})

        return LLM.call("large", merge_prompt)

    # Async wrapper
    async def _summarize_single_paper(self, query: str, paper: Dict) -> str:
        return await asyncio.to_thread(self._summarize_single_paper_sync, query, paper)

    # Main
    async def run(self, query: str, papers: List[Dict]) -> str:
        papers_with_content = await self._load_paper_contents(papers)
        logger.info(f"[INFO] Summarizing {len(papers_with_content)} papers concurrently")

        tasks = [self._summarize_single_paper(query, paper) for paper in papers_with_content]
        paper_summaries = await asyncio.gather(*tasks)

        merge_prompt = render_template("""
You are an expert academic literature reviewer.

Task:
- Combine the following paper summaries into a single cohesive literature review.
- Integrate all papers into a unified narrative.
- Do not refer to the paper as 'first', 'second', etc. Just mention [{{ paper_id }}] for citations.
- Retain ALL inline citations [{{ paper_id }}] for different papers.
- Discuss overall trends, contrasts, methods, and limitations.
- Structure with introduction (concepts), body (methods/details), and conclusion.
- Use formal academic language.
- Target ~1000 words.

Research context:
"{{ q }}"

Paper summaries (with inline citations):
{{ summaries | tojson }}

Final literature review:
""", {"q": query, "summaries": paper_summaries})

        final_summary = LLM.call("large", merge_prompt)

        references = "\n".join(
            f"[{p['id']}] {p['title']}, {', '.join(p.get('authors', []))}, {p.get('url', '')}"
            for p in papers
        )

        return f"{final_summary}\n\nReferences:\n{references}"
