# Documentação

| Documento | Conteúdo |
| --- | --- |
| [requisitos.md](requisitos.md) | Requisitos funcionais e não funcionais, com o módulo que atende cada um |
| [arquitetura.md](arquitetura.md) | Visão geral, ingestão, consulta, casos de uso, módulos e avaliação (diagramas em Mermaid) |
| [adr/](adr/README.md) | Registros de decisão: por que RAG, modelo local, reranker, limiar, contas do SUAP em código etc. |
| [monografia/](monografia/) | Monografia (.docx e .pdf), o texto em Markdown e o gerador no padrão ABNT (`abnt/`) |
| [monografia/figuras/](monografia/figuras/) | Diagramas da monografia; `gerar_diagramas.py` os refaz a partir do código |
| [capturas/](capturas/) | Capturas de tela da interface, com alunos fictícios |

Testes automatizados: pasta [`tests/`](../tests/), rodados com
`.venv/bin/python -m pytest tests` e, a cada envio ao GitHub, pelo workflow
[`.github/workflows/testes.yml`](../.github/workflows/testes.yml).
