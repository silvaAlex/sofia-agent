# Sofia Agente financeira

Sofia é um agente financeiro baseado em inteligência artificial, projetado para auxiliar usuários na análise e compreensão de produtos financeiros.

## API

- `GET /v1/health` (e alias `GET /health`) retorna `{"status": "ok"}` quando o serviço está disponível.
- `POST /v1/chat` (e alias `POST /chat`) aceita `{"message": "..."}` e os campos opcionais `session_id` e `profile` (campos extras desconhecidos são rejeitados com `422`):
  - `message`: string obrigatória (1 a 4000 caracteres após `strip`).
  - `session_id`: identificador opcional (1 a 128 caracteres no padrão `^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$`).
  - `profile`: objeto JSON opcional com até 20 chaves e 4096 bytes serializados.
  - A resposta contém `reply`, `mode` (`educador`, `investimentos`, `gastos`, `esclarecimento` ou `bloqueado`), `agent` e, quando aplicável, `markdown_path`, `clarification_options` e `intent_confidence`.
- Todas as respostas HTTP incluem o cabeçalho `X-API-Version: v1`.
- Erros (`422`, `4xx`, `500`) retornam o envelope estável `ErrorResponse`: `{"detail": "...", "error": {"code": "...", "message": "...", "details": [...]}}`, sem expor detalhes internos ou stack traces.

Os testes da API substituem o executor do agente por um mock; eles não chamam um provedor de LLM.

## Fluxo da aplicação

O endpoint valida a requisição e delega ao `ChatService` (`src/application/chat_service.py`), que seleciona o modo, combina o contexto base com perfil/histórico opcional e chama o adaptador de agente. O serviço recebe executor, provedor de contexto e armazenamento de sessão por injeção, portanto seus testes unitários não precisam iniciar FastAPI nem acessar um LLM. O histórico é mantido em memória por processo, limitado às dez interações mais recentes por `session_id`; chamadas sem `session_id` são stateless. Consulte `docs/architeture.md` para detalhes.

## Funcionalidades

- Análise de produtos financeiros: Sofia pode analisar diferentes produtos financeiros, como investimentos, empréstimos e seguros, fornecendo informações detalhadas sobre taxas, riscos e benefícios.
- Comparação de produtos: O agente pode comparar diferentes produtos financeiros, ajudando os usuários a tomar decisões informadas com base em suas necessidades e objetivos.
- Simulações financeiras: Sofia pode realizar simulações financeiras, permitindo que os usuários visualizem diferentes cenários e entendam o impacto de suas escolhas financeiras ao longo do tempo.
- Educação financeira: Sofia oferece recursos educacionais para ajudar os usuários a melhorar seu conhecimento sobre finanças pessoais, investimentos e planejamento financeiro.
