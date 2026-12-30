import asyncio
import uuid
import logging
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .mcp_service import MCPService
from .workflow_examples import definition_for
from app.workflows.agent_graph import SecurityAgentGraph
from app.framework_integration import create_cognitive_router
from app.framework_runtime import create_enterprise_router, create_framework_runtime
from agent_framework.observer import shutdown as shutdown_global_observer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("security_agent")
app = FastAPI(title="Security Automation Agent")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
# Domain policy feeds a native Agent Framework RouteDecision. The cognitive
# planner itself is instantiated below from agent_framework.routing.
mcp = MCPService()
framework_runtime = create_framework_runtime()
framework_cognitive_router = create_cognitive_router()
framework_enterprise_router = create_enterprise_router(
    framework_runtime, framework_cognitive_router
)
security_graph = SecurityAgentGraph(
    mcp=mcp,
    enterprise_router=framework_enterprise_router,
    channel_gateway=framework_runtime.channel_gateway,
)
router = security_graph.domain_router
framework_channel_gateway = security_graph.channel_gateway
pending_operations: dict[str, dict[str, Any]] = {}

class MessageEnvelope(BaseModel):
    channel: str = "web"
    tenant_id: str = "default"
    payload: dict[str, Any] = Field(default_factory=dict)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "security_agent",
        "mcp_mode": mcp.mode,
        "framework_runtime": {
            "llm": framework_runtime.llm.__class__.__name__,
            "channel_gateway": framework_runtime.channel_gateway.__class__.__name__,
            "agent_profiles": [p.agent_id for p in framework_runtime.agent_profiles.list_profiles()],
        },
        "cognitive_router": {
            "enabled": True,
            "execution_mode": framework_cognitive_router.execution_mode,
            "enterprise_router": framework_enterprise_router.__class__.__name__,
        },
    }

@app.get("/ready")
async def ready():
    return {
        "status": "ready",
        "agent_id": "security_agent",
        "framework_runtime": "ready",
        "cognitive_router": "ready",
    }


@app.on_event("shutdown")
async def shutdown():
    await shutdown_global_observer()

@app.post("/gateway/message")
async def message(envelope: MessageEnvelope):
    payload = envelope.payload
    normalized = await framework_channel_gateway.normalize(envelope.channel, payload)
    text = str(normalized.text or "")
    session_id = str(normalized.session_id or payload.get("session_id") or f"global:{uuid.uuid4()}")
    graph_state = await security_graph.run(text=text, session_id=session_id)
    plan = graph_state["plan"]
    workflow = definition_for(plan.topology)
    native_cognitive_plan = graph_state.get("native_plan", {})
    native_workflow_contract = graph_state.get("workflow_contract", {})
    workflow_inputs = {"text": text, "session_id": session_id, "risk": plan.risk, "endpoint_id": payload.get("endpoint_id"), "identity_user_id": payload.get("identity_user_id")}
    logger.info("router.cognitive.plan session=%s plan=%s", session_id, plan.as_dict())
    tools = list(graph_state.get("tools") or [])
    execution_strategy = graph_state.get("execution_strategy", "unknown")
    elapsed_ms = graph_state.get("execution_elapsed_ms", 0)
    logger.info("router.cognitive.execution session=%s protocol=%s strategy=%s tools=%s elapsed_ms=%s", session_id, plan.protocol, execution_strategy, len(tools), elapsed_ms)
    logs = list(graph_state.get("logs") or [])
    workflow_steps = ["GRAPH_STARTED", "ROUTE_DECISION", "BRANCH_EXECUTED", "GRAPH_CONSOLIDATED"]
    if plan.approval_required:
        pending_operations[session_id] = {"operation": next((item for item in plan.capabilities if item.startswith("prepare_")), "prepare_containment"), "text": text, "plan": plan.as_dict(), "workflow": workflow, "arguments": workflow_inputs, "results": tools}
        workflow_steps.append("WAITING_APPROVAL")
    elif plan.protocol == "specialist_fanout":
        workflow_steps.append("EVIDENCE_CONSOLIDATED")
    else:
        workflow_steps.append("RESPONSE_CONSOLIDATED")
    return {"text": graph_state.get("answer", ""), "agent_id": "security_agent", "session_id": session_id, "metadata": {"route": "security_agent", "cognitive_plan": plan.as_dict(), "framework_cognitive_plan": native_cognitive_plan, "enterprise_route_decision": graph_state.get("enterprise_route_decision", {}), "framework_native": {"channel_gateway": framework_channel_gateway.__class__.__name__, "cognitive_router": framework_cognitive_router.__class__.__name__, "enterprise_router": framework_enterprise_router.__class__.__name__, "state_graph": security_graph.graph.__class__.__name__, "workflow_definition": native_workflow_contract}, "workflow_id": workflow["workflow_id"], "workflow_definition": workflow, "execution_mode": native_cognitive_plan.get("execution_mode", "bounded"), "execution_strategy": execution_strategy, "execution_elapsed_ms": elapsed_ms, "mcp_mode": mcp.mode, "final_status": graph_state.get("final_status"), "workflow_stage": graph_state.get("workflow_stage"), "workflow_steps": workflow_steps, "approval_available": plan.approval_required, "audit_logs": logs, "mcp_results": tools}}


class ApprovalRequest(BaseModel):
    session_id: str
    approved_by: str = "demo-operator"


@app.post("/gateway/approve")
async def approve(request: ApprovalRequest):
    pending = pending_operations.pop(request.session_id, None)
    if not pending:
        return {"text": "Nenhuma operação pendente foi encontrada para esta sessão.", "agent_id": "security_agent", "session_id": request.session_id, "metadata": {"final_status": "NO_PENDING_OPERATION", "workflow_stage": "NOT_FOUND", "mcp_mode": mcp.mode}}
    operation = pending["operation"]
    approval_arguments = dict(pending.get("arguments") or {})
    approval_arguments["approved_by"] = request.approved_by
    result = await asyncio.to_thread(mcp.approve, operation, approval_arguments)
    blocked = result["status"] == "OCI_MUTATION_BLOCKED"
    final_status = "OCI_MUTATION_BLOCKED" if blocked else ("SIMULATED_CONTAINMENT_COMPLETED" if operation == "prepare_containment" else "SIMULATED_CREDENTIAL_REVOCATION_COMPLETED")
    stage = "MUTATION_BLOCKED_BY_ADAPTER" if blocked else "SIMULATED_ACTION_COMPLETED"
    return {"text": "A aprovação foi registrada, mas o adaptador OCI mantém a mutação bloqueada." if blocked else result["result"], "agent_id": "security_agent", "session_id": request.session_id, "metadata": {"route": "security_agent", "workflow_id": pending["workflow"]["workflow_id"], "workflow_definition": pending["workflow"], "mcp_mode": mcp.mode, "final_status": final_status, "workflow_stage": stage, "workflow_steps": ["PLAN_CREATED", "CAPABILITIES_EXECUTED", "WAITING_APPROVAL", "APPROVAL_RECEIVED", stage], "approved_by": request.approved_by, "audit_logs": [f"Aprovação recebida por {request.approved_by}", result["log"]], "mcp_results": [result]}}
