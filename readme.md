# Sofia Agente financeira

Sofia é um agente financeiro baseado em inteligência artificial, projetado para auxiliar usuários na análise e compreensão de produtos financeiros.

## API

- `GET /health` retorna `{"status": "ok"}` quando o serviço está disponível.
- `POST /chat` aceita `{"message": "..."}` e os campos opcionais `session_id` e `profile`. A mensagem não pode estar vazia ou conter apenas espaços. A resposta contém `reply`, `mode` e `agent`.
- Requisições inválidas retornam `422`. Falhas internas retornam `500` com uma mensagem genérica, sem detalhes de exceção.

Os testes da API substituem o executor do agente por um mock; eles não chamam um provedor de LLM.

## Funcionalidades

- Análise de produtos financeiros: Sofia pode analisar diferentes produtos financeiros, como investimentos, empréstimos e seguros, fornecendo informações detalhadas sobre taxas, riscos e benefícios.
- Comparação de produtos: O agente pode comparar diferentes produtos financeiros, ajudando os usuários a tomar decisões informadas com base em suas necessidades e objetivos.
- Simulações financeiras: Sofia pode realizar simulações financeiras, permitindo que os usuários visualizem diferentes cenários e entendam o impacto de suas escolhas financeiras ao longo do tempo.
- Educação financeira: Sofia oferece recursos educacionais para ajudar os usuários a melhorar seu conhecimento sobre finanças pessoais, investimentos e planejamento financeiro.
