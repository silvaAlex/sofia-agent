# Arquitetura do Agente Financeiro Sofia

## Visão geral

Sofia é uma API em Python que expõe agentes financeiros via HTTP.
O backend usa **FastAPI** para a camada de API e **CrewAI** para orquestração dos agentes.

Objetivo: responder dúvidas financeiras, explicar conceitos e apoiar análise de carteira com base no contexto do usuário, sem prometer retorno ou substituir profissional certificado (ver `src/core/soul.md`).

## Componentes

| Camada | Responsabilidade | Local |
| --- | --- | --- |
| API | Recebe requisições, valida entrada, retorna resposta | `src/app.py` |
| Aplicação | Coordena modo, sessão, contexto e chamada do agente | `src/application/chat_service.py` |
| Persistência | Armazena usuários, sessões e mensagens; migrações do schema | `src/infrastructure/`, `migrations/` |
| Config | Carrega env/segredos e parâmetros de runtime | `src/config.py`, `.env` |
| Adaptador de agente | Monta crew, define tarefa e executa o agente | `src/agent/core.py` |
| Roteamento de modo | Cataloga intenções, classifica sem LLM e aplica fallback explícito | `src/agent/intent.py`, `src/agent/mode.py` |
| LLM | Cliente/modelo usado pelos agentes | `src/llm/client.py` |
| Tools | Funções chamadas pelos agentes (cálculos, leitura de conhecimento) | `src/tools/` |
| Domínio financeiro | Valores monetários, taxas, períodos e resultados tipados | `src/domain/finance.py` |
| Conhecimento | Base estática de produtos/políticas e persona/soul | `src/knowledge/`, `src/core/` |
| Dados | Dados de apoio e dataset versionado de intenções | `data/` (`produtos_financeiros.json`, `intent_examples.json`) |

## Convenções do domínio financeiro

- `Money.amount` é `Decimal`, exige uma moeda (`BRL`, `EUR` ou `USD`) e é quantizado a duas casas decimais. O padrão é `ROUND_HALF_UP`; também são suportados `ROUND_HALF_EVEN`, `ROUND_DOWN` e `ROUND_UP`. O arredondamento é selecionado explicitamente no modelo quando não se deseja o padrão.
- `Rate` sempre informa se `value` está em `fraction` (por exemplo, `0.05`) ou `percent` (por exemplo, `5`), além do período de referência. Os métodos `as_fraction()` e `as_percent()` convertem a representação sem alterar o período.
- `Period` exige quantidade inteira positiva e unidade explícita (`day`, `month` ou `year`). `FinancialResult` combina um valor monetário e seu período.
- Valores não finitos, moedas/unidades desconhecidas e períodos não positivos são inválidos. Os modelos ficam em `src/domain/` e não dependem de CrewAI nem de SDK de LLM.
- Os campos numéricos atuais de `GastosPayload` são mantidos por compatibilidade com o schema de saída do agente; o novo domínio não altera o formato existente da API.

## Agentes (CrewAI)

Três agentes especializados, coordenados por uma crew:

1. **Analista de Dados** (`data_analyst`)
   - Coleta e consolida dados financeiros disponíveis (arquivos em `data/`, entradas do usuário).
   - Calcula métricas (totais, variação, composição) via tools.
   - Entrega números e evidências; não recomenda produto.

2. **Consultor Financeiro** (`consultant`)
   - Explica conceitos e produtos em linguagem acessível (modo educador).
   - Usa `src/knowledge/` e `src/core/persona.md` para tom e conteúdo.
   - Não faz recomendação personalizada de investimento.

3. **Analista de Investimentos** (`investment_analyst`)
   - Analisa perfil/objetivo informado pelo usuário e dados de produtos.
   - Sugere ajustes de carteira com base em risco, horizonte e diversificação.
   - Sempre explicita riscos e premissas; nunca garante rentabilidade.

> A persona pública é única ("Sofia"); os três agentes são papéis internos. A resposta final deve soar como uma única voz (regras em `src/core/soul.md` e `src/core/persona.md`).

## Classificação de intenção e fallback

- O catálogo oficial de intenções (`educador`, `investimentos`, `gastos`) e seus exemplos versionados ficam em `data/intent_examples.json` (`version: "1.0.0"`), sem acoplamento de regras de domínio ao LLM.
- `IntentClassifier` (`src/agent/intent.py`) combina similaridade TF-IDF (unigramas, bigramas e n-gramas de caracteres), pistas discursivas e análise por cláusulas para tratar negação e correção contrastiva.
- Quando a confiança é insuficiente (`low_confidence`) ou há competição entre múltiplas intenções (`ambiguous`), o serviço não roteia silenciosamente: retorna `mode: "esclarecimento"` com opções explícitas (`clarification_options`) para que o usuário esclareça (por nome ou número na sessão) ou reformule com negação/correção.
- A avaliação determinística (`evaluate_dataset()`) mede precisão, recall, F1 por intenção via *leave-one-out* e valida casos de negação, ambiguidade e intenções múltiplas.

