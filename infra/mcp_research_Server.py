# infra/mcp_server.py

"""
MCP Server – Modular Compute Platform (Infra Layer)
===================================================

This module provides infrastructure to run a **Modular Compute Platform (MCP) server**,
which exposes tools for academic research retrieval and processing. The MCP server
is designed to be lightweight, thread-safe, and always accessible to research or
deployment agents.

Architecture Overview
---------------------

1. **Purpose**
   - Provides a centralized, callable backend for computational tools.
   - Supports asynchronous or remote execution of resource-intensive tasks:
       - Paper search
       - Paper download
       - Listing stored papers
       - Reading paper contents

2. **Tools Integration**
   - Tools are imported from `arxiv_mcp_server.tools`:
       - `handle_search`: Searches arXiv for papers based on a query
       - `handle_download`: Downloads paper PDFs to local storage
       - `handle_list_papers`: Lists all stored papers
       - `handle_read_paper`: Reads and returns paper content or metadata
   - Tools are registered with `FastMCP` server using `server.tool()` decorators.

3. **Server Lifecycle**
   - `create_mcp_server()`: Instantiates `FastMCP` and registers all tools.
   - `start_server_once()`:
       - Starts MCP server exactly once in a background daemon thread.
       - Thread-safe: uses `_server_lock` to prevent multiple starts.
       - Sets `_server_started` flag after server is running.
       - Uses `uvicorn` to serve the FastAPI/streamable interface.
   - `ensure_mcp_running()`: Public helper to start server safely if not already running.

4. **Thread-Safety and Singleton Behavior**
   - `_server_lock`: Ensures that only one thread can start the server at a time.
   - `_server_started`: Prevents multiple server instances from being spawned.
   - `_server_thread`: Holds reference to the background thread running the server.

5. **Integration in Agentic Architecture**
   - The MCP server acts as a **remote tool execution layer** for agents:
       - `RetrievalAgent` calls `handle_search` and `handle_download`
       - `DraftAgent` calls `handle_read_paper`
   - Decouples compute-heavy I/O operations from agent logic, enabling:
       - Asynchronous operation
       - Scalability
       - Modular tool swapping
   - Ensures that agents remain lightweight and focused on reasoning and summarization.

6. **Usage Example**
```python
from infra.mcp_server import start_server_once, MCP_URI

# Start MCP server safely
start_server_once()

# Agents can now use MCP_URI to call tools asynchronously
# e.g., RetrievalAgent or DraftAgent
"""

import threading
import time
import logging
import uvicorn

from mcp.server import FastMCP

from arxivmcpserver.src.arxiv_mcp_server.tools import (handle_search,
    handle_download,
    handle_list_papers,
    handle_read_paper,
)

logger = logging.getLogger(__name__)

HOST, PORT = "127.0.0.1", 5002
MCP_URI = f"http://{HOST}:{PORT}/mcp"

_server_thread: threading.Thread | None = None
_server_lock = threading.Lock()
_server_started = False


def create_mcp_server() -> FastMCP:
    server = FastMCP()

    server.tool()(handle_list_papers)
    server.tool()(handle_search)
    server.tool()(handle_download)
    server.tool()(handle_read_paper)

    return server


def start_server_once() -> None:
    """
    Start the MCP server exactly once in a background thread.
    Safe to call multiple times.
    """
    global _server_started, _server_thread

    with _server_lock:
        if _server_started:
            logger.debug("MCP server already running")
            return

        server = create_mcp_server()

        def _run():
            logger.info("Starting MCP server on %s:%s", HOST, PORT)
            uvicorn.run(
                server.streamable_http_app,
                host=HOST,
                port=PORT,
                log_level="info",
                access_log=False,
            )

        _server_thread = threading.Thread(target=_run, daemon=True)
        _server_thread.start()

        # Give uvicorn time to bind the port
        time.sleep(1.5)

        _server_started = True
        logger.info("MCP server started successfully")


def ensure_mcp_running() -> None:
    """
    Public helper to ensure MCP server is running.
    """
    start_server_once()
