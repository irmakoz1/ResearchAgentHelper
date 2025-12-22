"""
LaTeX & Literature MCP Server

This module implements a **FastMCP-based server** that provides tools for
 LaTeX template handling, literature insertion, PDF compilation,
and auxiliary file management. It is designed as a backend service for
deployment agents in a multi-agent system, allowing distributed
and programmatic tool execution.

Architecture Overview

1. **Purpose**
   - Exposes LaTeX-related workflows as callable MCP tools.
   - Supports deployment agents (e.g., `DeploymentAgent`) in:
       - Saving LaTeX templates
       - Inserting literature reviews and references
       - Compiling LaTeX files into PDFs
       - Cleaning auxiliary LaTeX files
       - Listing available summary files
   - Ensures consistent, reproducible workflows for autonomous agents.

2. **MCP Tools**
   - **save_latex_template(filename, latex_content)**: Save a LaTeX template to disk.
   - **insert_literature_and_references(filename, summary_file)**:
       - Inserts literature review and references from a summary file.
       - Handles placeholders (`%%LITERATURE_REVIEW%%`, `%%REFERENCES%%`) or creates chapters if missing.
       - Escapes LaTeX special characters and preserves formatting.
   - **list_summary_files()**: Returns all `.txt` files in `summaries/` folder.
   - **health_check()**: Simple server health probe.
   - **compile_latex_to_pdf(filename)**:
       - Compiles LaTeX files using `pdflatex`.
       - Handles missing packages and retries compilation.
       - Returns path to generated PDF or `None` on failure.
   - **clean_latex_aux_files(filename)**: Deletes auxiliary LaTeX files, keeping only `.tex` and `.pdf`.

3. **Server Lifecycle**
   - **start_server_once()**: Starts the MCP server in a background thread.
       - Thread-safe: ensures only one instance runs per process.
       - Uses `_server_lock` and `_server_started` flag.
       - MCP server serves FastAPI endpoints for all registered tools.
   - **_server_thread**: Holds reference to the background server thread.

4. **Integration in Architecture**
   - Serves as a **compute and I/O backend** for the `DeploymentAgent`.
   - Allows the orchestrator to coordinate agentic workflows:
       - Research draft → LaTeX template → Literature insertion → PDF compilation
   - Decouples compute-heavy tasks from reasoning agents, supporting asynchronous
     and distributed execution.

5. **Directories**
   - `OUTPUT_DIR`: Stores LaTeX files and generated PDFs.
   - `SUMMARIES_DIR`: Stores literature summaries to be inserted into LaTeX templates.

6. **Thread Safety**
   - MCP server startup is guarded to prevent multiple threads from launching
     separate instances.
   - Provides a programmatic, safe entry point for agents or scripts to ensure
     the server is running.

7. **Usage Example**
```python
from infra.server_deployment_MCP import start_server_once, MCP_URI

# Start MCP server
start_server_once()

# DeploymentAgent can now call MCP tools via MCP_URI
# e.g., save_latex_template, insert_literature_and_references, compile_latex_to_pdf
"""


from pathlib import Path
import threading
import re
import time
import uvicorn
from langchain_ollama import ChatOllama
from langchain.messages import HumanMessage

from mcp.server import FastMCP
from fastmcp import Client as MCPClient
import subprocess
from pathlib import Path
import shutil
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


OUTPUT_DIR = Path("output")

# CONFIG
HOST, PORT = "127.0.0.1", 5003
MCP_URI = f"http://{HOST}:{PORT}/mcp"

OUTPUT_DIR = Path("output")
SUMMARIES_DIR = Path("summaries")

OUTPUT_DIR.mkdir(exist_ok=True)
SUMMARIES_DIR.mkdir(exist_ok=True)

# MCP SERVER FACTORY (decorators)

server = FastMCP(name="latex-literature-agent")



@server.tool()
def save_latex_template(filename: str, latex_content: str) -> str:
    path = OUTPUT_DIR / filename
    path.write_text(latex_content, encoding="utf-8")
    return f"LaTeX template saved to {path}"
@server.tool()
def insert_literature_and_references(filename: str, summary_file: str) -> str:
    """
    Inserts literature review and references into an existing LaTeX template.
    - Preserves LLM-generated structure
    - Creates Literature Review / References if missing
    - Never overwrites content
    """

    latex_path = OUTPUT_DIR / filename
    summary_path = SUMMARIES_DIR / summary_file

    latex = latex_path.read_text(encoding="utf-8")
    summary = summary_path.read_text(encoding="utf-8")

    match = re.split(r"\nReferences:\n", summary, maxsplit=1)

    literature_text, references_text = match

    def latex_escape(text: str) -> str:
        specials = {
            "\\": r"\\",
            "&": r"\&",
            "%": r"\%",
            "_": r"\_",
            "$": r"\$",
            "#": r"\#",
            "{": r"\{",
            "}": r"\}",
            "^": r"\^{}",
            "~": r"\~{}",
        }
        for k, v in specials.items():
            text = text.replace(k, v)
        return text

    literature_tex = latex_escape(literature_text.strip())

    bib_items = [
        f"\\bibitem{{ref{i}}} {latex_escape(ref.strip())}"
        for i, ref in enumerate(references_text.strip().splitlines(), start=1)
        if ref.strip()
    ]

    bibliography = (
        "\\begin{thebibliography}{99}\n"
        + "\n\n".join(bib_items)
        + "\n\\end{thebibliography}"
    )

    def insert_literature(latex: str) -> str:
        if "%%LITERATURE_REVIEW%%" in latex:
            return latex.replace("%%LITERATURE_REVIEW%%", literature_tex, 1)

        if r"\chapter{Literature Review}" in latex:
            return latex.replace(
                r"\chapter{Literature Review}",
                r"\chapter{Literature Review}\n" + literature_tex,
                1
            )

        literature_block = (
            "\n\\chapter{Literature Review}\n"
            + literature_tex
            + "\n"
        )

        if r"\chapter{Introduction}" in latex:
            return latex.replace(
                r"\chapter{Introduction}",
                r"\chapter{Introduction}\n" + literature_block,
                1
            )

        if "\\begin{document}" in latex:
            return latex.replace(
                "\\begin{document}",
                "\\begin{document}\n" + literature_block,
                1
            )

        return latex

    latex = insert_literature(latex)

    def insert_references(latex: str) -> str:
        if "%%REFERENCES%%" in latex:
            return latex.replace("%%REFERENCES%%", bibliography, 1)

        if r"\chapter{References}" in latex:
            return latex.replace(
                r"\chapter{References}",
                r"\chapter{References}\n" + bibliography,
                1
            )

        if "\\end{document}" in latex:
            return latex.replace(
                "\\end{document}",
                bibliography + "\n\n\\end{document}",
                1
            )

        return latex + "\n\n" + bibliography

    latex = insert_references(latex)


    if "\\begin{document}" not in latex:
        latex = "\\begin{document}\n" + latex

    if "\\end{document}" not in latex:
        latex += "\n\n\\end{document}\n"

    latex_path.write_text(latex, encoding="utf-8")

    return f"Inserted literature review and references from '{summary_file}'"



