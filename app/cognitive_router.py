from dataclasses import asdict, dataclass
from typing import Any

@dataclass(frozen=True)
class CognitivePlan:
    protocol: str
    topology: str
    risk: str
    approval_required: bool
    specialist_agents: list[str]
    capabilities: list[str]
    reason: str
    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

class SecurityIntentRouter:
    """Security-domain route policy used as input to the native framework router.

    This class is deliberately not named ``CognitiveRouter``.  The cognitive
    planner is the OCI Agent Framework class in ``framework_integration.py``.
    This small policy only translates security vocabulary into an enterprise
    ``RouteDecision`` context (intent, specialists and MCP capabilities); it
    does not replace the framework router or workflow runtime.
    """
    def plan(self, text: str) -> CognitivePlan:
        normalized = text.lower()
        if any(term in normalized for term in ("resumir", "resumo", "sumarizar")):
            return CognitivePlan("direct_response", "single_security_supervisor", "low", False, ["security_supervisor"], ["summarize_context"], "Solicitação explícita de resumo; não requer fan-out nem alteração de estado.")
        if any(term in normalized for term in ("conter", "isolar", "quarentena")):
            return CognitivePlan("approval_gated_execution", "approval_then_containment", "high", True, ["endpoint_agent", "identity_agent"], ["inspect_endpoint", "prepare_containment"], "Ação potencialmente disruptiva; somente plano e aprovação explícita.")
        if any(term in normalized for term in ("revogar", "desabilitar usuário", "credential")):
            return CognitivePlan("approval_gated_execution", "approval_then_identity_change", "high", True, ["identity_agent", "audit_agent"], ["inspect_identity", "prepare_credential_revocation"], "Alteração de identidade requer aprovação e trilha de auditoria.")
        if any(term in normalized for term in ("ioc", "ip", "domínio", "hash", "indicador")):
            return CognitivePlan("specialist_fanout", "parallel_read_only_enrichment", "medium", False, ["threat_intel_agent", "network_agent", "endpoint_agent"], ["lookup_threat_intel", "check_network_reputation", "check_endpoint_presence"], "IOC pode ser enriquecido em paralelo sem alteração de estado.")
        if any(term in normalized for term in ("alerta", "incidente", "investigar", "suspeito")):
            return CognitivePlan("specialist_fanout", "parallel_read_only_investigation", "medium", False, ["identity_agent", "endpoint_agent", "network_agent"], ["inspect_identity", "inspect_endpoint", "inspect_network"], "Investigação read-only com consolidação posterior.")
        return CognitivePlan("direct_response", "single_security_supervisor", "low", False, ["security_supervisor"], ["summarize_context"], "Solicitação informativa sem ação de segurança identificada.")
