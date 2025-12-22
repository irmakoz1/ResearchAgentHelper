# agents/research/types.py
from typing import List, Dict, Optional
from dataclasses import dataclass

@dataclass
class QueryRewriteResult:
    refactored_question: str
    arxiv_query: str
    needs_approval: bool = True

@dataclass
class ResearchResult:
    draft: str
    papers: List[Dict]


class AgentTool:
    """Base class for high-level agents callable by LLM."""
    name: str

    async def run(self, *args, **kwargs) -> dict:
        """Execute the agent and return structured result."""
        raise NotImplementedError
