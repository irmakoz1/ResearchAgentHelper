from jinja2 import Template
from langchain_ollama import ChatOllama
from langchain.messages import HumanMessage

# Template helper

def render_template(template: str, ctx: dict) -> str:
    return Template(template).render(**ctx)

# LLM configuration

CONFIG = {
    "llm_small": "qwen3:0.6b",
    "llm_medium": "qwen:1.8b",
    "llm_large": "qwen3:1.7b",
    "max_retrieval_candidates": 5

}

# LLM Provider

class LLMProvider:
    """
    Shared LLM access layer.
    Safe to reuse across agents.
    """

    def __init__(self):
        self.small = ChatOllama(model=CONFIG["llm_small"], temperature=0.1)
        self.medium = ChatOllama(model=CONFIG["llm_medium"], temperature=0.15)
        self.large = ChatOllama(model=CONFIG["llm_large"], temperature=0.08)

    def call(self, size: str, prompt: str) -> str:
        model = getattr(self, size)
        return model.invoke([HumanMessage(content=prompt)]).content


# Singleton instance (intentional)
LLM = LLMProvider()
