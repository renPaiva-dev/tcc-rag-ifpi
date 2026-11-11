# ADR 0009: Dados do SUAP só nas perguntas sobre o aluno

**Situação:** aceita.

## Contexto

Com a situação do aluno em toda pergunta, o modelo pequeno passou a citar o artigo errado (regra citada de 10 para 8 em 10), e o modelo por API aplicou os dados a uma pergunta geral, lendo o semestre 2026.1 como "1º período do curso".

## Decisão

A situação do aluno só entra no prompt quando a pergunta é sobre ela (palavras como faltas, notas, trabalho, aula ou o nome de uma disciplina dele), e cada bloco (avaliações, trabalhos, horários, histórico) só entra quando a pergunta trata dele. O dado que o SUAP não devolveu é dito à IA, para ela não recusar como se a norma não existisse.

## Alternativas consideradas

Mandar sempre todos os dados.

## Consequências

Uma pergunta pessoal formulada sem nenhuma dessas palavras pode não usar os dados; a lista fica em `PALAVRAS_PESSOAIS` (`src/suap.py`).

## Evidência

Seções 4.8 e 5.9.
