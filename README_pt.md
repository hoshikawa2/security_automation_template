# Security Automation Agent: do primeiro teste à automação de segurança na OCI

## Introdução

Imagine que uma empresa receba o seguinte alerta: uma conta fez login em um horário incomum, a partir de um endereço de rede desconhecido, e logo depois apareceu uma atividade suspeita em um computador corporativo. A pergunta de um analista pode ser curta:

> “Investigue esse login e, se for malicioso, contenha o endpoint.”

Por trás dessa frase existem várias decisões. É preciso descobrir qual identidade estava envolvida, consultar o endpoint, verificar a rede, comparar o indicador com fontes de inteligência, avaliar o risco e decidir se a contenção pode ou não ser realizada. Algumas dessas atividades são consultas de leitura; outras podem interromper o trabalho de uma pessoa ou desabilitar uma conta.

É nesse tipo de situação que uma automação de segurança baseada em agentes pode ajudar. Ela não é simplesmente um chatbot. Um agente recebe uma intenção, consulta sistemas especializados, coordena etapas, registra o que fez e respeita limites de autorização.

Este projeto é um laboratório didático para construir essa solução usando o Agent Framework OCI. Ele começa com serviços MCP simulados, para que seja possível aprender e testar sem tocar em nenhum ambiente real. Depois, o mesmo contrato pode ser ligado a consultas reais da OCI e a executores de ações aprovadas.

A composição do runtime segue os templates oficiais de Cognitive Router em
`Tuning-Performance`: `app/main.py` cria os serviços nativos, injeta um
`CognitiveRouter` no `CognitiveEnterpriseRouter` e passa o roteador para o
`FrameworkStateGraph`. O código de segurança permanece separado nos
adaptadores MCP, especialistas e workflows do domínio.

> **Nota importante:** o projeto é um template de referência. Ele contém rotinas básicas, contratos e workflows demonstrativos. Uma solução produtiva ainda exige IAM, aprovação, persistência, observabilidade, testes, integração com o produto de endpoint e revisão de segurança.

![Tela do laboratório de automação de segurança](docs/security-lab-test.webp)

## 1. Por que este problema aparece nas empresas

No início, uma equipe de segurança costuma trabalhar com ferramentas separadas: um console de identidade, um produto de endpoint, um serviço de rede, uma ferramenta de threat intelligence e um sistema de tickets. Cada ferramenta resolve uma parte do problema, mas o analista precisa fazer a conexão mental entre elas.

Com o crescimento da empresa, a quantidade de alertas aumenta. O mesmo alerta pode exigir cinco consultas em sistemas diferentes. Enquanto um analista investiga, outro pode iniciar uma contenção sem conhecer todo o contexto. Em incidentes graves, minutos fazem diferença; em incidentes falsos, uma ação precipitada pode interromper operações legítimas.

O desafio, portanto, não é apenas “chamar uma API”. É organizar uma decisão operacional:

1. entender o que foi solicitado;
2. identificar quais informações faltam;
3. consultar fontes independentes;
4. consolidar evidências;
5. classificar o risco;
6. pedir aprovação quando a ação tiver impacto;
7. executar a ação correta;
8. verificar o resultado e registrar a trilha.

Esse conjunto de etapas é um workflow. O agente pode ajudar a escolher o workflow adequado, mas não deve ter autorização ilimitada para inventar ações.

## 2. O que significa usar AI neste cenário

Inteligência artificial, neste contexto, é a capacidade de interpretar uma solicitação que não está escrita em um formato rígido. Em vez de exigir que o usuário preencha uma tela com códigos, o sistema consegue entender frases como:

- “investigue um login suspeito”;
- “enriqueça este IP e este hash”;
- “contenha o host depois de confirmar o alerta”;
- “resuma o incidente para o gestor”.

