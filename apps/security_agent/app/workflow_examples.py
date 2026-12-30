"""Small workflow catalog used by the template.

In a production deployment these definitions should be represented by the
framework's Workflow feature/runtime. They are kept explicit here so every
button in the demo has visible stages and a predictable expected outcome.
"""

WORKFLOW_EXAMPLES = {
    "parallel_read_only_investigation": {
        "workflow_id": "security_investigation",
        "stages": ["PLAN_CREATED", "COLLECT_IDENTITY_ENDPOINT_NETWORK", "EVIDENCE_CONSOLIDATED", "COMPLETED"],
        "expected_outcome": "Investigação read-only consolidada.",
    },
    "parallel_read_only_enrichment": {
        "workflow_id": "ioc_enrichment",
        "stages": ["PLAN_CREATED", "COLLECT_THREAT_NETWORK_ENDPOINT", "IOC_ENRICHED", "COMPLETED"],
        "expected_outcome": "IOC enriquecido sem alteração de estado.",
    },
    "approval_then_containment": {
        "workflow_id": "endpoint_containment",
        "stages": ["PLAN_CREATED", "INSPECT_ENDPOINT", "PREPARE_CONTAINMENT", "WAITING_APPROVAL", "EXECUTE_CONTAINMENT", "VERIFY_RESULT", "COMPLETED"],
        "expected_outcome": "Contenção simulada após aprovação; executor OCI permanece bloqueado.",
    },
    "approval_then_identity_change": {
        "workflow_id": "credential_revocation",
        "stages": ["PLAN_CREATED", "INSPECT_IDENTITY", "PREPARE_CREDENTIAL_REVOCATION", "WAITING_APPROVAL", "EXECUTE_CREDENTIAL_REVOCATION", "VERIFY_RESULT", "COMPLETED"],
        "expected_outcome": "Revogação simulada após aprovação; executor OCI permanece bloqueado.",
    },
    "single_security_supervisor": {
        "workflow_id": "incident_summary",
        "stages": ["PLAN_CREATED", "COLLECT_CONTEXT", "COMPOSE_SUMMARY", "COMPLETED"],
        "expected_outcome": "Resumo contextual consolidado.",
    },
}


def definition_for(topology: str) -> dict:
    return WORKFLOW_EXAMPLES.get(topology, WORKFLOW_EXAMPLES["single_security_supervisor"])
