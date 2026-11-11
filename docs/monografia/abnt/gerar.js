// Gera a monografia em .docx no padrão ABNT dos TCCs do IFPI.
// Uso: node gerar.js monografia.md saida.docx [paginas.json]
const fs = require("fs");
const path = require("path");
const D = require("docx");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType,
  HeadingLevel, PageBreak, Header, PageNumber, WidthType, BorderStyle, ShadingType, LevelFormat,
  PositionalTab, PositionalTabAlignment, PositionalTabRelativeTo, PositionalTabLeader, TabStopType,
  VerticalAlign, SectionType,
} = D;

const [, , ARQ_MD, SAIDA, ARQ_PAGINAS] = process.argv;
const RAIZ = "/home/renato/tcc-rag-ifpi";
const PAGINAS = ARQ_PAGINAS && fs.existsSync(ARQ_PAGINAS) ? JSON.parse(fs.readFileSync(ARQ_PAGINAS)) : {};

const AUTOR = "RENATO DE PAIVA BELARMINO";
const TITULO = "ASSISTENTE ACADÊMICO DO IFPI: geração aumentada por recuperação para responder dúvidas sobre as normas da graduação";
const TITULO_CAPA = "ASSISTENTE ACADÊMICO DO IFPI: GERAÇÃO AUMENTADA POR RECUPERAÇÃO PARA RESPONDER DÚVIDAS SOBRE AS NORMAS DA GRADUAÇÃO";
const ORIENTADOR = "Prof. Ricardo Martins";
const ANO = "2026";
const NOTA = "Trabalho de Conclusão de Curso (monografia) apresentado como exigência parcial para obtenção do diploma do Curso de Tecnologia em Análise e Desenvolvimento de Sistemas do Instituto Federal de Educação, Ciência e Tecnologia do Piauí, Campus Teresina Central.";

const FONTE = "Arial";
const CM = 567; // dxa por centímetro
const LARGURA_TEXTO = 11906 - 3 * CM - 2 * CM; // A4 menos margens 3 + 2 cm

