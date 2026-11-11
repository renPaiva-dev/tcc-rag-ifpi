# ADR 0010: Memória de conversa pela reescrita da pergunta

**Situação:** aceita.

## Contexto

"E em POO?", depois de uma pergunta sobre faltas em Banco de Dados II, não tinha como ser respondida: cada pergunta era tratada sozinha.

## Decisão

Com as três últimas trocas, o modelo reescreve a nova mensagem como uma pergunta que se entende sozinha, trocando siglas pelo nome da disciplina do aluno. A busca e os dados do SUAP usam essa versão, e a tela mostra "Entendi como: …".

## Alternativas consideradas

Mandar o histórico inteiro no prompt da resposta: mais tokens a cada pergunta e a busca continuaria recebendo só "e em POO?".

## Consequências

Uma chamada a mais ao modelo por pergunta de seguimento. A reescrita do modelo pequeno piorou 2 de 12 conversas.

## Evidência

Nota da segunda pergunta de 5,0 para 8,5 em 12 conversas (seção 5.13).