## Fluxo de uma requisição

1. Cliente chama `POST /chat` com mensagem e, opcionalmente, `session_id`, `user_id` e `profile`.
2. FastAPI valida o payload e delega ao `ChatService`; não importa nem instancia CrewAI.
3. O serviço executa `Guardrails.check_input`, classifica a intenção de forma determinística e, em caso de ambiguidade ou baixa confiança, devolve resposta explícita em `mode: "esclarecimento"`.
4. Com intenção clara, carrega contexto base, acrescenta perfil/histórico da sessão quando informado e chama o agente por uma interface injetada.
5. `core.py` adapta a chamada à CrewAI, monta a tarefa e executa as ferramentas permitidas.
6. Após sucesso, o serviço grava a mensagem do usuário e a resposta em uma transação e devolve resposta e metadados à API.

O serviço é independente do FastAPI. Seu executor, provedor de contexto e armazenamento de sessão são dependências substituíveis, permitindo testes unitários sem iniciar a API. A implementação SQLAlchemy padrão persiste todas as mensagens de sessões identificadas; o contexto enviado ao agente contém somente as dez interações mais recentes. Mensagens têm timestamp UTC e identificador monotônico, usados para ordenação e paginação por cursor (`before_id`). Sessões sem `session_id` não retêm histórico. O perfil é usado somente na requisição e não é persistido.

```mermaid
flowchart TD
    Client[Cliente] --> API[FastAPI /chat]
    API -->|valida e delega| Service[ChatService]
    Service --> Mode[Detecta modo]
    Service --> Context[Carrega contexto base]
    Service --> Profile{Perfil informado?}
    Profile -->|sim| ProfileContext[Acrescenta perfil ao contexto]
    Profile -->|não| Session{session_id informado?}
    ProfileContext --> Session
    Session -->|sim| History[Carrega histórico recente do banco]
    Session -->|não| Agent
    History --> Agent[Adaptador CrewAI]
    Context --> Agent
    Mode --> Agent
    Agent --> Tools[Tools e base de conhecimento]
    Agent --> Result[Resposta do agente]
    Result --> Save{session_id informado?}
    Save -->|sim| Store[Persiste turno no banco]
    Save -->|não| Return[Retorna resposta]
    Store --> Return
    Return --> API
    API --> Client
```

## API e estratégia de versionamento

A superfície HTTP usa **versionamento explícito por prefixo de URI** (`/v1`), apoiado por modelos Pydantic versionados em `src/api/v1/schemas.py` e reexportados em `src/api/schemas.py`:

- Rotas canônicas versionadas: `GET /v1/health` e `POST /v1/chat`.
- Rotas de compatibilidade: `GET /health` e `POST /chat` permanecem ativas como aliases para a versão `v1` durante a evolução inicial.
- Cabeçalho de versão: todas as respostas incluem `X-API-Version: v1`.
- Evolução: alterações incompatíveis (breaking changes) deverão ser publicadas em um novo prefixo (`/v2`) e novo submódulo (`src/api/v2/schemas.py`), preservando o contrato `v1` sem acoplar regras de domínio ao LLM.

### Contratos de entrada e saída (`v1`)

- `HealthResponse`: `{ "status": "ok" }`
- `ChatRequest` (`extra="forbid"`):
  - `message` (`str`, obrigatório): entre `1` e `4000` caracteres após remoção de espaços nas extremidades.
  - `session_id` (`str | null`, opcional): entre `1` e `128` caracteres, padrão `^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$`.
  - `user_id` (`str | null`, opcional): mesmo formato do `session_id`; requer `session_id` e serve apenas como identificador, não como autenticação.
  - `profile` (`object | null`, opcional): dicionário JSON-serializável com no máximo `20` chaves e `4096` bytes serializados.
- `ChatResponse`:
  - `reply` (`str`): resposta textual da Sofia.
  - `mode` (`"educador" | "investimentos" | "gastos" | "esclarecimento" | "bloqueado"`): modo selecionado.
  - `agent` (`str`): identificador/papel do agente que respondeu.
  - `markdown_path` (`str | null`, omitido quando `null`): caminho do arquivo Markdown gerado, quando aplicável.
  - `clarification_options` (`list[str] | null`, omitido quando `null`): opções de intenção sugeridas no modo `"esclarecimento"`.
  - `intent_confidence` (`float | null`, omitido quando `null`): pontuação determinística de confiança quando aplicável.
