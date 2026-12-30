# Security Automation Agent: from the first test to OCI security automation

## Introduction

Imagine that a company receives an alert: an account logged in at an unusual time, from an unfamiliar network address, and suspicious activity then appeared on a corporate computer. An analyst may ask a short question:

> “Investigate this login and, if it is malicious, contain the endpoint.”

Behind that sentence are several decisions. The team must identify the account, inspect the endpoint, check the network, compare the indicator with threat-intelligence sources, assess the risk, and decide whether containment is allowed. Some of those activities are read-only queries; others may interrupt a person’s work or disable an account.

This is where an agent-based security automation solution can help. It is not merely a chatbot. An agent receives an intent, consults specialized systems, coordinates steps, records what happened, and respects authorization boundaries.

This project is a teaching laboratory for building that type of solution with the OCI Agent Framework. It starts with mock MCP services, so the architecture and workflows can be tested without touching a real environment. The same agent, gateway, and message contract can then be connected to real OCI queries and approved action executors.

The project follows the same runtime composition used by the framework's
`Tuning-Performance/Cognitive_Router` and `Cognitive_Router_Dynamic` templates:
`app/main.py` creates the native framework services, injects a
`CognitiveRouter` into `CognitiveEnterpriseRouter`, and passes that router into
the compiled `FrameworkStateGraph`. Security-specific code is limited to the
intent catalog, specialist registry, MCP adapters, and domain workflows.

> **Important:** this is a reference template, not a production-ready SOC platform. It contains basic routines, contracts, and demonstrative workflows. A production solution still requires IAM, approval, persistence, observability, testing, product-specific endpoint integration, and security review.

![Security automation laboratory](docs/security-lab-test.webp)

## 1. Why this problem appears in enterprises

Security teams often begin with separate tools: an identity console, an endpoint product, a network service, a threat-intelligence tool, and a ticketing system. Each tool solves part of the problem, but the analyst must mentally connect the evidence.

As the organization grows, the number of alerts increases. The same alert may require five queries across different systems. While one analyst investigates, another may start containment without the full context. In a serious incident, minutes matter; in a false positive, a premature action can interrupt legitimate operations.

The challenge is therefore not just “call an API.” It is to organize an operational decision:

1. understand what was requested;
2. identify missing information;
3. query independent sources;
4. consolidate evidence;
5. classify risk;
6. request approval when the action has impact;
7. execute the correct action;
8. verify and record the result.

This sequence is a workflow. The agent may help select the appropriate workflow, but it should not have unlimited authority to invent actions.

## 2. How AI helps in this scenario

Here, artificial intelligence helps interpret a request that is not written as a rigid form. Instead of requiring codes for every operation, the system can understand requests such as:

- “investigate a suspicious login”;
- “enrich this IP and hash”;
- “contain the host after confirming the alert”;
- “summarize the incident for the manager”.

AI can recognize intent, extract parameters, and suggest a sequence of work. The critical design principle is to separate **planning** from **execution**. A model may suggest disabling an account; policy and workflow must decide whether it is allowed, whether approval exists, and which executor can perform it.

In this template, the Cognitive Router converts the message into a bounded plan. The plan contains the protocol, topology, risk, specialists, and capabilities. The agent executes only what is registered in the catalog.

## 3. Essential concepts, explained without assuming prior knowledge

### 3.1 What is an agent?

An agent is a software component that receives a request, keeps some context, decides which capabilities to use, and produces a response. It may use a language model, but it also contains code, rules, tools, and policies.

### 3.2 What is a specialist?

A specialist is an agent or module focused on one responsibility. Examples in this laboratory include `identity_agent`, `endpoint_agent`, `network_agent`, and `threat_intel_agent`. They do not necessarily need to be different models; they are separate roles in the execution plan.

### 3.3 What is MCP?

MCP is used here as the contract between the agent and external tools. A tool receives a name and arguments and returns a result, status, and log. The agent does not need to know every internal detail of the service.

This project has two implementations of the same contract:

- `mcp_mock.py`: simulates responses and accesses no external system;
- `mcp_oci.py`: uses the OCI SDK for real queries and provides guarded mutation operations.

### 3.4 What is a Workflow?

A Workflow is a controlled sequence of stages. It knows its current state, its next step, when to pause, how to resume, and how to finish. A containment workflow can look like this:

