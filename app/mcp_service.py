import os
from typing import Any

from .mcp_mock import approve_mock, invoke_mock
from .mcp_oci import OCIRealMCP


class MCPService:
    """Single switch for mock and real OCI MCP implementations."""

    def __init__(self) -> None:
        self.mode = os.getenv("MCP_MODE", "mock").strip().lower()
        if self.mode not in {"mock", "oci"}:
            raise ValueError("MCP_MODE deve ser 'mock' ou 'oci'.")
        self.oci = OCIRealMCP() if self.mode == "oci" else None

    def invoke(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if self.mode == "oci":
            return self.oci.invoke(tool, arguments)
        return invoke_mock(tool, arguments)

    def approve(self, operation: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if self.mode == "oci":
            return self.oci.approve(operation, arguments)
        return approve_mock(operation, arguments)
