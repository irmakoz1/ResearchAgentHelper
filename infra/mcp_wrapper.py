
import asyncio, json, threading, time, uvicorn
from typing import Any, Dict, List

import asyncio
import json
import time
import tempfile
import subprocess
import platform
import os

from mcp.server import FastMCP
from fastmcp import Client as MCPClient

import uvicorn
import logging
from fastmcp import Client as MCPClient
logger = logging.getLogger(__name__)

# MCP endpoint (server must already be running)
MCP_URI = "http://127.0.0.1:5002/mcp"


class MCPWrapper:
    """
    Async context manager around FastMCP client.
    Responsible only for calling MCP tools.
    """

    def __init__(self, name: str):
        self.name = name
        self.client: MCPClient | None = None

    async def __aenter__(self):
        self.client = MCPClient(MCP_URI)
        await self.client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        if self.client:
            await self.client.__aexit__(exc_type, exc, tb)

    async def call(self, tool: str, args: dict):
        try:
            return await self.client.call_tool(tool, args)
        except Exception as e:
            logger.error(
                "MCP call failed [agent=%s tool=%s]",
                self.name,
                tool,
                exc_info=e,
            )
            return None