```text
inspect endpoint
      ↓
prepare containment
      ↓
wait for approval
      ↓
execute containment
      ↓
verify result
```

### 3.5 What is the Agent Gateway?

The Gateway is the entry point. It receives a message from the frontend, preserves tenant and session information, forwards the request to the agent, and returns the response. In a larger architecture it can also apply authentication, backend selection, rate limiting, and observability.

## 4. Laboratory architecture

The package follows the same layout as the OCI `agent_template_backend`. The
security-specific HTTP process remains under `apps/security_agent`, while the
reusable agent template is organized under `app/` and configured through
`config/` and versioned `workflows/` files:

```text
agent_template_backend/
├── app/
│   ├── main.py / state.py
│   ├── agents/
│   ├── workflows/agent_graph.py
│   ├── workflow_actions/
│   ├── observability/
│   ├── presentation/
│   └── examples/
├── config/
├── workflows/
├── data/agent_framework.db
├── docs/
├── scripts/
├── llm_profiles.yaml
├── Dockerfile
├── requirements.txt
└── README_ENTERPRISE_TEMPLATE.md
```

```text
User
  ↓
Visual frontend :5173
  ↓
Agent Gateway :8010
  ↓
Security Agent :8000
  ├── Cognitive Router
  ├── demonstrative Workflow catalog
  └── MCPService
       ├── MCP mock
       └── OCIRealMCP
```

| Layer | Responsibility | Main file |
|---|---|---|
| Interface | sends scenarios and shows plan, stages, and logs | `frontend/` |
| Gateway | HTTP entry point and forwarding | `apps/agent_gateway/app/main.py` |
| Agent | prepares the request and invokes the compiled graph | `app/main.py` |
| Domain route policy | maps security vocabulary to an enterprise route context | `cognitive_router.py` |
| OCI framework router | plans an allowlisted topology after the domain route | `framework_integration.py` |
| Native graph | declares nodes, branches, consolidation, and approval gate | `app/workflows/agent_graph.py` |
| Workflows | documents expected stages | `workflow_examples.py` |
| MCP service | switches mock/OCI | `mcp_service.py` |
| MCP mock | synthetic responses | `mcp_mock.py` |
| MCP OCI | Identity, Cloud Guard, and guarded operations | `mcp_oci.py` |

### Native framework classes used by the agent

The security agent imports and uses these classes from `agent_framework`:

```python
from agent_framework.channels.gateway import ChannelGateway
from agent_framework.routing.cognitive_router import CognitiveProtocol, CognitiveRouter
from agent_framework.routing.models import RouteDecision
from agent_framework.workflows import END, START, FrameworkStateGraph
from agent_framework.workflows import WorkflowDefinition, WorkflowEdge, WorkflowNode
```

`ChannelGateway.normalize()` is used before the security workflow receives the message. The small `SecurityIntentRouter` only supplies domain facts to a native `RouteDecision`; it is not a second cognitive router. The native `CognitiveRouter.plan()` then enriches that decision with the allowlisted topology. The template builds and validates a native `WorkflowDefinition` contract for the selected security flow. The local MCP adapter supplies domain-specific tools; it does not replace the framework routing or workflow contracts.

The integration is intentionally visible in `app/framework_integration.py`. This is the boundary where project-specific security policy meets the OCI Agent Framework. The domain adapter remains replaceable; the framework classes are not copied or reimplemented in this template.

### The graph declaration

The agent now follows the graph-oriented pattern used by the framework templates. `SecurityAgentGraph` creates a `FrameworkStateGraph(SecurityGraphState)`, registers nodes, declares conditional branches, and compiles the graph:

```python
builder = FrameworkStateGraph(SecurityGraphState)
builder.add_node("route_decision", self.route_decision)
builder.add_node("specialist_fanout", self.specialist_fanout)
builder.add_node("transaction_prepare", self.transaction_prepare)
builder.add_node("approval_gate", self.approval_gate)
builder.add_node("consolidate", self.consolidate)
builder.add_conditional_edges("route_decision", route_selector, {...})
builder.add_edge("consolidate", END)
graph = builder.compile()
```

The request endpoint calls `await security_graph.run(...)`; it no longer executes the MCP capabilities directly from the HTTP handler. The graph owns the branch: read-only investigations use `specialist_fanout`, high-risk requests use `transaction_prepare → approval_gate`, and informational requests use `direct_response`. This separation makes the topology visible, testable, and replaceable with a larger production graph.

