
# agents/deploymentagent.py

"""
DeploymentAgent Module

This module defines the `DeploymentAgent` class, which provides a modular semi-interactive procedural workflow
for generating academic LaTeX documents and compiling them into PDFs. It integrates
with a shared LLM provider (`LLMProvider`) for template generation and the FastMCP
server for remote tool execution (e.g., inserting literature, compiling LaTeX).

Architecture Overview

1. **LLM Integration**
   - Uses a singleton `LLMProvider` instance (`LLM`) to access different-sized
     models (small, medium, large) for generating LaTeX templates.
   - The `generate_latex_template` method constructs a structured prompt based on
     the document type and delegates the generation to the LLMProvider.

2. **Document Workflow**
   - `_validate_summary_file`: Ensures that the summary file exists in the `summaries/` directory.
   - `run`: Main workflow for document deployment:
       a. Starts the MCP server (once per session).
       b. Generates a LaTeX template for the specified document type using the LLM.
       c. Saves the generated LaTeX file to the `output/` directory.
       d. Calls MCP tools:
           - `insert_literature_and_references`: Populates the LaTeX with literature review and references.
           - `compile_latex_to_pdf`: Compiles the LaTeX document into a PDF.
           - `clean_latex_aux_files`: Removes auxiliary compilation files.
       e. Allows user review of the LaTeX file before compilation.
       f. Returns paths to the LaTeX and compiled PDF files.

3. **MCP (Modular Compute Platform) Integration**
   - Uses `fastmcp.Client` to interact asynchronously with MCP tools.
   - Delegates compute-intensive or external operations to MCP, keeping the
     agent lightweight.

4. **File Management**
   - `OUTPUT_DIR` stores generated LaTeX files.
   - Timestamped filenames prevent collisions and maintain a history of outputs.

5. **User Interaction**
   - Prompts for document type and summary file if not provided.
   - Opens the generated LaTeX in the system editor for manual review.
   - Requires explicit approval before compiling PDF.

6. **Logging**
   - Uses Python `logging` to track key workflow steps, including LaTeX saving,
     user decisions, and PDF compilation results.

Example Usage
```python
agent = DeploymentAgent()
result = await agent.run(doc_type="master_thesis", summary_file="my_summary.txt")
print(result["tex_file"], result["pdf_file"])
"""

import time
import asyncio
import re
from pathlib import Path
from datetime import datetime
import os
import platform
from langchain_ollama import ChatOllama
from langchain.messages import HumanMessage
from fastmcp import Client
import subprocess
import infra.server_deployment_MCP as server
#import server_deployment_MCP as server
from pathlib import Path
from fastmcp import Client
from langchain_ollama import ChatOllama
from langchain.messages import HumanMessage
import re
import platform
import subprocess
from datetime import datetime
import textwrap
from core.llm import LLM

import asyncio
import os
import platform
import subprocess
from pathlib import Path
from datetime import datetime
from langchain_ollama import ChatOllama
import logging
import infra.server_deployment_MCP as server
from fastmcp import Client




logger = logging.getLogger(__name__)

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

MCP_URL = "http://127.0.0.1:5003/mcp"

class DeploymentAgent:
    """Modular DeploymentAgent: LaTeX generation + PDF compilation."""

    def __init__(self):
        self.name = "DeploymentAgent"
        self.model_size = "large"
        self.output_dir = OUTPUT_DIR

    async def generate_latex_template(self, doc_type: str) -> str: #template empty also if not approved saves anyway should not save.
        """Generate LaTeX template for given document type using LLM."""
        doc_map = {
            "master_thesis": ("MASTER THESIS", "book"),
            "research_report": ("RESEARCH REPORT", "report"),
            "dissertation": ("DISSERTATION", "book"),
            "research_proposal": ("RESEARCH PROPOSAL", "report"),
    }

    # Normalize input
        doc_type_normalized = doc_type.lower().strip()

    # Use known mapping if exists, else fallback to user input
        if doc_type_normalized in doc_map:
            doc_name, doc_class = doc_map[doc_type_normalized]
        else:
        # For unknown types, pass them directly to LLM
            doc_name = doc_type.strip().title()
        doc_class = "report"  # safe default
        prompt = textwrap.dedent(f"""
        You are a professional academic template maker. Generate a COMPLETE LaTeX {doc_name} TEMPLATE.

        Rules:
        - Use {doc_class} class
        - Include chapters (Introduction, Methods, Hypothesis, Conclusion, References etc.)
        - Introduction chapter MUST contain: %%LITERATURE_REVIEW%% placeholder
        - References/Bibliography chapter MUST contain: %%REFERENCES%% placeholder
        - Output only LaTeX code, no real content
        - Ensure it compiles with pdflatex
        """)
        latex = LLM.call(self.model_size, prompt)
        latex = latex.replace("```latex", "").replace("```", "").strip()

        return latex

    #def clean_latex(self, latex: str) -> str:
     #   latex = latex.replace("```latex", "").replace("```", "").replace("`", "")
      #  return latex

    def _validate_summary_file(self, summary_file: str) -> str:
        """Prompt user until a valid summary file exists in 'summaries/' folder."""
        summaries_dir = Path("summaries")
        while not summary_file or not (summaries_dir / summary_file).exists():
            summary_file = input(
                f"Summary does not exist in the folder. Enter summary file name that exist in '{summaries_dir}/'): "
            ).strip()
            if not (summaries_dir / summary_file).exists():
                print(f"File '{summary_file}' not found in '{summaries_dir}/'. Please try again.\n")
        return summary_file

    async def run(self, doc_type: str = None, summary_file: str = None) -> dict:
        """Full deployment workflow."""
        # Start MCP server
        server.start_server_once()
        await asyncio.sleep(1.5)

        if not doc_type:
            doc_type = input("Enter document type: research summary,research proposal, master thesis, dissertation etc.: ").strip().lower()
        if not summary_file:
            summary_file = input("Enter summary file name: This file should exist in the summaries folder. Write with the file extension like -output.txt : ").strip()
        summary_file = self._validate_summary_file(summary_file)
        async with Client(MCP_URL) as client:
            latex = await self.generate_latex_template(doc_type)
            #latex_clean = self.clean_latex(latex)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            tex_filename = f"{doc_type}_{timestamp}.tex"
            tex_path = OUTPUT_DIR / tex_filename

            with open(tex_path, "w", encoding="utf-8") as f:
                f.write(latex)
            logger.info("LaTeX saved to %s", tex_path)

            # Insert literature + references
            await client.call_tool("insert_literature_and_references", {
                "filename": tex_filename,
                "summary_file": summary_file
            })

            # User review
            editor = os.environ.get("EDITOR") or ("notepad" if platform.system() == "Windows" else "vi")
            subprocess.call([editor, str(tex_path)])

            approved = input("Do you approve this LaTeX for compilation? [y/n]: ").strip().lower()
            if approved != "y":
                logger.warning("User rejected LaTeX compilation. PDF will not be generated.")
                return {"tex_file": str(tex_path), "pdf_file": None}

            # Compile PDF
            pdf_file = await client.call_tool("compile_latex_to_pdf", {"filename": tex_filename})
            if pdf_file is None:
                logger.warning("PDF compilation failed. Returning None for pdf_file.")

            # Clean auxiliary files
            await client.call_tool("clean_latex_aux_files", {"filename": tex_filename})

        logger.info("Deployment workflow complete. LaTeX: %s, PDF: %s", tex_path, pdf_file)
        return {"tex_file": str(tex_path), "pdf_file": pdf_file}