// ---------- texto em linha: **negrito**, *itálico*, `código` ----------
function limpar(t) {
  return t.replace(/&#91;/g, "[").replace(/\\([\[\]\\_*#|`~-])/g, "$1");
}
function runs(texto, base = {}) {
  const out = [];
  const t = texto.replace(/&#91;/g, "[");
  const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\\.)/g;
  let pos = 0, m;
  const push = (s, extra = {}) => { if (s) out.push(new TextRun({ text: s, font: FONTE, ...base, ...extra })); };
  let buf = "";
  while ((m = re.exec(t))) {
    buf += t.slice(pos, m.index);
    const tok = m[0];
    if (tok.startsWith("\\")) { buf += tok[1]; }
    else {
      push(buf); buf = "";
      if (tok.startsWith("**")) push(limpar(tok.slice(2, -2)), { bold: true });
      else if (tok.startsWith("`")) push(tok.slice(1, -1), { font: "Courier New", size: (base.size || 24) - 2 });
      else push(limpar(tok.slice(1, -1)), { italics: true });
    }
    pos = m.index + tok.length;
  }
  buf += t.slice(pos);
  push(buf);
  return out;
}

// ---------- parágrafos padrão ----------
const ESP = { line: 360, before: 0, after: 0 }; // 1,5
const corpo = (texto, opts = {}) => new Paragraph({
  children: runs(texto), alignment: AlignmentType.JUSTIFIED, spacing: ESP,
  indent: { firstLine: Math.round(1.25 * CM) }, ...opts,
});
const centro = (texto, base = {}, opts = {}) => new Paragraph({
  children: runs(texto, base), alignment: AlignmentType.CENTER, spacing: ESP, ...opts,
});
const vazio = (n = 1) => Array.from({ length: n }, () => new Paragraph({ children: [], spacing: ESP }));
const quebra = () => new Paragraph({ children: [new PageBreak()] });
const tituloSemNumero = (t) => new Paragraph({
  children: [new TextRun({ text: t, bold: true, font: FONTE, size: 24 })],
  alignment: AlignmentType.CENTER, spacing: { line: 360, before: 0, after: 360 },
});

// ---------- figuras e tabelas ----------
let nFig = 0, nTab = 0;
const figuras = [], tabelas = [];
function dimensoesPng(f) {
  const b = fs.readFileSync(f);
  return [b.readUInt32BE(16), b.readUInt32BE(20)];
}
function figura(arquivo, titulo, fonte = "Elaborado pelo autor (2026).", larguraCm = 15) {
  nFig += 1;
  figuras.push({ n: nFig, titulo });
  const [w, h] = dimensoesPng(arquivo);
  // Capturas de tela ficam menores que os diagramas: o texto delas é grande
  if (fonte.startsWith("Captura de tela")) larguraCm = Math.min(larguraCm, 12);
  let largura = larguraCm / 2.54 * 96;
  let altura = largura * h / w;
  const maxAlt = 17 / 2.54 * 96;
  if (altura > maxAlt) { altura = maxAlt; largura = altura * w / h; }
  return [
    new Paragraph({ children: [new TextRun({ text: `Figura ${nFig} – ${titulo}`, font: FONTE, size: 24 })],
      alignment: AlignmentType.CENTER, spacing: { before: 240, after: 120, line: 240 }, keepNext: true }),
    new Paragraph({ children: [new ImageRun({ type: "png", data: fs.readFileSync(arquivo),
      transformation: { width: Math.round(largura), height: Math.round(altura) } })],
      alignment: AlignmentType.CENTER, spacing: { after: 60 }, keepNext: true }),
    new Paragraph({ children: [new TextRun({ text: `Fonte: ${fonte}`, font: FONTE, size: 20 })],
      alignment: AlignmentType.CENTER, spacing: { after: 240, line: 240 } }),
  ];
}
const BORDA = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const SEM = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function tabela(linhas, titulo, fonte = "Elaborado pelo autor (2026).") {
  nTab += 1;
  tabelas.push({ n: nTab, titulo });
  const celulas = linhas.map((l) => l.replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim()));
  const cab = celulas[0];
  const dados = celulas.slice(2);
  const ncol = cab.length;
  // Peso de cada coluna: tamanho médio do conteúdo, sem ser menor que a maior palavra
  const media = (j) => dados.reduce((a, r) => a + (r[j] || "").length, 0) / Math.max(dados.length, 1);
  const maiorPalavra = (j) => Math.max(...celulas.filter((_, i) => i !== 1).flatMap((r) => (r[j] || "").split(/\s+/).map((w) => w.length)));
  const pesos = cab.map((h, j) => Math.max(media(j), maiorPalavra(j) * 1.1, 4));
  const soma = pesos.reduce((a, b) => a + b, 0);
  // Mínimo: a maior palavra da coluna cabe sem quebrar (Arial 10, ~130 dxa por letra)
  const minimos = cab.map((_, j) => Math.max(1000, Math.round(maiorPalavra(j) * 130 + 250)));
  let larguras = pesos.map((p, j) => Math.max(Math.round(LARGURA_TEXTO * p / soma), minimos[j]));
  // Devolve o excesso tirando das colunas maiores, sem ficar abaixo do mínimo
  let excesso = larguras.reduce((a, b) => a + b, 0) - LARGURA_TEXTO;
  while (excesso > 0) {
    const k = larguras.indexOf(Math.max(...larguras.map((l, j) => (l > minimos[j] ? l : 0))));
    const tira = Math.min(excesso, larguras[k] - minimos[k]);
    if (tira <= 0) break;
    larguras[k] -= tira; excesso -= tira;
  }
  larguras[larguras.indexOf(Math.max(...larguras))] += LARGURA_TEXTO - larguras.reduce((a, b) => a + b, 0);
  const linha = (r, cabecalho) => new TableRow({
    tableHeader: cabecalho,
    children: r.map((c, j) => new TableCell({
      width: { size: larguras[j], type: WidthType.DXA },
      margins: { top: 40, bottom: 40, left: 80, right: 80 },
      verticalAlign: VerticalAlign.CENTER,
      shading: cabecalho ? { type: ShadingType.CLEAR, fill: "E7E6E6", color: "auto" } : undefined,
      children: [new Paragraph({ children: runs(c || "", { size: 20, bold: cabecalho || undefined }),
        spacing: { line: 240 }, alignment: AlignmentType.LEFT })],
    })),
  });
  return [
    new Paragraph({ children: [new TextRun({ text: `Tabela ${nTab} – ${titulo}`, font: FONTE, size: 24 })],
      alignment: AlignmentType.CENTER, spacing: { before: 240, after: 120, line: 240 }, keepNext: true }),
    new Table({
      width: { size: LARGURA_TEXTO, type: WidthType.DXA }, columnWidths: larguras,
      borders: { top: BORDA, bottom: BORDA, left: SEM, right: SEM, insideHorizontal: BORDA, insideVertical: SEM },
      rows: [linha(cab, true), ...dados.map((r) => linha(r.concat(Array(ncol - r.length).fill("")).slice(0, ncol), false))],
    }),
    new Paragraph({ children: [new TextRun({ text: `Fonte: ${fonte}`, font: FONTE, size: 20 })],
      spacing: { before: 60, after: 240, line: 240 } }),
  ];
}

