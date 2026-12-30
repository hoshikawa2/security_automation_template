"""Compatibility checks shared by the Cognitive Router templates."""

from __future__ import annotations

from agent_framework.routing.cognitive_router import CognitiveEnterpriseRouter, CognitiveRouter

from app.main import framework_cognitive_router, framework_enterprise_router, security_graph


def test_native_cognitive_composition():
    assert isinstance(framework_cognitive_router, CognitiveRouter)
    assert isinstance(framework_enterprise_router, CognitiveEnterpriseRouter)
    assert framework_enterprise_router.cognitive_router is framework_cognitive_router


def test_native_state_graph_is_compiled():
    assert hasattr(security_graph.graph, "ainvoke")
    assert "CompiledStateGraph" in security_graph.graph.__class__.__name__
    assert security_graph.enterprise_router is framework_enterprise_router


def test_security_graph_uses_framework_channel_gateway():
    assert security_graph.channel_gateway.__class__.__name__ == "ChannelGateway"