- `ErrorResponse` (envelope estável para `422`, `4xx` e `500`):
  - `detail` (`str`): resumo do erro (compatibilidade com clientes FastAPI).
  - `error` (`{ "code": str, "message": str, "details"?: [{ "field"?: str, "message": str, "type"?: str }] }`): estrutura estável sem exposição de exceções, stack traces ou valores sensíveis.

## Tools

- `calculator` — operações matemáticas/financeiras determinísticas (juros, percentuais, totais). Evita cálculo "de cabeça" pelo LLM.
- `knowledge_loader` — carrega trechos de `src/knowledge/` e `data/` sob demanda.
- `registry` — registra/expõe tools disponíveis para os agentes.

Tools são puras e sem efeitos colaterais externos; dados sensíveis não são persistidos.

## Persistência, retenção e exclusão

- `src/core/memory.md`: diretrizes do que pode ser lembrado na conversa (curto prazo) e o que não deve ser persistido.
- `users`: identificador fornecido pelo cliente e timestamp de criação. `user_id` é apenas um identificador; a API ainda não autentica nem comprova a identidade do solicitante.
- `chat_sessions`: `session_id`, usuário opcional e timestamps de criação/atualização. Um identificador existente não pode ser reutilizado com outro usuário.
- `messages`: mensagens separadas por papel (`user`/`assistant`), com timestamp UTC e índice composto por sessão/ID. A paginação do armazenamento usa `before_id` e ordenação pelo ID monotônico.
- Retenção: não há expiração automática; mensagens permanecem no banco até exclusão explícita. `SQLAlchemySessionStore.delete_session()` remove a sessão e seu histórico; `delete_user()` remove todas as sessões e mensagens relacionadas. Essas operações ainda não são expostas por endpoint HTTP.
- O perfil continua transitório e não é armazenado. Chamadas sem `session_id` também não criam registros.

### Configuração e migrações do banco

- `DATABASE_URL` aceita URLs SQLAlchemy. PostgreSQL deve usar `postgresql+psycopg://`; o padrão de desenvolvimento é `sqlite:///./data/sofia.db`. O valor é tratado como segredo e não deve ser registrado em logs.
- As migrações ficam em `migrations/` e são aplicadas explicitamente antes de iniciar a aplicação: `alembic upgrade head`. Para reverter a migração atual: `alembic downgrade -1`.
- Faça backup antes de migrações em produção. A migração inicial cria as tabelas `users`, `chat_sessions` e `messages`; não há migrações automáticas no startup.

## Configuração e execução

Variáveis de configuração (`.env`, ver `.env.example`):

- `LLM_API_KEY` é necessária ao chamar o modelo; pode ficar vazia para iniciar a API e usar endpoints que não chamam o LLM. O valor não é exposto em representações de configuração.
- `LLM_PROVIDER` é opcional e atualmente aceita somente `openai` (padrão).
- `LLM_MODEL` é opcional; padrão `gpt-4o-mini`. Informe o nome do modelo sem prefixo de provedor.
- `APP_ENV` é opcional; aceita `dev`, `test` ou `prod` (padrão `dev`).
- `LOG_LEVEL` é opcional; aceita `DEBUG`, `INFO`, `WARNING`, `ERROR` ou `CRITICAL` (padrão `INFO`).
- `BASE_DIR` é opcional; padrão é a raiz do repositório.
- `DATABASE_URL` é opcional; padrão `sqlite:///./data/sofia.db`. Para PostgreSQL, use `postgresql+psycopg://usuario:senha@host:5432/banco`.

`API_KEY` e `MODEL_NAME` continuam aceitos como aliases legados de `LLM_API_KEY` e `LLM_MODEL`, respectivamente. Prefira os nomes canônicos em novas configurações. Valores não suportados e nomes de modelo vazios são rejeitados com erro de validação.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn src.app:app --reload
```

## Decisões e limites

- CrewAI para separar papéis; FastAPI para contrato HTTP simples.
- Um único ponto de entrada de chat; roteamento interno por intenção (evita múltiplos endpoints por agente).
- Sem recomendações como garantia; sempre citar risco/incerteza (soul).
- `user_id` não equivale a autenticação/autorização; implantação multiusuário deve adicionar identidade confiável antes de expor dados financeiros entre contas.
- Sem execução de código arbitrário via tools.
- Evolução futura: autenticação, rotas de consulta/exclusão de histórico, observabilidade e testes de avaliação de respostas.