A AI pode ajudar a reconhecer a intenção, extrair parâmetros e sugerir uma sequência de trabalho. Mas a parte crítica é separar **planejamento** de **execução**. O modelo pode sugerir que uma conta seja desabilitada; a política e o workflow precisam decidir se isso é permitido, se há aprovação e qual executor pode realizar a operação.

Neste template, o Cognitive Router transforma a mensagem em um plano limitado. O plano informa protocolo, topologia, risco, especialistas e capacidades. O agente executa apenas o que está registrado no catálogo.

## 3. Conceitos essenciais, explicados sem pressupor conhecimento prévio

### 3.1 O que é um agente

Um agente é um componente de software que recebe uma solicitação, mantém algum contexto, decide quais capacidades usar e produz uma resposta. Ele pode utilizar um modelo de linguagem, mas também possui código, regras, ferramentas e políticas.

### 3.2 O que é um especialista

Um especialista é um agente ou módulo concentrado em uma responsabilidade. Neste laboratório existem exemplos como `identity_agent`, `endpoint_agent`, `network_agent` e `threat_intel_agent`. Eles não precisam ser modelos diferentes; são papéis separados no plano de execução.

### 3.3 O que é MCP

MCP é usado aqui como o contrato entre o agente e as ferramentas externas. Uma ferramenta recebe um nome e argumentos e devolve resultado, status e log. O agente não precisa conhecer todos os detalhes internos do serviço.

O projeto possui duas implementações do mesmo contrato:

- `mcp_mock.py`: simula respostas e não acessa sistemas externos;
- `mcp_oci.py`: usa o OCI SDK para consultas reais e possui operações de mutação protegidas.

### 3.4 O que é um Workflow

Workflow é uma sequência controlada de etapas. Ele sabe em que estado está, qual é o próximo passo, quando precisa pausar, como retomar e como encerrar. Um workflow de contenção pode ser:

```text
investigar endpoint
        ↓
preparar contenção
        ↓
aguardar aprovação
        ↓
executar contenção
        ↓
verificar resultado
```

### 3.5 O que é o Agent Gateway

O Gateway é a porta de entrada. Ele recebe a mensagem do frontend, preserva tenant e sessão, encaminha para o agente e devolve a resposta. Em uma arquitetura maior, ele também pode aplicar autenticação, seleção de backend, rate limit e observabilidade.

## 4. A arquitetura do laboratório

O pacote segue a mesma organização do `agent_template_backend` da OCI. O
processo HTTP específico de segurança permanece em `apps/security_agent`,
enquanto o template reutilizável fica organizado em `app/`, configurado por
`config/` e complementado por workflows versionados em `workflows/`:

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
Usuário
  ↓
Frontend visual :5173
  ↓
Agent Gateway :8010
  ↓
Security Agent :8000
  ├── Cognitive Router
  ├── catálogo de Workflows demonstrativos
  └── MCPService
       ├── MCP mock
       └── OCIRealMCP