@server.tool()
def list_summary_files() -> list[str]:
    return [f.name for f in SUMMARIES_DIR.glob("*.txt")]


@server.tool()
def health_check() -> str:
    return "ok"


@server.tool()
def compile_latex_to_pdf(filename: str) -> Optional[str]:
    """
    Compile a LaTeX file into PDF using pdflatex.
    Returns full path to PDF or None if compilation fails.
    """
    tex_path = OUTPUT_DIR / filename
    pdf_path = OUTPUT_DIR / f"{tex_path.stem}.pdf"
    log_path = OUTPUT_DIR / f"{tex_path.stem}.log"

    if not tex_path.exists():
        logger.error("LaTeX file not found: %s", tex_path)
        return None

    if shutil.which("pdflatex") is None:
        logger.warning("pdflatex not installed. PDF not generated.")
        return None

    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        logger.info("[PDF] Compilation attempt %d for %s", attempt, tex_path.name)
        proc = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", tex_path.name],
            cwd=OUTPUT_DIR,
            capture_output=True,
            text=True
        )
        log = proc.stdout + proc.stderr
        log_path.write_text(log, encoding="utf-8")

        # Detect missing packages
        missing = [line.split("File `")[1].split("`")[0]
                   for line in log.splitlines()
                   if "File `" in line and "not found" in line]
        if missing:
            logger.warning("[PDF] Missing packages detected: %s", missing)
            for pkg in missing:
                if shutil.which("mpm"):
                    logger.info("[PDF] Installing missing package '%s' via MiKTeX...", pkg)
                    subprocess.run(["mpm", "--install", pkg], check=False)
                # Comment out missing \usepackage
                tex_content = tex_path.read_text(encoding="utf-8")
                tex_content = tex_content.replace(
                    f"\\usepackage{{{pkg}}}", f"% \\usepackage{{{pkg}}}  % MISSING"
                )
                tex_path.write_text(tex_content, encoding="utf-8")
            continue  # Retry after handling missing packages

        if proc.returncode != 0:
            logger.error("[PDF] pdflatex returned error code %d", proc.returncode)
            logger.error("[PDF] Last 20 lines of log:\n%s", "\n".join(log.splitlines()[-20:]))
            return None

        if pdf_path.exists():
            logger.info("[PDF] PDF successfully created: %s", pdf_path)
            return str(pdf_path)

    logger.error("[PDF] Compilation failed after %d attempts. See log: %s", max_attempts, log_path)
    return None


@server.tool()
def clean_latex_aux_files(filename: str) -> str:
    """
    Delete auxiliary LaTeX files for a given .tex file.
    Keeps only the PDF and the .tex source.
    """
    tex_path = OUTPUT_DIR / filename
    base = tex_path.stem

    extensions_to_remove = [
        ".aux", ".toc", ".out", ".bbl", ".bcf", ".lof", ".lot", ".blg"
    ]

    removed_files = []
    for ext in extensions_to_remove:
        file_path = OUTPUT_DIR / f"{base}{ext}"
        if file_path.exists():
            file_path.unlink()
            removed_files.append(file_path.name)
            logger.info("[PDF] Removed auxiliary file: %s", file_path.name)

    return f"Removed auxiliary files: {', '.join(removed_files)}" if removed_files else "No auxiliary files found."


# SERVER STARTUP (threaded, programmatic)

_server_thread: threading.Thread | None = None
_server_lock = threading.Lock()
_server_started = False

def start_server_once():
    """Start FastMCP server exactly once."""
    global _server_thread, _server_started

    with _server_lock:
        if _server_started:
            return

        def _run():
            uvicorn.run(
                server.streamable_http_app,
                host=HOST,
                port=PORT,
                log_level="info",
                access_log=False,
            )

        _server_thread = threading.Thread(target=_run, daemon=True)
        _server_thread.start()

        time.sleep(1.5)
        _server_started = True
        print(f"[MCP] Server started on {HOST}:{PORT}")


if __name__ == "__main__":
    start_server_once()
    print(f"MCP server running at {MCP_URI}")

