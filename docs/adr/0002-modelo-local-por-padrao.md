# ADR 0002: Modelo local por padrão, API como opção

**Situação:** aceita.

## Contexto

Custo zero, privacidade (as perguntas e os dados do SUAP não deveriam sair do computador) e um notebook com GPU de 6 GB.

## Decisão

Qwen3 4B Instruct, quantizado, rodando no Ollama, é o padrão (`LLM_PROVEDOR=ollama`). Um modelo maior por API no padrão OpenAI (gpt-oss-120b na Groq, plano gratuito) fica disponível por configuração, com modelos de reserva para quando a cota diária acaba.

## Alternativas consideradas

Só API: melhor qualidade, mas as perguntas saem do computador e o plano gratuito limita a cerca de 50 respostas por dia por modelo. Modelos locais maiores (8B ou mais): não cabem na GPU junto com o reranker.

## Consequências

Com a API, a interface avisa o aluno de que a pergunta, e os dados do SUAP quando usados, vão ao serviço da IA. O limiar muda de 0,85 para 0,82 (ADR 0005).

## Evidência

Acurácia de 78,9% (local) para 86,8% (API); alucinação de 4,3% para 0% (seção 5.9).
