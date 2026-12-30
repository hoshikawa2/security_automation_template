from datetime import datetime, timezone
from typing import Any

def invoke_mock(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    timestamp = datetime.now(timezone.utc).isoformat()
    action = {"timestamp": timestamp, "mcp_server": "security_mock", "tool": tool, "arguments": arguments, "mode": "MOCK_NO_SIDE_EFFECTS", "log": f"[MOCK] tool={tool} args={arguments} | nenhuma alteração real foi executada"}
    if tool.startswith("prepare_"):
        action.update(status="BLOCKED_APPROVAL", result="Plano preparado; aprovação explícita obrigatória.")
    else:
        action.update(status="EXECUTED_SIMULATED", result=f"Evidência simulada retornada por {tool}.")
    return action


def approve_mock(operation: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Simulate the post-approval executor without changing a real system."""
    timestamp = datetime.now(timezone.utc).isoformat()
    result = "Endpoint host isolado de forma simulada." if operation == "prepare_containment" else "Credencial revogada de forma simulada."
    return {"timestamp": timestamp, "mcp_server": "security_mock", "tool": operation.replace("prepare_", "execute_"), "arguments": arguments, "mode": "MOCK_NO_SIDE_EFFECTS", "status": "SIMULATED_MUTATION_COMPLETED", "result": result, "log": f"[MOCK-APPROVED] operation={operation} | alteração somente simulada"}