```

| Camada | Responsabilidade | Arquivo principal |
|---|---|---|
| Interface | envia cenários e mostra plano, etapas e logs | `frontend/` |
| Gateway | entrada HTTP e encaminhamento | `apps/agent_gateway/app/main.py` |
| Agente | prepara a solicitação e invoca o grafo compilado | `app/main.py` |
| Política de rota do domínio | traduz vocabulário de segurança para o contexto de rota | `cognitive_router.py` |
| Roteador do framework OCI | planeja uma topologia allowlisted depois da rota do domínio | `framework_integration.py` |
| Grafo nativo | declara nós, ramificações, consolidação e aprovação | `app/workflows/agent_graph.py` |
| Workflows | documenta etapas esperadas | `workflow_examples.py` |
| Serviço MCP | alterna mock/OCI | `mcp_service.py` |
| MCP mock | respostas sintéticas | `mcp_mock.py` |
| MCP OCI | Identity, Cloud Guard e operações guardadas | `mcp_oci.py` |

### Classes nativas do framework usadas pelo agente

O agente de segurança importa e usa estas classes de `agent_framework`:

```python
from agent_framework.channels.gateway import ChannelGateway
from agent_framework.routing.cognitive_router import CognitiveProtocol, CognitiveRouter
from agent_framework.routing.models import RouteDecision
from agent_framework.workflows import END, START, FrameworkStateGraph
from agent_framework.workflows import WorkflowDefinition, WorkflowEdge, WorkflowNode
```

`ChannelGateway.normalize()` é chamado antes de o workflow de segurança receber a mensagem. A pequena `SecurityIntentRouter` apenas fornece fatos do domínio para um `RouteDecision` nativo; ela não é um segundo cognitive router. Em seguida, o `CognitiveRouter.plan()` nativo enriquece essa decisão com a topologia allowlisted. O template constrói e valida um contrato nativo de `WorkflowDefinition` para o fluxo selecionado. O adaptador MCP local fornece as ferramentas do domínio; ele não substitui o roteamento nem os contratos de Workflow do framework.

A integração fica intencionalmente visível em `app/framework_integration.py`. Esse é o limite entre a política específica de segurança e o Agent Framework OCI. O adaptador de domínio pode ser substituído; as classes do framework não são copiadas nem reimplementadas neste template.

### A declaração do grafo

O agente segue agora o padrão orientado a grafos usado pelos templates do framework. `SecurityAgentGraph` cria um `FrameworkStateGraph(SecurityGraphState)`, registra nós, declara ramificações condicionais e compila o grafo:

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

O endpoint agora chama `await security_graph.run(...)`; ele não executa mais as capacidades MCP diretamente no handler HTTP. O grafo controla a ramificação: investigações read-only usam `specialist_fanout`, solicitações de alto risco usam `transaction_prepare → approval_gate`, e solicitações informativas usam `direct_response`. Essa separação deixa a topologia visível, testável e substituível por um grafo produtivo maior.

### Workflows declarativos

O grafo decide a ramificação, enquanto o repositório de workflows do framework
mantém o contrato operacional versionado. Por exemplo,
`workflows/security_containment.active.yaml` seleciona
`security_containment.v1.yaml`. O `FileWorkflowRepository` carrega a definição
e `WorkflowDefinition` valida IDs de nós, arestas, entrada de pausa, efeitos
colaterais e compensação. Esse é o local nativo para criar uma nova versão; o
endpoint HTTP não deve codificar as etapas do workflow em um dicionário.

## 5. O que o Agent Framework OCI oferece

O framework funciona como uma base para que o desenvolvedor concentre esforço na lógica do domínio, sem recriar a cada projeto o transporte, a sessão, o roteamento e a observabilidade.

Neste exemplo, ele é adequado porque permite combinar:

- gateways e canais de entrada;
- agentes de domínio;
- workflows com estados e aprovações;
- supervisores e roteamento;
- ferramentas MCP;
- execução concorrente de consultas independentes;
- políticas de segurança e circuit breakers;
- persistência e observabilidade em uma evolução produtiva.

A principal vantagem é que o caso de segurança pode começar pequeno e crescer sem trocar o contrato do agente. O mock ajuda no desenvolvimento; o adaptador OCI entra depois; um executor de endpoint pode ser adicionado quando o produto específico estiver definido.

## 6. Tecnologias utilizadas

- Python 3.11+
- FastAPI e Uvicorn
- Pydantic para contratos HTTP
- HTTPX para comunicação do Gateway
- OCI Python SDK para chamadas OCI
- Requests para delegação a um executor de endpoint
- HTML, CSS e JavaScript para a interface
- MCP como contrato de ferramentas
- `asyncio.gather` e threads de I/O para fan-out concorrente

## 7. Instalar o Agent Framework OCI e preparar o ambiente

Este template usa diretamente o [Agent Framework OCI](https://github.com/hoshikawa2/agent_platform_oci). O código do domínio de segurança é local a este projeto, mas a normalização de canais, o planejamento do Cognitive Router, os contratos de rota e os contratos de Workflow são importados do framework instalado. Instale o framework no mesmo ambiente Python antes de iniciar o agente.

Clone o repositório do framework caso ele ainda não esteja disponível:

```bash
git clone https://github.com/hoshikawa2/agent_platform_oci.git
```

Crie ou ative o ambiente Python usado pelo template e instale o framework em modo editável:

```bash
python -m venv .venv
source .venv/bin/activate          # Linux/macOS
# .venv\\Scripts\\activate         # Windows PowerShell
python -m pip install --upgrade pip
python -m pip install -e ./agent_platform_oci/libs/agent_framework
```

Se o repositório do framework estiver em outro local, use o caminho absoluto:

```bash
python -m pip install -e /caminho/para/agent_platform_oci/libs/agent_framework
```

A opção `-e` instala o framework como pacote editável, permitindo que alterações no código-fonte sejam refletidas imediatamente neste projeto. Valide a instalação:

```bash
python -c "import agent_framework; print(agent_framework.__file__)"
```

O código-fonte do framework está disponível em [github.com/hoshikawa2/agent_platform_oci](https://github.com/hoshikawa2/agent_platform_oci).

Se o framework não estiver instalado, o agente de segurança não deve ser considerado executável: `app/framework_integration.py` importa intencionalmente as classes nativas do framework, em vez de fornecer uma imitação local.

A inicialização também pode ser lida isoladamente em
`app/framework_runtime.py`. Ela usa as mesmas factories dos templates
Cognitive para LLM, telemetria, memória, sessões, checkpoints, cache, MCP
router, identidade, perfis de agentes, SSE e `ChannelGateway`. O modo seguro é
`execution_mode="bounded"`; o modo `dynamic` deve ser reservado ao template
dinâmico e a builders registrados no `CognitiveCompiler`.

Depois de instalar o framework, instale as dependências locais deste template:

A partir da raiz deste diretório:

```bash
pip install -r requirements.txt
```

O SDK OCI só é carregado quando `MCP_MODE=oci`. Assim, o modo mock pode ser usado para aprender o fluxo sem credenciais OCI.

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

Abra [http://localhost:5173](http://localhost:5173) e confirme que o campo **Agent Gateway URL** aponta para `http://localhost:8010`.