// Títulos das tabelas, na ordem em que aparecem no texto
const TITULOS_TABELAS = [
  "Comparação entre os trabalhos relacionados",
  "Documentos indexados",
  "Requisitos funcionais",
  "Requisitos não funcionais",
  "Tecnologias utilizadas",
  "Conjuntos de perguntas da avaliação",
  "Recursos da API do SUAP utilizados",
  "Configurações da busca no conjunto de desenvolvimento",
  "Resultados gerais das três configurações",
  "Modelo local e modelo por API nas 47 perguntas",
  "Erros encontrados no uso e correções",
  "Avaliação das perguntas sobre a situação do aluno",
  "Perguntas sem resposta nas normas, sem e com a regra 6",
  "Calendário e PPC nas três configurações",
  "Calendário e PPC por documento",
  "Memória de conversa: notas da segunda pergunta",
  "O que o SUAP entrega e o que o assistente acrescenta",
  "Perguntas do gabarito e notas",
];
const FONTES_TABELAS = { 1: "Elaborado pelo autor a partir dos trabalhos citados (2026).", 2: "Elaborado pelo autor a partir dos documentos do IFPI (2026)." };

// Conteúdos incorporados no documento online -> figuras do repositório
const INCORPORADOS = [
  { chave: "Arquitetura do sistema", arq: "docs/monografia/figuras/arquitetura.png", titulo: "Arquitetura do sistema: ingestão e consulta, com as duas barreiras contra a alucinação" },
  { chave: "casos de uso", arq: "docs/monografia/figuras/casos_de_uso.png", titulo: "Diagrama de casos de uso" },
  { chave: "sequência", arq: "docs/monografia/figuras/sequencia.png", titulo: "Diagrama de sequência de uma pergunta" },
  { chave: "47 perguntas", arq: "docs/monografia/figuras/grafico_configuracoes.png", titulo: "Acurácia e taxa de alucinação nas três configurações", fonte: "Elaborado pelo autor a partir das planilhas julgadas (2026)." },
  { chave: "por tipo", arq: "docs/monografia/figuras/grafico_por_tipo.png", titulo: "Acurácia por tipo de pergunta", fonte: "Elaborado pelo autor a partir das planilhas julgadas (2026)." },
];
const FONTE_CAPTURA = "Captura de tela do sistema, elaborada pelo autor (2026).";
// Capturas do SUAP no modo de demonstração (alunos fictícios), depois da figura 6 (seção 4.8)
const FIGURAS_SUAP = [
  ["docs/capturas/8_horario.png", "Pergunta sobre os horários de aula, respondida com os dados do SUAP (aluna fictícia)"],
  ["docs/capturas/9_avaliacoes.png", "Próximas avaliações da aluna, lidas do SUAP (aluna fictícia)"],
];
const CAPTURAS = {
  "Tela inicial do assistente": "docs/capturas/1_tela_inicial.png",
  "Resposta com a fonte numerada": "docs/capturas/2_resposta_com_fontes.png",
  "Trechos consultados abertos": "docs/capturas/3_trechos_consultados.png",
  "Resposta tirada do PPC do curso": "docs/capturas/4_resposta_do_ppc.png",
  "Recusa de pergunta fora do escopo": "docs/capturas/5_recusa.png",
};

