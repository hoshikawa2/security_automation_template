"""Security-domain specialist registry used by the template graph.

The framework graph remains responsible for topology and state transitions;
these roles describe the domain capabilities that can be delegated to MCP.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class SecuritySpecialist:
    agent_id: str
    capabilities: tuple[str, ...]


SECURITY_SPECIALISTS = (
    SecuritySpecialist("identity_agent", ("inspect_identity",)),
    SecuritySpecialist("endpoint_agent", ("inspect_endpoint", "prepare_containment")),
    SecuritySpecialist("network_agent", ("inspect_network", "check_network_reputation")),
    SecuritySpecialist("threat_intel_agent", ("lookup_threat_intel",)),
    SecuritySpecialist("security_supervisor", ("summarize_context",)),
)


def specialist_catalog() -> dict[str, SecuritySpecialist]:
    return {item.agent_id: item for item in SECURITY_SPECIALISTS}
