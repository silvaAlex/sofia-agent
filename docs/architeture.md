# Arquitetura do Agente Financeiro Sofia

## Visão geral

Sofia é uma API em Python que expõe agentes financeiros via HTTP.
O backend usa **FastAPI** para a camada de API e **CrewAI** para orquestração dos agentes.

Objetivo: responder dúvidas financeiras, explicar conceitos e apoiar análise de carteira com base no contexto do usuário, sem prometer retorno ou substituir profissional certificado (ver `src/core/soul.md`).

## Componentes

| Camada | Responsabilidade | Local |
| --- | --- | --- |
| API | Recebe requisições, valida entrada, retorna resposta | `src/app.py` |
| Config | Carrega env/segredos e parâmetros de runtime | `src/config.py`, `.env` |
| Orquestração | Monta crew, define tarefa e delega ao agente certo | `src/agent/core.py` |
| Roteamento de modo | Detecta intenção e seleciona modo/agente (educador, consultor, controle de gastos) | `src/agent/mode.py` |
| LLM | Cliente/modelo usado pelos agentes | `src/llm/client.py` |
| Tools | Funções chamadas pelos agentes (cálculos, leitura de conhecimento) | `src/tools/` |
| Conhecimento | Base estática de produtos/políticas e persona/soul | `src/knowledge/`, `src/core/` |
| Dados | Dados de apoio (ex.: produtos financeiros em JSON) | `data/` |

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

## Fluxo de uma requisição

1. Cliente chama `POST /chat` com mensagem (e opcionalmente contexto/perfil).
2. API valida payload e carrega configuração.
3. `mode.py` classifica intenção -> define modo/agente principal.
4. `core.py` monta a tarefa CrewAI com:
   - instruções de sistema (`soul.md` + `persona.md` do modo),
   - conhecimento relevante (`knowledge_loader`),
   - ferramentas permitidas (`registry`).
5. Crew executa; agente(s) chamam tools quando necessário.
6. Resposta é normalizada e devolvida pela API (texto + metadados: modo/agente usado).

```text
Cliente -> FastAPI (/chat) -> Router de modo -> CrewAI
                                     |-> Analista de Dados
                                     |-> Consultor
                                     |-> Analista de Investimentos
                                           |-> Tools (calculator, knowledge_loader)
                                           |-> Knowledge/Data
```

## API (superfície inicial)

- `GET /health` — status do serviço.
- `POST /chat` — mensagem do usuário; retorna resposta da Sofia.
  - entrada: `{ "message": str, "session_id"?: str, "profile"?: object }`
  - saída: `{ "reply": str, "mode": str, "agent": str }`

`message` precisa conter ao menos um caractere não branco. Entradas inválidas retornam `422`; falhas internas retornam `500` com `{"detail": "Internal server error"}`, sem expor exceções ou stack traces. Os contratos são definidos pelos modelos Pydantic em `src/app.py`.

## Tools

- `calculator` — operações matemáticas/financeiras determinísticas (juros, percentuais, totais). Evita cálculo "de cabeça" pelo LLM.
- `knowledge_loader` — carrega trechos de `src/knowledge/` e `data/` sob demanda.
- `registry` — registra/expõe tools disponíveis para os agentes.

Tools são puras e sem efeitos colaterais externos; dados sensíveis não são persistidos.

## Memória e contexto

- `src/core/memory.md`: diretrizes do que pode ser lembrado na conversa (curto prazo) e o que não deve ser persistido.
- Sessão: identificada por `session_id`; contexto de conversa mantido apenas em memória de runtime (sem gravar dados sensíveis).
- Sem banco de dados na versão inicial; arquivos em `data/` são leitura.

## Configuração e execução

Variáveis esperadas (`.env`, ver `.env.example`):

- `API_KEY` (ou provider configurado no `llm/client.py`)
- `MODEL_NAME`
- `APP_ENV` (`dev`/`prod`), `LOG_LEVEL`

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
- Sem persistência de dados sensíveis; sem execução de código arbitrário via tools.
- Evolução futura (fora do escopo inicial): autenticação, persistência de sessões, observabilidade, testes de avaliação de respostas.
