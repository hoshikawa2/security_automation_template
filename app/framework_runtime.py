"""Native OCI Agent Framework runtime assembly for the security template.

This module intentionally follows the initialization contract used by the
``Tuning-Performance/Cognitive_Router`` templates.  Domain code remains in the
security package; framework services are assembled in one place so the
template can be run behind the Agent Gateway without a parallel runtime.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agent_framework.analytics.factory import create_analytics_publisher
from agent_framework.billing.usage_repository import create_usage_repository
from agent_framework.cache.cache import create_cache
from agent_framework.channels.gateway import ChannelGateway
from agent_framework.checkpoints.checkpoint_repository import create_checkpoint_repository
from agent_framework.config.agent_registry import AgentProfileRegistry
from agent_framework.config.settings import settings
from agent_framework.identity import IdentityResolver
from agent_framework.llm.providers import create_llm
from agent_framework.memory.message_history import create_memory
from agent_framework.memory.summary_memory import create_conversation_summary_memory
from agent_framework.mcp.tool_router import create_mcp_tool_router
from agent_framework.observer import configure as configure_global_observer
from agent_framework.observability.telemetry import Telemetry
from agent_framework.repositories.session_repository import create_session_repository
from agent_framework.routing.cognitive_router import CognitiveEnterpriseRouter
from agent_framework.sse.events import SSEHub


@dataclass(slots=True)
class FrameworkRuntime:
    """The same native service bundle assembled by the cognitive templates."""

    settings: object
    telemetry: Telemetry
    llm: object
    memory: object
    summary_memory: object
    sessions: object
    checkpoints: object
    cache: object
    analytics: object
    tool_router: object
    identity_resolver: object
    agent_profiles: AgentProfileRegistry
    sse_hub: SSEHub
    channel_gateway: ChannelGateway


def create_framework_runtime() -> FrameworkRuntime:
    """Create framework services using the canonical template factories."""

    # The reference templates are normally launched from their project root.
    # Resolve paths as well when the module is imported by a gateway, test
    # runner, or IDE whose current directory is elsewhere.
    project_root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "config" / "agents.yaml").exists()
    )
    path_fields = (
        "AGENTS_CONFIG_PATH",
        "ROUTING_CONFIG_PATH",
        "GUARDRAILS_CONFIG_PATH",
        "JUDGES_CONFIG_PATH",
        "MCP_SERVERS_CONFIG_PATH",
        "TOOLS_CONFIG_PATH",
        "TOOL_POLICIES_PATH",
        "MCP_PARAMETER_MAPPING_PATH",
        "IDENTITY_CONFIG_PATH",
        "LLM_PROFILES_PATH",
    )
    for field in path_fields:
        value = getattr(settings, field, None)
        if value and not Path(value).is_absolute():
            setattr(settings, field, str(project_root / value))

    telemetry = Telemetry(settings)
    usage_repository = create_usage_repository(settings)
    llm = create_llm(settings, telemetry=telemetry, usage_repository=usage_repository)
    memory = create_memory(settings)
    summary_memory = create_conversation_summary_memory(
        settings, message_history=memory, llm=llm, telemetry=telemetry
    )
    sessions = create_session_repository(settings)
    checkpoints = create_checkpoint_repository(settings)
    cache = create_cache(settings, telemetry=telemetry)
    analytics = create_analytics_publisher(settings)
    tool_router = create_mcp_tool_router(settings, telemetry=telemetry)
    identity_resolver = IdentityResolver.from_yaml(settings.IDENTITY_CONFIG_PATH)
    agent_profiles = AgentProfileRegistry(settings)
    sse_hub = SSEHub(settings, telemetry=telemetry)
    channel_gateway = ChannelGateway(input_mode=settings.FRAMEWORK_CHANNEL_INPUT_MODE)

    configure_global_observer(
        {
            "enabled": getattr(settings, "ENABLE_ANALYTICS", False),
            "providers": getattr(settings, "ANALYTICS_PROVIDERS", "noop"),
            "topic_path": getattr(settings, "GCP_PUBSUB_TOPIC_PATH", None)
            or getattr(settings, "AGENT_PUBSUB_TOPIC", None),
        }
    )
    return FrameworkRuntime(
        settings=settings,
        telemetry=telemetry,
        llm=llm,
        memory=memory,
        summary_memory=summary_memory,
        sessions=sessions,
        checkpoints=checkpoints,
        cache=cache,
        analytics=analytics,
        tool_router=tool_router,
        identity_resolver=identity_resolver,
        agent_profiles=agent_profiles,
        sse_hub=sse_hub,
        channel_gateway=channel_gateway,
    )


def create_enterprise_router(runtime: FrameworkRuntime, cognitive_router):
    """Build the native enterprise router with cognitive planning opt-in."""

    return CognitiveEnterpriseRouter(
        runtime.settings,
        llm=runtime.llm,
        telemetry=runtime.telemetry,
        cognitive_router=cognitive_router,
    )
