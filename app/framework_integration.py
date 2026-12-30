"""Native OCI Agent Framework integration used by this template.

The security domain code remains local to the template, while channel
normalization, cognitive planning and workflow contracts come from the
installed ``agent_framework`` package.
"""
import os
from pathlib import Path
from typing import Any

from agent_framework.channels.gateway import ChannelGateway
from agent_framework.routing.cognitive_router import CognitiveCompiler, CognitiveProtocol, CognitiveRouter
from agent_framework.routing.models import RouteDecision
from agent_framework.workflows import FileWorkflowRepository, WorkflowDefinition, WorkflowEdge, WorkflowNode

PROJECT_ROOT = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "workflows" / "security_containment.active.yaml").exists()
)
WORKFLOW_ROOT = PROJECT_ROOT / "workflows"
WORKFLOW_NAMES = {
    "specialist_fanout": "security_investigation",
    "transactional_workflow": "security_investigation",
    "approval_gated_execution": "security_containment",
    "direct_response": "security_summary",
}


def create_channel_gateway() -> ChannelGateway:
    return ChannelGateway(input_mode="embedded")


def create_cognitive_router() -> CognitiveRouter:
    protocols = [
        CognitiveProtocol("direct_response", "single_security_supervisor", "Direct security response."),
        CognitiveProtocol("specialist_fanout", "parallel_read_only_investigation", "Independent read-only specialist investigation.", risk="medium"),
        CognitiveProtocol("transactional_workflow", "deterministic_security_workflow", "Deterministic workflow for a prepared operation.", risk="high", transactional=True),
        CognitiveProtocol("approval_gated_execution", "approval_then_security_action", "Action held until explicit approval.", risk="high", transactional=True),
    ]
    # Bounded is the safe default. Set COGNITIVE_EXECUTION_MODE=dynamic only
    # when the deployment explicitly accepts allowlisted compiler bindings.
    execution_mode = os.getenv("COGNITIVE_EXECUTION_MODE", "bounded").strip().lower()
    compiler = CognitiveCompiler(
        builders={
            "direct_response": ("security_agent", 1, 1),
            "specialist_fanout": ("security_supervisor", 4, 1),
            "transactional_workflow": ("security_workflow", 1, 1),
            "approval_gated_execution": ("security_workflow", 1, 1),
        }
    )
    return CognitiveRouter(
        protocols=protocols,
        execution_mode=execution_mode,
        semantic=False,
        compiler=compiler,
    )


def native_route_decision(plan: Any) -> RouteDecision:
    is_fanout = plan.protocol == "specialist_fanout"
    return RouteDecision(
        route="security_agent",
        agent="security_agent",
        intent=plan.protocol,
        confidence=0.95,
        reason=plan.reason,
        method="keyword",
        mcp_tools=[] if is_fanout else list(plan.capabilities),
        metadata={
            "confirmation_required": bool(plan.approval_required),
            "multi_intent_plan": {
                "operations": [
                    {"agent": agent, "intent": plan.protocol}
                    for agent in plan.specialist_agents
                ] if is_fanout else [],
            },
        },
    )


def compile_workflow_contract(plan: Any) -> WorkflowDefinition:
    """Build and validate a native framework WorkflowDefinition contract.

    The application-specific MCP actions remain registered by the security
    template. The framework validates the graph shape and pause contract.
    """
    # Prefer the framework's versioned declarative workflow repository. The
    # programmatic fallback keeps the module usable when this file is copied
    # into a smaller application without the template workflow directory.
    workflow_name = WORKFLOW_NAMES.get(plan.protocol)
    if plan.protocol == "approval_gated_execution" and "prepare_credential_revocation" in plan.capabilities:
        workflow_name = "security_credential_revocation"
    if workflow_name and WORKFLOW_ROOT.exists():
        try:
            return FileWorkflowRepository(WORKFLOW_ROOT).get_active(workflow_name)
        except (FileNotFoundError, ValueError):
            pass

    if plan.approval_required:
        operation = "execute_containment" if "prepare_containment" in plan.capabilities else "execute_credential_revocation"
        nodes = [
            WorkflowNode(id="inspect", action="mcp_tool", input={"tool_name": plan.capabilities[0], "arguments": {}}),
            WorkflowNode(id="prepare", action="mcp_tool", input={"tool_name": plan.capabilities[-1], "arguments": {}}, pause={"enabled": True, "expected_input": {"key": "approval", "allowed_values": ["YES", "NO"], "reprompt": "Approve?"}}),
            WorkflowNode(id="execute", action="security_executor", input={"operation": operation}, side_effect=True, compensation={"action": "security_compensation", "input": {}}),
        ]
        edges = [WorkflowEdge.model_validate({"from": "inspect", "to": "prepare"}), WorkflowEdge.model_validate({"from": "prepare", "to": "execute"}), WorkflowEdge.model_validate({"from": "execute", "to": "END"})]
    else:
        nodes = [WorkflowNode(id="collect", action="security_collect", input={"capabilities": list(plan.capabilities)}), WorkflowNode(id="consolidate", action="security_consolidate", input={})]
        edges = [WorkflowEdge.model_validate({"from": "collect", "to": "consolidate"}), WorkflowEdge.model_validate({"from": "consolidate", "to": "END"})]
    return WorkflowDefinition(name=f"security_{plan.protocol}", version=1, start=nodes[0].id, nodes=nodes, edges=edges)