Para os cenários de alto risco, a interface também possui campos opcionais para `Endpoint ID (OCI)` e `Identity User ID (OCI)`. Em uma operação real, preencha o identificador exato do recurso; não dependa apenas do nome digitado na frase.

## 8. Primeiro caminho: testar o mock

O mock é uma simulação controlada. Ele não consulta a OCI, não altera endpoints e não muda usuários. Seu objetivo é verificar se a intenção foi classificada, se a topologia está correta e se o workflow chega ao estágio esperado.

```bash
cp .env.mock.example .env
set -a; source .env; set +a
```

Use os botões da interface:

| Cenário | Workflow demonstrativo | Resultado esperado |
|---|---|---|
| Investigar alerta | `security_investigation` | coleta concorrente e consolidação |
| Enriquecer IOC | `ioc_enrichment` | threat intelligence, rede e endpoint |
| Resumir incidente | `incident_summary` | resposta direta consolidada |
| Conter endpoint | `endpoint_containment` | preparação, aprovação e contenção simulada |
| Revogar credencial | `credential_revocation` | preparação, aprovação e revogação simulada |

Nos dois últimos casos, o botão **Aprovar etapa simulada** chama `POST /gateway/approve`. O mock então retorna um resultado de mutação simulada. Isso demonstra o lugar em que a aprovação do Workflow deve acontecer; não é autorização para uma operação real.

## 9. Lendo a tela de teste

O plano cognitivo mostra os campos que explicam a decisão. Por exemplo:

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

