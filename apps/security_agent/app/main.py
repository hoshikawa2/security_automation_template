import asyncio
import uuid
import logging
from time import perf_counter
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .cognitive_router import CognitiveRouter
from .mcp_service import MCPService
from .workflow_examples import definition_for

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("security_agent")
app = FastAPI(title="Security Automation Agent")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
router = CognitiveRouter()
mcp = MCPService()
pending_operations: dict[str, dict[str, Any]] = {}

class MessageEnvelope(BaseModel):
    channel: str = "web"
    tenant_id: str = "default"
    payload: dict[str, Any] = Field(default_factory=dict)


async def execute_capabilities(plan: Any, text: str, session_id: str) -> tuple[list[dict[str, Any]], str, int]:
    """Execute a plan using real concurrency only for allowlisted fan-out plans.

    MCP adapters are synchronous (the OCI SDK is synchronous), therefore each
    call is moved to a worker thread. ``gather`` preserves the capability order
    while allowing the I/O operations to overlap.
    """
    arguments = {"text": text, "session_id": session_id, "risk": plan.risk}
    started = perf_counter()
    is_fanout = plan.protocol == "specialist_fanout" and len(plan.capabilities) > 1
    if is_fanout:
        tools = list(await asyncio.gather(*(asyncio.to_thread(mcp.invoke, capability, arguments) for capability in plan.capabilities)))
        strategy = "concurrent_thread_pool"
    else:
        tools = [mcp.invoke(capability, arguments) for capability in plan.capabilities]
        strategy = "sequential_policy_execution"
    elapsed_ms = round((perf_counter() - started) * 1000)
    return tools, strategy, elapsed_ms

@app.get("/health")
async def health():
    return {"status": "ok", "service": "security_agent", "mcp_mode": mcp.mode, "cognitive_router": {"enabled": True, "execution_mode": "bounded"}}

@app.get("/ready")
async def ready():
    return {"status": "ready", "agent_id": "security_agent"}

@app.post("/gateway/message")
async def message(envelope: MessageEnvelope):
    payload = envelope.payload
    text = str(payload.get("text") or payload.get("message") or "")
    session_id = str(payload.get("session_id") or f"global:{uuid.uuid4()}")
    plan = router.plan(text)
    workflow = definition_for(plan.topology)
    workflow_inputs = {"text": text, "session_id": session_id, "risk": plan.risk, "endpoint_id": payload.get("endpoint_id"), "identity_user_id": payload.get("identity_user_id")}
    logger.info("router.cognitive.plan session=%s plan=%s", session_id, plan.as_dict())
    tools, execution_strategy, elapsed_ms = await execute_capabilities(plan, text, session_id)
    logger.info("router.cognitive.execution session=%s protocol=%s strategy=%s tools=%s elapsed_ms=%s", session_id, plan.protocol, execution_strategy, len(tools), elapsed_ms)
    logs = [f"CognitiveRouter: protocolo={plan.protocol}", f"Topologia: {plan.topology}", f"Executor: {execution_strategy} | duração={elapsed_ms}ms", f"Risco: {plan.risk} | aprovação obrigatória: {plan.approval_required}", f"Especialistas: {', '.join(plan.specialist_agents)}", f"Justificativa: {plan.reason}"] + [tool["log"] for tool in tools]
    workflow_steps = ["PLAN_CREATED", "CAPABILITIES_EXECUTED"]
    if plan.approval_required:
        pending_operations[session_id] = {"operation": next((item for item in plan.capabilities if item.startswith("prepare_")), "prepare_containment"), "text": text, "plan": plan.as_dict(), "workflow": workflow, "arguments": workflow_inputs, "results": tools}
        workflow_steps.append("WAITING_APPROVAL")
        final_status = "PROPOSED_APPROVAL_REQUIRED"
        answer = "Plano de resposta preparado. Nenhuma ação disruptiva foi executada; aprovação explícita seria necessária."
    elif plan.protocol == "specialist_fanout":
        workflow_steps.append("EVIDENCE_CONSOLIDATED")
        final_status = "SIMULATED_READ_ONLY_COMPLETED"
        answer = "Enriquecimento de segurança concluído. As evidências dos especialistas foram consolidadas sem efeitos colaterais."
    else:
        workflow_steps.append("RESPONSE_CONSOLIDATED")
        final_status = "SIMULATED_READ_ONLY_COMPLETED"
        answer = "Resumo de segurança concluído. Nenhuma alteração foi realizada no ambiente."
    return {"text": answer, "agent_id": "security_agent", "session_id": session_id, "metadata": {"route": "security_agent", "cognitive_plan": plan.as_dict(), "workflow_id": workflow["workflow_id"], "workflow_definition": workflow, "execution_mode": "bounded", "execution_strategy": execution_strategy, "execution_elapsed_ms": elapsed_ms, "mcp_mode": mcp.mode, "final_status": final_status, "workflow_stage": workflow_steps[-1], "workflow_steps": workflow_steps, "approval_available": plan.approval_required, "audit_logs": logs, "mcp_results": tools}}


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