### Declarative workflows

The graph decides the branch, while the framework workflow repository stores the
versioned operational contract. For example, `workflows/security_containment.active.yaml`
selects `security_containment.v1.yaml`. `FileWorkflowRepository` loads that
definition and `WorkflowDefinition` validates node IDs, edges, pause input,
side effects, and compensation. This is the native place to add a new version;
the HTTP endpoint should not encode the workflow steps in a dictionary.

## 5. What the OCI Agent Framework provides

The framework is a foundation that lets the developer focus on domain logic instead of recreating transport, sessions, routing, and observability for every project.

It fits this use case because it can combine:

- gateways and input channels;
- domain agents;
- workflows with state and approvals;
- supervisors and routing;
- MCP tools;
- concurrent execution of independent queries;
- security policies and circuit breakers;
- persistence and observability as the project evolves.

The main benefit is that the security use case can start small and grow without changing the agent contract. The mock supports development; the OCI adapter can be enabled later; a product-specific endpoint executor can be connected when the target product is known.

## 6. Technologies used

- Python 3.11+
- FastAPI and Uvicorn
- Pydantic for HTTP contracts
- HTTPX for Gateway communication
- OCI Python SDK for OCI calls
- HTML, CSS, and JavaScript for the interface
- MCP as the tool contract
- `asyncio.gather` and I/O threads for concurrent fan-out

## 7. Install the OCI Agent Framework and prepare the environment