// ---------- listas numeradas e com marcadores ----------
const numeracoes = [{ reference: "marcador", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
  style: { paragraph: { indent: { left: Math.round(1.25 * CM) + 360, hanging: 360 } } } }] }];
let nLista = 0;
function novaListaNumerada() {
  nLista += 1;
  const ref = `num${nLista}`;
  numeracoes.push({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: Math.round(1.25 * CM) + 360, hanging: 360 } } } }] });
  return ref;
}

// ---------- títulos ABNT ----------
const sumario = []; // {nivel, texto, chave}
function tituloCapitulo(texto) {
  sumario.push({ nivel: 1, texto: texto.toUpperCase() });
  return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true,
    children: [new TextRun({ text: texto.toUpperCase(), bold: true, font: FONTE, size: 24, color: "000000" })],
    spacing: { before: 0, after: 360, line: 360 } });
}
function tituloSecao(texto) {
  sumario.push({ nivel: 2, texto: texto.toUpperCase() });
  return new Paragraph({ heading: HeadingLevel.HEADING_2, keepNext: true,
    children: [new TextRun({ text: texto.toUpperCase(), font: FONTE, size: 24, color: "000000" })],
    spacing: { before: 360, after: 240, line: 360 } });
}
function tituloSubsecao(texto) {
  sumario.push({ nivel: 3, texto });
  return new Paragraph({ heading: HeadingLevel.HEADING_3, keepNext: true,
    children: [new TextRun({ text: texto, bold: true, font: FONTE, size: 24, color: "000000" })],
    spacing: { before: 240, after: 240, line: 360 } });
}
function tituloPosTextual(texto) {
  sumario.push({ nivel: 0, texto: texto.toUpperCase() });
  return new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: texto.toUpperCase(), bold: true, font: FONTE, size: 24, color: "000000" })],
    spacing: { before: 0, after: 360, line: 360 } });
}