`specialist_fanout` significa que a solicitação foi dividida entre especialistas. `parallel_read_only_investigation` descreve uma investigação independente e sem mutação. `approval_required=false` indica que não há uma ação destrutiva planejada.

Nos logs, `Executor: concurrent_thread_pool` confirma que as consultas foram disparadas concorrentemente. Já `sequential_policy_execution` aparece em fluxos de aprovação, nos quais a ordem é importante.

## 10. Segundo caminho: conectar consultas reais da OCI

Depois de validar o mock, copie o exemplo OCI:

```bash
cp .env.oci.example .env
```

Configure:

```env
MCP_MODE=oci
OCI_CONFIG_FILE=~/.oci/config
OCI_PROFILE=DEFAULT
OCI_REGION=us-chicago-1
OCI_COMPARTMENT_ID=<ocid-do-compartment>
```

Carregue o ambiente:

```bash
set -a
source .env
set +a
```

Confirme:

```bash
curl http://localhost:8000/health
```

O retorno deve mostrar:

```json
{"mcp_mode":"oci"}
```

### Consultas OCI já preparadas

O adaptador realiza consultas reais de leitura para:

- usuários do OCI Identity;
- problemas do OCI Cloud Guard.

O template usa Cloud Guard como fonte de evidências para as capacidades de rede, endpoint e threat intelligence. Em um projeto real, essas capacidades devem ser conectadas às fontes específicas disponíveis na organização.

## 11. Operações reais protegidas no MCP OCI

O projeto agora contém contratos para operações de mutação, mas elas são protegidas e não ficam habilitadas por padrão.

```env
OCI_MUTATIONS_ENABLED=false
```

Para habilitar uma operação real, o implementador precisa revisar IAM, aprovação, identidade do operador, logs e rollback. Só então deve alterar para:

```env
OCI_MUTATIONS_ENABLED=true
```

### Revogação de credencial

O exemplo implementa a desativação de um usuário IAM, usando `lifecycle_state=INACTIVE`. Isso não significa apagar todas as chaves ou eliminar todos os tokens existentes. É uma operação de administração de identidade e deve receber o OCID explícito:

```json
{
  "identity_user_id": "ocid1.user.oc1..example"
}
```

O nome textual “cristiano” não é suficiente para uma mutação segura. Se o identificador não for informado, a operação é recusada.

### Contenção de endpoint

Não existe uma API universal da OCI que isole qualquer endpoint de qualquer produto de segurança. Por isso, o template usa um executor específico configurável:

```env
OCI_CONTAINMENT_EXECUTOR_URL=https://executor-interno/security/isolate
OCI_EXECUTOR_TOKEN=<token-fora-do-repositorio>
```

Esse executor pode ser implementado para o produto adotado pela empresa, como uma solução EDR, uma função OCI ou um serviço interno. O MCP envia `endpoint_id`, ação `isolate` e motivo. O endpoint deve aplicar autenticação, autorização, idempotência, auditoria e retorno verificável.

### Regras de segurança da implementação

- mutações desligadas por padrão;
- aprovação anterior à chamada do executor;
- identificador explícito do recurso;
- token fora do código e do repositório;
- timeout e tratamento de erro;
- resultado registrado na trilha;
- executor de endpoint separado do agente;
- ausência de “fallback” automático para uma ação perigosa.

O template fica preparado para a operação, mas a responsabilidade de configurar e homologar a ação real permanece com o implementador.

## 12. Capítulo especial: Cognitive Router

### O que é

O Cognitive Router é um componente opcional que ajuda a decidir **como** uma solicitação será executada quando sua forma não é conhecida antecipadamente. Ele não é o sistema que contém o endpoint, nem o mecanismo que concede permissão. Ele produz um plano limitado.

No código, o componente nativo é criado explicitamente:

