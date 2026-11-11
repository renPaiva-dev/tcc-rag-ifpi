# ADR 0006: Um trecho por artigo, com o rótulo de citação

**Situação:** aceita.

## Contexto

A citação precisa apontar documento, artigo e página, e um trecho cortado no meio de um artigo perdia o contexto (o caput separado dos parágrafos).

## Decisão

A ingestão divide as normas por artigo (com seção e capítulo no cabeçalho do trecho) e só corta artigos maiores que 450 tokens, com sobreposição de 50. Cada trecho guarda o rótulo `[Documento, Art. X, p. Y]` que o modelo copia na resposta. Tabelas com uma linha por assunto (o calendário, uma por campus) viram um trecho por linha.

## Alternativas consideradas

Divisão por tamanho fixo de caracteres ou tokens, sem olhar a estrutura da norma.

## Consequências

Os PPCs, que não têm artigos, são divididos por seção. O código corrige rótulos copiados errado pelo modelo (página ou parágrafo trocados) quando documento e artigo batem com um trecho recebido.

## Evidência

Erros de calendário de outro campus resolvidos com um trecho por campus (seção 5.9).
