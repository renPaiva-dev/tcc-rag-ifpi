# Monografia no padrão ABNT do IFPI

Gera `../TCC_Renato_de_Paiva_Belarmino.docx` a partir de `monografia.md` (exportado
do documento da monografia) no formato dos TCCs do IFPI Campus Teresina Central:
capa com o símbolo do IFPI, folha de rosto, ficha catalográfica, folha de aprovação,
resumo, abstract, listas, sumário, Arial 12, espaçamento 1,5, margens 3/2 cm e
numeração a partir da Introdução.

O sumário e as listas trazem as páginas, que só se conhecem depois de montar o
documento. Por isso a geração tem duas passagens:

```bash
cd docs/monografia/abnt
npm install docx@9.5.1
node gerar.js monografia.md saida.docx paginas.json          # gera
soffice --headless --convert-to pdf saida.docx               # converte
python paginas.py saida.pdf saida.mapa.json paginas.json     # lê as páginas
node gerar.js monografia.md saida.docx paginas.json          # gera de novo com as páginas
```

Repita as duas últimas etapas até `paginas.json` não mudar.
