"""Native Agent Framework graph for the security automation template.

The graph is intentionally small and explicit.  CognitiveRouter chooses one
allowlisted branch; the graph owns execution order and the approval boundary.
Domain-specific MCP calls remain injected through ``MCPService``.
"""

from __future__ import annotations

import asyncio
from time import perf_counter
from typing import Any

from agent_framework.workflows import END, START, FrameworkStateGraph

from app.cognitive_router import SecurityIntentRouter
from app.framework_integration import (
    compile_workflow_contract,
    create_channel_gateway,
    create_cognitive_router,
    native_route_decision,
)
from app.state import SecurityGraphState
from app.agents.security_agent import specialist_catalog


class SecurityAgentGraph:
    """Compiled ``FrameworkStateGraph`` used by the security agent."""

    def __init__(self, *, mcp: Any, enterprise_router: Any | None = None, channel_gateway: Any | None = None):
        self.mcp = mcp
        self.specialists = specialist_catalog()
        self.domain_router = SecurityIntentRouter()
        # ``Cognitive_Router`` templates inject a CognitiveEnterpriseRouter
        # into the workflow.  Keep the argument optional so this graph remains
        # usable in small unit tests and legacy integrations.
        self.enterprise_router = enterprise_router
        self.channel_gateway = channel_gateway or create_channel_gateway()
        self.cognitive_router = getattr(enterprise_router, "cognitive_router", None) or create_cognitive_router()
        self.graph = self._build_graph()

    def _build_graph(self):
        builder = FrameworkStateGraph(SecurityGraphState)
        builder.add_node("route_decision", self.route_decision)
        builder.add_node("specialist_fanout", self.specialist_fanout)
        builder.add_node("transaction_prepare", self.transaction_prepare)
        builder.add_node("direct_response", self.direct_response)
        builder.add_node("approval_gate", self.approval_gate)
        builder.add_node("consolidate", self.consolidate)
        builder.add_edge(START, "route_decision")
        builder.add_conditional_edges(
            "route_decision",
            lambda state: state.get("next_node", "direct_response"),
            {
                "specialist_fanout": "specialist_fanout",
                "transaction_prepare": "transaction_prepare",
                "direct_response": "direct_response",
            },
        )
        builder.add_edge("specialist_fanout", "consolidate")
        builder.add_edge("transaction_prepare", "approval_gate")
        builder.add_edge("approval_gate", "consolidate")
        builder.add_edge("direct_response", "consolidate")
        builder.add_edge("consolidate", END)
        return builder.compile()

    async def route_decision(self, state: SecurityGraphState) -> dict[str, Any]:
        plan = self.domain_router.plan(state["text"])
        base_decision = native_route_decision(plan)
        if self.enterprise_router is not None:
            # This is the same extension point used by the framework's
            # Cognitive_Router templates. EnterpriseRouter performs the
            # normal route/state precedence first; CognitiveRouter then adds
            # the allowlisted topology metadata.
            decision = await self.enterprise_router.route(
                {
                    "user_text": state["text"],
                    "sanitized_input": state["text"],
                    "session_id": state["session_id"],
                    "agent_id": "security_agent",
                    "tenant_id": "default",
                    "history": [],
                }
            )
            # Preserve the security domain's registered capabilities. The
            # enterprise decision remains authoritative for route metadata;
            # this prevents an unrelated generic intent from inventing tools.
            if not decision.mcp_tools:
                decision = decision.model_copy(update={"mcp_tools": base_decision.mcp_tools})
        else:
            decision = await self.cognitive_router.plan(
                {"user_text": state["text"], "session_id": state["session_id"]},
                base_decision,
            )
        contract = compile_workflow_contract(plan)
        if plan.protocol == "specialist_fanout":
            next_node = "specialist_fanout"
        elif plan.approval_required:
            next_node = "transaction_prepare"
        else:
            next_node = "direct_response"
        return {
            "plan": plan,
            "native_plan": (decision.metadata or {}).get("cognitive", {}),
            "enterprise_route_decision": decision.model_dump(mode="json"),
            "workflow_contract": contract.model_dump(mode="json"),
            "next_node": next_node,
        }

    async def _invoke(self, plan: Any, text: str, session_id: str, *, concurrent: bool) -> dict[str, Any]:
        arguments = {"text": text, "session_id": session_id, "risk": plan.risk}
        started = perf_counter()
        if concurrent and len(plan.capabilities) > 1:
            results = list(await asyncio.gather(*(
                asyncio.to_thread(self.mcp.invoke, capability, arguments)
                for capability in plan.capabilities
            )))
            strategy = "concurrent_thread_pool"
        else:
            results = [self.mcp.invoke(capability, arguments) for capability in plan.capabilities]
            strategy = "sequential_policy_execution"
        return {
            "tools": results,
            "execution_strategy": strategy,
            "execution_elapsed_ms": round((perf_counter() - started) * 1000),
        }

    async def specialist_fanout(self, state: SecurityGraphState) -> dict[str, Any]:
        return await self._invoke(state["plan"], state["text"], state["session_id"], concurrent=True)

    async def transaction_prepare(self, state: SecurityGraphState) -> dict[str, Any]:
        result = await self._invoke(state["plan"], state["text"], state["session_id"], concurrent=False)
        return {**result, "approval_required": True, "workflow_stage": "WAITING_APPROVAL"}

    async def direct_response(self, state: SecurityGraphState) -> dict[str, Any]:
        return await self._invoke(state["plan"], state["text"], state["session_id"], concurrent=False)

    async def approval_gate(self, state: SecurityGraphState) -> dict[str, Any]:
        return {"approval_required": True, "workflow_stage": "WAITING_APPROVAL"}

    async def consolidate(self, state: SecurityGraphState) -> dict[str, Any]:
        plan = state["plan"]
        tools = list(state.get("tools") or [])
        logs = [
            f"CognitiveRouter: protocolo={plan.protocol}",
            f"Topologia: {plan.topology}",
            f"Executor: {state.get('execution_strategy', 'unknown')} | duração={state.get('execution_elapsed_ms', 0)}ms",
            f"Risco: {plan.risk} | aprovação obrigatória: {plan.approval_required}",
            f"Especialistas: {', '.join(plan.specialist_agents)}",
            f"Justificativa: {plan.reason}",
        ] + [tool["log"] for tool in tools]
        if plan.approval_required:
            answer = "Plano de resposta preparado. Nenhuma ação disruptiva foi executada; aprovação explícita seria necessária."
            status = "PROPOSED_APPROVAL_REQUIRED"
            stage = "WAITING_APPROVAL"
        elif plan.protocol == "specialist_fanout":
            answer = "Investigação de segurança concluída. As evidências dos especialistas foram consolidadas sem efeitos colaterais."
            status = "SIMULATED_READ_ONLY_COMPLETED"
            stage = "EVIDENCE_CONSOLIDATED"
        else:
            answer = "Resumo de segurança concluído. Nenhuma alteração foi realizada no ambiente."
            status = "SIMULATED_READ_ONLY_COMPLETED"
            stage = "RESPONSE_CONSOLIDATED"
        return {
            "answer": answer,
            "final_status": status,
            "workflow_stage": stage,
            "logs": logs,
            "tools": tools,
        }

    async def run(self, *, text: str, session_id: str) -> SecurityGraphState:
        return await self.graph.ainvoke({"text": text, "session_id": session_id})
