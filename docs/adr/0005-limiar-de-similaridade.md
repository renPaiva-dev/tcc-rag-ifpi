# ADR 0005: Recusar sem chamar o modelo abaixo de um limiar

**Situação:** aceita.

## Contexto

Perguntas fora do escopo ("onde fica o estacionamento?") chegavam ao modelo, que às vezes inventava uma resposta com os trechos mais próximos.

## Decisão

Se nenhum trecho tem similaridade de cosseno de pelo menos 0,85 com a pergunta, o sistema responde com a frase fixa de recusa e não chama o modelo. Com o modelo por API, que recusa sozinho o que não está nos trechos, o limiar é 0,82.

## Alternativas consideradas

Confiar só na recusa do modelo (segunda barreira, mantida): o Qwen3 4B nem sempre recusava. Limiar pela nota do reranker: testado na versão 2 da busca e descartado (seção 5.9).

## Consequências

Duas barreiras contra a alucinação: o limiar, antes do modelo, e a frase de recusa no prompt, depois dele. Perguntas pessoais (com o aluno no SUAP) passam pelo limiar, porque a resposta vem dos dados dele.

## Evidência

Calibrado com 15 perguntas respondíveis e 12 fora do escopo: 0,85 não bloqueia nenhuma respondível (seção 5.2; `eval/calibrar_limiar.py`).