This template uses the [OCI Agent Framework](https://github.com/hoshikawa2/agent_platform_oci) directly. The security domain code is local to this project, but channel normalization, enterprise routing, Cognitive Router planning, route contracts, state graph compilation, and Workflow contracts are imported from the installed framework. Install the framework in the same Python environment before starting the agent.

### Native framework installation

From the repository root, install the framework in editable mode and then the
template dependencies:

```bash
cd libs/agent_framework
python -m pip install -e .
cd ../../Tuning-Performance/Cognitive_Router/agent_template_backend
python -m pip install -r requirements.txt
```

If this project was copied outside the repository, replace the first `cd`
with the absolute path to `libs/agent_framework`; a relative path such as
`../../libs/agent_framework` only works when the template is located at the
same depth as the official examples.

The security template now uses the following native assembly:

```python
runtime = create_framework_runtime()
cognitive = CognitiveRouter(..., execution_mode="bounded")
enterprise = CognitiveEnterpriseRouter(
    runtime.settings,
    llm=runtime.llm,
    telemetry=runtime.telemetry,
    cognitive_router=cognitive,
)
graph = SecurityAgentGraph(
    mcp=mcp,
    enterprise_router=enterprise,
    channel_gateway=runtime.channel_gateway,
)
```

Use `execution_mode="dynamic"` only in the dynamic example and only with
registered compiler builders. The default remains bounded for predictable
enterprise execution.

Clone the framework repository if it is not already available:

```bash
git clone https://github.com/hoshikawa2/agent_platform_oci.git
```

Create or activate the Python environment used by the template, then install the framework in editable mode:

```bash
python -m venv .venv
source .venv/bin/activate          # Linux/macOS
# .venv\\Scripts\\activate         # Windows PowerShell
python -m pip install --upgrade pip
python -m pip install -e ./agent_platform_oci/libs/agent_framework
```

If the framework repository is stored elsewhere, use its absolute path:

```bash
python -m pip install -e /path/to/agent_platform_oci/libs/agent_framework
```

The `-e` option installs the framework as an editable package, so changes made in the framework source are immediately available to this project. Verify the installation with:

```bash
python -c "import agent_framework; print(agent_framework.__file__)"
```

The framework source repository is available at [github.com/hoshikawa2/agent_platform_oci](https://github.com/hoshikawa2/agent_platform_oci).

If the framework is not installed, the security agent must not be considered runnable: `app/framework_integration.py` intentionally imports the native framework classes instead of providing a local imitation.

After installing the framework, install this template's local dependencies:

From this directory root:

```bash
pip install -r requirements.txt
```

The OCI SDK is loaded only when `MCP_MODE=oci`. The mock mode can therefore be used to learn the flow without OCI credentials.

### Terminal 1 — Security Agent

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Terminal 2 — Agent Gateway

```bash
python -m uvicorn apps.agent_gateway.app.main:app --host 0.0.0.0 --port 8010 --reload
```

### Terminal 3 — Frontend

```bash
python -m http.server 5173 --directory frontend
```

Open [http://localhost:5173](http://localhost:5173) and make sure the **Agent Gateway URL** field points to `http://localhost:8010`.

## 8. First path: test the mock

The mock is a controlled simulation. It does not query OCI, change endpoints, or modify users. Its purpose is to verify that intent classification, topology selection, workflow stages, and observability behave as expected.

```bash
cp .env.mock.example .env
set -a; source .env; set +a
```

Use the buttons in the interface:

| Scenario | Demonstrative workflow | Expected result |
|---|---|---|
| Investigate alert | `security_investigation` | concurrent collection and consolidation |
| Enrich IOC | `ioc_enrichment` | threat intelligence, network, and endpoint checks |
| Summarize incident | `incident_summary` | consolidated direct response |
| Contain endpoint | `endpoint_containment` | preparation, approval, and simulated containment |
| Revoke credential | `credential_revocation` | preparation, approval, and simulated revocation |

For the last two scenarios, **Approve simulated stage** calls `POST /gateway/approve`. The mock then returns a simulated mutation result. This demonstrates where Workflow approval belongs; it is not authorization for a real operation.

## 9. Reading the test screen

The cognitive plan shows the fields that explain the decision. For example:

```json
{
  "protocol": "specialist_fanout",
  "topology": "parallel_read_only_investigation",
  "risk": "medium",
  "approval_required": false,
  "specialist_agents": ["identity_agent", "endpoint_agent", "network_agent"],
  "capabilities": ["inspect_identity", "inspect_endpoint", "inspect_network"]
}
```

`specialist_fanout` means the request was split among specialists. `parallel_read_only_investigation` describes independent, non-mutating investigation. `approval_required=false` means that no destructive action is planned.

In the logs, `Executor: concurrent_thread_pool` confirms that queries were dispatched concurrently. `sequential_policy_execution` appears in approval flows, where ordering is important.

The interface also includes optional **Endpoint ID (OCI)** and **Identity User ID (OCI)** fields. For a real operation, provide the exact resource identifier; do not rely only on the name typed in the sentence.

## 10. Second path: connect real OCI queries

After validating the mock, copy the OCI example:

```bash
cp .env.oci.example .env
```

Configure:

```env
MCP_MODE=oci
OCI_CONFIG_FILE=~/.oci/config
OCI_PROFILE=DEFAULT
OCI_REGION=us-chicago-1
OCI_COMPARTMENT_ID=<compartment-ocid>
```

Load the environment before starting the agent:

```bash
set -a
source .env
set +a
```

Confirm the selected mode:

```bash
curl http://localhost:8000/health
```

The response should contain:

```json
{"mcp_mode":"oci"}
```

Real queries require a valid OCI configuration file, profile, region, and IAM read permissions. Start with a laboratory compartment and the smallest read policy that supports the test.

### OCI queries already prepared

The adapter performs real read queries for:

- OCI Identity users;
- OCI Cloud Guard problems.

The template uses Cloud Guard as an evidence source for network, endpoint, and threat-intelligence capabilities. In a real project, those capabilities should be connected to the specific sources adopted by the organization.

## 11. Guarded real operations in the OCI MCP

The project now contains contracts for real mutations, but they are disabled by default:

```env
OCI_MUTATIONS_ENABLED=false
```

Before enabling a real operation, review IAM, approval, operator identity, audit, rollback, and testing. Only then should the setting be changed:

```env
OCI_MUTATIONS_ENABLED=true
```

### Credential revocation

The example implements disabling an IAM user by setting `lifecycle_state=INACTIVE`. This does not mean deleting every key or invalidating every existing token. It is an identity-administration operation and requires an explicit user OCID:

```json
{
  "identity_user_id": "ocid1.user.oc1..example"
}
```

The text name “cristiano” is not sufficient for a safe mutation. If the identifier is absent, the operation is rejected.

### Endpoint containment

OCI does not provide one universal API that isolates endpoints from every possible endpoint product. Therefore, the template uses a configurable product-specific executor:

```env
OCI_CONTAINMENT_EXECUTOR_URL=https://internal-executor/security/isolate
OCI_EXECUTOR_TOKEN=<token-kept-out-of-the-repository>
```

That executor can be implemented for the organization’s EDR, an OCI Function, or an internal service. The MCP sends `endpoint_id`, action `isolate`, and reason. The executor must apply authentication, authorization, idempotency, audit, and verifiable response handling.

### Safety rules in the implementation

- mutations are disabled by default;
- approval happens before the executor call;
- the resource identifier must be explicit;
- tokens stay outside the source repository;
- timeouts and errors are handled;
- the result is recorded in the audit trail;
- the endpoint executor is separate from the agent;
- there is no automatic fallback to a dangerous action.

The template is prepared for real operations, but the implementer remains responsible for configuring and validating the target action.

## 12. Special chapter: the Cognitive Router

### What it is

The Cognitive Router is an optional planning component that helps decide **how** a request should be executed when its topology is not known in advance. It is not the component that contains an endpoint or grants permission. It produces a bounded plan.

In code, the native component is created explicitly:

```python
from agent_framework.routing.cognitive_router import CognitiveCompiler, CognitiveRouter

router = CognitiveRouter(
    protocols=registered_protocols,
    execution_mode="bounded",  # use "dynamic" only by deliberate choice
    compiler=CognitiveCompiler(builders=registered_builders),
)
```

`bounded` is the default for this template. `dynamic` only compiles a plan to
builders registered by the application; it does not create arbitrary agents,
tools, permissions, or Python code. Set `COGNITIVE_EXECUTION_MODE=dynamic` to
test that opt-in mode. The security domain policy remains separate in
`SecurityIntentRouter`; the native framework router owns the cognitive plan.

### `direct_response` topology

Used for questions, guidance, and summaries. It normally calls a supervisor or one capability and does not require fan-out.

Example:

```text
Summarize the current incident
```

### `specialist_fanout` topology

Used when independent queries can contribute to the same analysis. The template executes capabilities using `asyncio.gather` and I/O threads.

Example:

```text
Investigate a suspicious login
```

The specialist results are consolidated afterward. Fan-out should not be used when one stage depends on another or when a tool changes state.

### `approval_gated_execution` topology

Used when there is a high-risk action. The router plans inspection and preparation, the Workflow pauses, the operator approves, and only then does the executor attempt the operation.

Example:

```text
Contain endpoint host-042 because of malicious behavior
```

### How to decide whether to use the Cognitive Router

Use it when:

- the user’s message may represent different intents;
- the request may need different specialists;
- read-only fan-out improves response time;
- there is a controlled topology catalog;
- the decision must be explained and audited.

Prefer an explicit workflow when:

- the operation is known and critical;
- the stage order is fixed;
- there are strong dependencies between stages;
- compensation and rollback are essential;
- the cost of a wrong decision is high.

### Proper separation of responsibilities

```text
Cognitive Router → chooses the allowed plan
Workflow         → controls state and transitions
Supervisor       → coordinates agents and consolidates results
MCP              → calls services and tools
Policy/IAM       → authorizes or denies the operation
Executor         → performs the approved mutation
```

This separation prevents the language model from becoming, by itself, the authority to perform a security action.

## 13. How to turn this template into a real project

1. Define the domain and resources that may be queried.
2. Specify investigation, approval, and remediation workflows.
3. Keep the mock as a regression-test suite.
4. Implement real MCP adapters for each service.
5. Configure least-privilege IAM and workload identities.
6. Add persistence for sessions and workflow state.
7. Integrate the selected endpoint executor.
8. Implement human approval with verifiable identity.
9. Add timeout, retry, circuit breaker, and idempotency.
10. Test positive, negative, repeated, and interrupted scenarios.
11. Deploy gradually in a laboratory compartment.
12. Enable mutations only after security review and homologation.

## 14. Limitations and next implementation points

This project is not a complete SOC platform. A production implementation should add Gateway authentication, tenant isolation, persistence, distributed observability, IAM policies, secret management, audit storage, metrics, load testing, and integration with the selected security products.

The value of this template is that it provides a coherent starting point: you can test the reasoning with the mock, understand the plan, visualize the workflow, switch to OCI read queries, and later connect real executors without changing the agent’s main structure.

## Purpose

Reference project for learning, prototyping, and evolving agent-based security automation on OCI.