```python
from agent_framework.routing.cognitive_router import CognitiveCompiler, CognitiveRouter

router = CognitiveRouter(
    protocols=registered_protocols,
    execution_mode="bounded",  # use "dynamic" somente por decisão explícita
    compiler=CognitiveCompiler(builders=registered_builders),
)
```

`bounded` é o padrão deste template. `dynamic` somente compila o plano para
builders registrados pela aplicação; não cria agentes, ferramentas,
permissões ou código Python arbitrários. Defina
`COGNITIVE_EXECUTION_MODE=dynamic` para testar esse modo opt-in. A política de
domínio permanece separada em `SecurityIntentRouter`; o roteador nativo do
framework é quem produz o plano cognitivo.

### Topologia `direct_response`

Usada para perguntas, orientações e resumos. Normalmente chama um supervisor ou uma única capacidade. Não precisa de fan-out.

Exemplo:

```text
Resumir o incidente atual
```

### Topologia `specialist_fanout`

Usada quando várias consultas independentes podem contribuir para a mesma análise. O template executa as capacidades com `asyncio.gather` em threads de I/O.

Exemplo:

```text
Investigar alerta de login suspeito
```

O resultado de cada especialista é consolidado depois. Fan-out não deve ser usado quando há dependência entre etapas ou quando alguma ferramenta altera estado.

### Topologia `approval_gated_execution`

Usada quando existe uma ação de alto risco. O router planeja inspeção e preparação, o Workflow pausa, o operador aprova e só então o executor tenta realizar a operação.

Exemplo:

```text
Conter endpoint host-042 por comportamento malicioso
```

### Como decidir se deve usar Cognitive Router

Use-o quando:

- a mensagem do usuário pode representar intenções diferentes;
- a solicitação pode precisar de especialistas distintos;
- o fan-out read-only melhora o tempo de resposta;
- existe um catálogo controlado de topologias;
- a decisão precisa ser explicada e auditada.

Prefira workflow explícito quando:

- a operação é conhecida e crítica;
- a ordem das etapas é fixa;
- há dependências fortes entre etapas;
- compensação e rollback são essenciais;
- o custo de uma decisão errada é alto.

### Separação correta de responsabilidades

```text
Cognitive Router → escolhe o plano permitido
Workflow         → controla estado e transições
Supervisor       → coordena agentes e consolida resultado
MCP              → chama serviços e ferramentas
Policy/IAM       → autoriza ou nega a operação
Executor         → realiza a mutação aprovada
```

Essa separação evita que o modelo de linguagem se torne, sozinho, a autoridade para executar uma ação de segurança.

## 13. Como transformar este template em um projeto real

1. Defina o domínio e os recursos que podem ser consultados.
2. Especifique os workflows de investigação, aprovação e remediação.
3. Mantenha o mock como suíte de regressão.
4. Implemente adaptadores MCP reais por serviço.
5. Configure IAM mínimo e identidades de workload.
6. Adicione persistência para sessões e estados de workflow.
7. Integre o executor de endpoint escolhido.
8. Implemente aprovação humana com identidade verificável.
9. Adicione timeout, retry, circuit breaker e idempotência.
10. Teste cenários positivos, negativos, repetidos e interrompidos.
11. Faça implantação gradual em um compartimento de laboratório.
12. Só habilite mutações após homologação e revisão de segurança.

## 14. Limitações e próximos pontos de implementação

Este projeto não é uma plataforma SOC pronta. A implementação real deve acrescentar autenticação do Gateway, segregação de tenants, persistência, observabilidade distribuída, políticas IAM, cofre de segredos, auditoria, métricas, testes de carga e integração com os produtos de segurança escolhidos.

O valor do template está em oferecer uma base coerente para testar o raciocínio com mock, compreender o plano, visualizar o workflow, trocar para leituras OCI e posteriormente conectar executores reais sem alterar a estrutura principal do agente.

## Finalidade

Projeto de referência para aprendizado, prototipação e evolução de automação de segurança baseada em agentes no OCI.
