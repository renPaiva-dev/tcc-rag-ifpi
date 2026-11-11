# ADR 0008: Contas da situação do aluno feitas em código

**Situação:** aceita.

## Contexto

Modelos de linguagem erram contas simples e, perguntados sobre uma formatura, inventaram uma data que os dados não permitiam.

## Decisão

Faltas restantes (25% da carga horária, Art. 114), nota necessária no exame final (12 menos a média, Art. 115) e previsão de conclusão (simulação semestre a semestre com pré-requisitos e oferta) são calculadas em `src/suap.py`. O modelo só recebe os resultados e os explica, com a regra citada.

## Alternativas consideradas

Mandar os dados brutos e pedir ao modelo que faça as contas.

## Consequências

As contas têm testes automatizados (`tests/test_suap.py`). Uma pergunta que exige conta não implementada recebe "o sistema não consegue calcular" em vez de um número inventado.

## Evidência

Número certo em 12 de 12 perguntas sobre o SUAP, conferindo as respostas; 10 de 12 pela verificação automática, que não aceita "10 vezes" no lugar de "10 faltas" (seção 5.10).
