# Agent Template Backend Enterprise

Este folder é uma cópia completa do `agent_template_backend`, sem cortes de
arquitetura. Ele mantém workflow, router, output supervisor, guardrails,
analytics, observer, MCP, memória, checkpoints e configurações.

A composição segue os templates Cognitive do `Tuning-Performance`: o arquivo
`app/framework_runtime.py` usa as factories nativas para montar o runtime; o
`app/main.py` cria `CognitiveRouter` e `CognitiveEnterpriseRouter`; e o
`SecurityAgentGraph` recebe o roteador empresarial antes de compilar o
`FrameworkStateGraph`. Assim, a automação de segurança adiciona o domínio sem
reimplementar o runtime do framework.

Neste pacote, o domínio de referência foi adaptado para automação de
segurança. A entrada canônica é `app/main.py`; `apps/security_agent/app/main.py`
é apenas um ponto de compatibilidade. O grafo nativo está em
`app/workflows/agent_graph.py`, e os workflows declarativos versionados ficam
em `workflows/`.

A diferença é que a lógica de negócio dos agentes de exemplo foi removida da
execução e preservada comentada nos próprios arquivos:

- `app/agents/billing_agent.py`
- `app/agents/product_agent.py`
- `app/agents/orders_agent.py`
- `app/agents/support_agent.py`

## O que o desenvolvedor deve alterar

1. Escolher ou criar um agente em `app/agents/`.
2. Implementar o método `run()`.
3. Ajustar prompts e tools, se necessário.
4. Emitir ICs de negócio relevantes para a jornada.
5. Manter NOC/GRL nos pontos operacionais e de guardrails.

## O que já está integrado

- `AgentObserver`
- `observer.emit_ic()`
- `observer.emit_noc()`
- `observer.emit_grl()`
- `AnalyticsPublisher`
- OCI Streaming
- GCP Pub/Sub
- OutputSupervisor
- GuardrailPipeline com suporte a execução paralela/fail-fast no framework
- MCP Tool Router
- LangGraph
- Memory
- Checkpoint
- Langfuse / OpenTelemetry
- `CognitiveRouter` com `CognitiveCompiler`
- `CognitiveEnterpriseRouter` como extensão explícita do `EnterpriseRouter`
- `FrameworkStateGraph` compilado e workflows declarativos versionados

## Configuração nativa do template

Os contratos não ficam apenas em código. O runtime encontra os catálogos em
`config/agents.yaml`, `config/routing.yaml`, `config/tools.yaml`,
`config/tool_policies.yaml`, `config/mcp_servers.yaml`, `config/identity.yaml`,
`config/guardrails.yaml`, `config/judges.yaml` e `config/prompt_policy.yaml`.
As operações transacionais usam arquivos `*.active.yaml` e `*.v1.yaml` em
`workflows/`, carregados por `FileWorkflowRepository` e validados como
`WorkflowDefinition`.

## Exemplos adicionados

Veja `app/examples/`:

- `ic_examples.py`
- `noc_examples.py`
- `grl_examples.py`
- `mcp_examples.py`
- `observer_examples.py`

## Convenção rápida

- IC = evento de negócio / curadoria / informacional.
- NOC = evento operacional / saúde técnica.
- GRL = evento de guardrail / segurança / validação.