// ---------- leitura do markdown ----------
const md = fs.readFileSync(ARQ_MD, "utf8").split("\n");
const secoes = {}; // nome -> linhas
let atual = null;
for (const l of md) {
  const h2 = l.match(/^## (.+)/);
  if (h2) { atual = h2[1].trim(); secoes[atual] = []; continue; }
  if (atual) secoes[atual].push(l);
}

function blocos(linhas, contexto = {}) {
  const out = [];
  let i = 0;
  let subsecao = 0, secaoAtual = "";
  while (i < linhas.length) {
    let l = linhas[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^### (.+)/))) { secaoAtual = m[1].match(/^[\d.]+/)?.[0] || ""; subsecao = 0; out.push(tituloSecao(limpar(m[1]))); i++; continue; }
    if ((m = l.match(/^#### (.+)/))) { subsecao += 1; out.push(tituloSubsecao(`${secaoAtual}.${subsecao} ${limpar(m[1])}`)); i++; continue; }
    if (l.startsWith("```")) {
      const cod = []; i++;
      while (i < linhas.length && !linhas[i].startsWith("```")) { cod.push(linhas[i]); i++; }
      i++;
      for (const c of cod) {
        out.push(new Paragraph({ children: [new TextRun({ text: c || " ", font: "Courier New", size: 18 })],
          shading: { type: ShadingType.CLEAR, fill: "F2F2F2", color: "auto" }, spacing: { line: 240 },
          indent: { left: 200, right: 200 } }));
      }
      out.push(...vazio());
      continue;
    }
    if (l.startsWith("|")) {
      const tab = [];
      while (i < linhas.length && linhas[i].startsWith("|")) { tab.push(linhas[i]); i++; }
      const n = nTab + 1;
      out.push(...tabela(tab, TITULOS_TABELAS[n - 1] || `Tabela ${n}`, FONTES_TABELAS[n]));
      continue;
    }
    if ((m = l.match(/^&#91;embedded content: (.+)\\\]/))) {
      const alvo = INCORPORADOS.find((x) => m[1].includes(x.chave));
      if (alvo) out.push(...figura(path.join(RAIZ, alvo.arq), alvo.titulo, alvo.fonte));
      i++; continue;
    }
    if ((m = l.match(/^&#91;image: (.+)\\\]/))) {
      // a legenda vem na linha em itálico seguinte: *Figura — ...*
      let titulo = m[1];
      let j = i + 1;
      while (j < linhas.length && !linhas[j].trim()) j++;
      const leg = linhas[j] && linhas[j].match(/^\*Figura — (.+)\*$/);
      if (leg) { titulo = limpar(leg[1]).replace(/\.$/, ""); i = j; }
      const arq = CAPTURAS[m[1]];
      if (arq) out.push(...figura(path.join(RAIZ, arq), titulo, FONTE_CAPTURA));
      // Pergunta sobre o calendário, logo depois da recusa (seção 5.1)
      if (m[1] === "Recusa de pergunta fora do escopo")
        out.push(...figura(path.join(RAIZ, "docs/capturas/11_calendario.png"),
          "Pergunta sobre o calendário acadêmico, respondida com o Calendário 2026 (RN 263/2026)", FONTE_CAPTURA));
      i++; continue;
    }
    if (/^\s*(\d+\.|-) /.test(l)) {
      const numerada = /^\s*\d+\./.test(l);
      const ref = numerada ? novaListaNumerada() : "marcador";
      while (i < linhas.length && /^\s*(\d+\.|-) /.test(linhas[i])) {
        const texto = linhas[i].replace(/^\s*(\d+\.|-) /, "");
        const sub = /^\s{2,}/.test(linhas[i]);
        out.push(new Paragraph({ children: runs(texto), numbering: { reference: ref, level: 0 },
          alignment: AlignmentType.JUSTIFIED, spacing: ESP, indent: sub ? { left: Math.round(2.5 * CM) + 360, hanging: 360 } : undefined }));
        i++;
      }
      continue;
    }
    // parágrafo (com quebras "\" no fim da linha)
    const partes = [l.replace(/\\$/, "")];
    while (l.endsWith("\\") && i + 1 < linhas.length && linhas[i + 1].trim()) { i++; l = linhas[i]; partes.push(l.replace(/\\$/, "")); }
    if (contexto.semRecuo) out.push(new Paragraph({ children: runs(partes.join(" ")), alignment: AlignmentType.JUSTIFIED, spacing: ESP }));
    else out.push(corpo(partes.join(" ")));
    // Figura da integração com o SUAP, depois do parágrafo sobre privacidade (seção 4.8)
    if (partes[0].startsWith("**Privacidade.**")) {
      out.push(...figura(path.join(RAIZ, "docs/capturas/6_suap_demonstracao.png"),
        "Resposta com dados do SUAP no modo de demonstração (aluno fictício)",
        "Captura de tela do sistema, elaborada pelo autor (2026)."));
      for (const [arq, titulo] of FIGURAS_SUAP) out.push(...figura(path.join(RAIZ, arq), titulo, FONTE_CAPTURA));
    }
    // Diagramas de componentes e de classes, depois do parágrafo sobre eles (Modelagem, 4.5)
    if (partes[0].startsWith("**Componentes, módulos e testes.**")) {
      out.push(...figura(path.join(RAIZ, "docs/monografia/figuras/componentes.png"),
        "Diagrama de componentes e implantação"));
      out.push(...figura(path.join(RAIZ, "docs/monografia/figuras/classes.png"),
        "Diagrama de classes dos módulos"));
    }
    // Figura da memória de conversa, depois do primeiro parágrafo da seção 4.10
    if (partes[0].startsWith("Até aqui cada pergunta")) {
      out.push(...figura(path.join(RAIZ, "docs/capturas/10_memoria.png"),
        "Pergunta de seguimento: o assistente mostra como entendeu a pergunta (aluna fictícia)", FONTE_CAPTURA));
    }
    i++;
  }
  return out;
}

// ---------- montagem ----------
const pg = (chave) => (PAGINAS[chave] !== undefined ? String(PAGINAS[chave]) : "00");
// Número da página à direita, com pontilhado (tabulação à direita na margem)
const TAB_PAGINA = { type: TabStopType.RIGHT, position: LARGURA_TEXTO, leader: "dot" };
const linhaLista = (rotulo, chave) => new Paragraph({
  children: [new TextRun({ text: rotulo, font: FONTE, size: 24 }),
    new TextRun({ text: `\t${pg(chave)}`, font: FONTE, size: 24 })],
  tabStops: [TAB_PAGINA], spacing: { line: 360 }, indent: { left: 1400, hanging: 1400, right: 500 },
});

// Capa
const logo = fs.readFileSync(path.join(__dirname, "logo_ifpi.png"));
const capa = [
  new Paragraph({ children: [new ImageRun({ type: "png", data: logo, transformation: { width: 104, height: 83 } })], alignment: AlignmentType.CENTER }),
  centro("INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO PIAUÍ", { bold: true }, { spacing: { line: 240 } }),
  centro("CAMPUS TERESINA CENTRAL", { bold: true }, { spacing: { line: 240 } }),
  centro("CURSO DE TECNOLOGIA EM ANÁLISE E DESENVOLVIMENTO DE SISTEMAS", { bold: true }, { spacing: { line: 240 } }),
  ...vazio(5),
  centro(AUTOR, { bold: true }),
  ...vazio(5),
  centro(TITULO_CAPA, { bold: true }),
  ...vazio(12),
  centro("TERESINA", { bold: true }, { spacing: { line: 240 } }),
  centro(ANO, { bold: true }, { spacing: { line: 240 } }),
];

const notaDireita = (texto) => new Paragraph({ children: runs(texto, { size: 20 }), alignment: AlignmentType.JUSTIFIED,
  indent: { left: 8 * CM }, spacing: { line: 240, after: 120 } });

// Folha de rosto
const rosto = [
  quebra(),
  centro(AUTOR),
  ...vazio(8),
  centro(TITULO, { bold: true }),
  ...vazio(4),
  notaDireita(NOTA),
  notaDireita(`Orientador: ${ORIENTADOR}.`),
  ...vazio(12),
  centro("TERESINA", {}, { spacing: { line: 240 } }),
  centro(ANO, {}, { spacing: { line: 240 } }),
];

// Ficha catalográfica (rascunho; a versão oficial é feita pela biblioteca)
const fichaTexto = [
  "Belarmino, Renato de Paiva.",
  `    Assistente acadêmico do IFPI: geração aumentada por recuperação para responder dúvidas sobre as normas da graduação / Renato de Paiva Belarmino. – Teresina, ${ANO}.`,
  `    ${PAGINAS.total_folhas || "00"} f. : il. color.`,
  "",
  `    Trabalho de Conclusão de Curso (Tecnologia em Análise e Desenvolvimento de Sistemas) – Instituto Federal de Educação, Ciência e Tecnologia do Piauí, Campus Teresina Central, ${ANO}.`,
  `    Orientador: ${ORIENTADOR}.`,
  "",
  "    1. Geração aumentada por recuperação. 2. Modelos de linguagem. 3. Assistente acadêmico. 4. Normas acadêmicas. I. Título.",
];
const ficha = [
  quebra(),
  ...vazio(16),
  centro("Dados Internacionais de Catalogação na Publicação (CIP)", { bold: true, size: 20 }, { spacing: { line: 240, after: 120 } }),
  new Table({
    width: { size: 7.5 * CM * 2, type: WidthType.DXA }, columnWidths: [7.5 * CM * 2], alignment: AlignmentType.CENTER,
    borders: { top: BORDA, bottom: BORDA, left: BORDA, right: BORDA, insideHorizontal: SEM, insideVertical: SEM },
    rows: [new TableRow({ children: [new TableCell({ width: { size: 7.5 * CM * 2, type: WidthType.DXA },
      margins: { top: 120, bottom: 120, left: 200, right: 200 },
      children: [...fichaTexto.map((t) => new Paragraph({ children: [new TextRun({ text: t, font: FONTE, size: 18 })], spacing: { line: 240 } })),
        new Paragraph({ children: [new TextRun({ text: "CDD – _______", font: FONTE, size: 18 })], alignment: AlignmentType.RIGHT, spacing: { before: 120, line: 240 } })] })] })],
  }),
  centro("Ficha catalográfica elaborada pela Biblioteca do IFPI, Campus Teresina Central", { size: 18 }, { spacing: { before: 120, line: 240 } }),
];

// Folha de aprovação
const assinatura = (nome, papel) => [
  ...vazio(1),
  centro("_____________________________________________", {}, { spacing: { line: 240 } }),
  centro(`${nome}${papel ? ` (${papel})` : ""}`, {}, { spacing: { line: 240 } }),
  centro("Instituto Federal do Piauí (IFPI)", {}, { spacing: { line: 240 } }),
];
const aprovacao = [
  quebra(),
  centro(AUTOR),
  ...vazio(4),
  centro(TITULO, { bold: true }),
  ...vazio(2),
  notaDireita(NOTA),
  ...vazio(2),
  new Paragraph({ children: runs("Aprovado em: ____/____/________."), spacing: ESP }),
  ...vazio(1),
  centro("BANCA EXAMINADORA", { bold: true }),
  ...assinatura(ORIENTADOR, "Orientador"),
  ...assinatura("Prof.(ª) ___________________________", ""),
  ...assinatura("Prof.(ª) ___________________________", ""),
];

// Resumo e abstract
function resumo(nome, linhas, rotulo) {
  const textos = linhas.filter((l) => l.trim());
  const palavras = textos.find((t) => t.startsWith(`**${rotulo}`));
  const principal = textos.filter((t) => t !== palavras);
  return [quebra(), tituloSemNumero(nome),
    ...principal.map((t) => new Paragraph({ children: runs(t), alignment: AlignmentType.JUSTIFIED, spacing: { line: 360 } })),
    ...vazio(1),
    new Paragraph({ children: runs(palavras || ""), alignment: AlignmentType.JUSTIFIED, spacing: { line: 360 } })];
}

// Siglas
const SIGLAS = [
  ["ABNT", "Associação Brasileira de Normas Técnicas"], ["ADS", "Análise e Desenvolvimento de Sistemas"],
  ["API", "Application Programming Interface (interface de programação de aplicações)"],
  ["CPU", "Central Processing Unit (unidade central de processamento)"],
  ["GPU", "Graphics Processing Unit (unidade de processamento gráfico)"],
  ["HyDE", "Hypothetical Document Embeddings"], ["IA", "Inteligência artificial"],
  ["IFPI", "Instituto Federal de Educação, Ciência e Tecnologia do Piauí"], ["IRA", "Índice de Rendimento Acadêmico"],
  ["JWT", "JSON Web Token"], ["LGPD", "Lei Geral de Proteção de Dados Pessoais"],
  ["LLM", "Large Language Model (grande modelo de linguagem)"], ["OD", "Organização Didática"],
  ["PDF", "Portable Document Format"], ["PPC", "Projeto Pedagógico de Curso"],
  ["RAG", "Retrieval-Augmented Generation (geração aumentada por recuperação)"], ["RF", "Requisito funcional"],
  ["RN", "Resolução Normativa"], ["RNF", "Requisito não funcional"],
  ["SUAP", "Sistema Unificado de Administração Pública"], ["TCC", "Trabalho de Conclusão de Curso"],
];

// Corpo: capítulos 1 a 6, depois referências e apêndices
const textual = [];
const ordem = Object.keys(secoes);
for (const nome of ordem) {
  if (/^\d+ /.test(nome)) {
    textual.push(tituloCapitulo(limpar(nome)));
    textual.push(...blocos(secoes[nome]));
  }
}
const posTextual = [];
for (const nome of ordem) {
  if (nome === "Referências") {
    posTextual.push(tituloPosTextual("REFERÊNCIAS"));
    for (const l of secoes[nome].filter((x) => x.trim())) {
      posTextual.push(new Paragraph({ children: runs(l), alignment: AlignmentType.LEFT, spacing: { line: 240, after: 240 } }));
    }
  } else if (nome.startsWith("Apêndice")) {
    const t = limpar(nome).replace(" — ", " – ");
    posTextual.push(tituloPosTextual(t));
    posTextual.push(...blocos(secoes[nome]));
  }
}

// Listas e sumário (depois de montar o texto, para saber as figuras e tabelas)
const listaFiguras = [quebra(), tituloSemNumero("LISTA DE ILUSTRAÇÕES"),
  ...figuras.map((f) => linhaLista(`Figura ${f.n} – ${f.titulo}`, `fig${f.n}`))];
const listaTabelas = [quebra(), tituloSemNumero("LISTA DE TABELAS"),
  ...tabelas.map((t) => linhaLista(`Tabela ${t.n} – ${t.titulo}`, `tab${t.n}`))];
const listaSiglas = [quebra(), tituloSemNumero("LISTA DE ABREVIATURAS E SIGLAS"),
  ...SIGLAS.map(([s, d]) => new Paragraph({ children: [new TextRun({ text: s, font: FONTE, size: 24 }),
    new TextRun({ text: `\t${d}`, font: FONTE, size: 24 })], tabStops: [{ type: TabStopType.LEFT, position: 1700 }],
    indent: { left: 1700, hanging: 1700 }, spacing: { line: 360 } }))];
const sumarioParas = [quebra(), tituloSemNumero("SUMÁRIO"),
  ...sumario.map((s, k) => {
    const m = s.texto.match(/^([\d.]+)\s+(.*)$/);
    const num = m ? m[1] : "";
    const rot = m ? m[2] : s.texto;
    return new Paragraph({
      children: [new TextRun({ text: num, font: FONTE, size: 24, bold: s.nivel === 1 || s.nivel === 3 }),
        new TextRun({ text: `\t${rot}`, font: FONTE, size: 24, bold: s.nivel === 1 || s.nivel === 0 || s.nivel === 3 }),
        new TextRun({ text: `\t${pg(`sec${k}`)}`, font: FONTE, size: 24 })],
      tabStops: [{ type: TabStopType.LEFT, position: 1100 }, TAB_PAGINA], indent: { left: 1100, hanging: 1100 }, spacing: { line: 360 },
    });
  })];

const resumoPt = resumo("RESUMO", secoes["Resumo"], "Palavras-chave");
const resumoEn = resumo("ABSTRACT", secoes["Abstract"], "Keywords");

const pagina = { size: { width: 11906, height: 16838 }, margin: { top: 3 * CM, left: 3 * CM, bottom: 2 * CM, right: 2 * CM, header: 2 * CM } };
const cabecalho = new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
  children: [new TextRun({ children: [PageNumber.CURRENT], font: FONTE, size: 20 })] })] });

const doc = new Document({
  creator: "Renato de Paiva Belarmino", title: TITULO, description: "Trabalho de Conclusão de Curso",
  styles: {
    default: { document: { run: { font: FONTE, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 24, bold: true, color: "000000" }, paragraph: { outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 24, color: "000000" }, paragraph: { outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 24, bold: true, color: "000000" }, paragraph: { outlineLevel: 2 } },
    ],
  },
  numbering: { config: numeracoes },
  sections: [
    { properties: { page: pagina }, children: [...capa, ...rosto, ...ficha, ...aprovacao, ...resumoPt, ...resumoEn,
      ...listaFiguras, ...listaTabelas, ...listaSiglas, ...sumarioParas] },
    { properties: { page: { ...pagina, pageNumbers: { start: PAGINAS.inicio_numeracao || 1 } }, type: SectionType.NEXT_PAGE },
      headers: { default: cabecalho }, children: [...textual, ...posTextual] },
  ],
});

// Mapa para a segunda passagem: o que procurar no PDF para achar cada página
const mapa = {
  secoes: sumario.map((s, k) => ({ chave: `sec${k}`, texto: s.texto })),
  figuras: figuras.map((f) => ({ chave: `fig${f.n}`, texto: `Figura ${f.n} – ` })),
  tabelas: tabelas.map((t) => ({ chave: `tab${t.n}`, texto: `Tabela ${t.n} – ` })),
};
fs.writeFileSync(SAIDA.replace(/\.docx$/, ".mapa.json"), JSON.stringify(mapa, null, 1));
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(SAIDA, b); console.log("ok", SAIDA, "figuras", nFig, "tabelas", nTab, "seções", sumario.length); });
