// Chamadas ao backend Flask. Os nomes dos campos são os mesmos que app.py lê em
// _extrair_params / analisar_csv — não renomear sem mudar o Python junto.

// Configuração inicial do mapa (mesmos padrões da tela antiga)
export const CONFIG_INICIAL = {
  // Dados
  nivel: 'municipio',
  focoUf: '',
  focoRegiao: '',
  colGeo: '',
  colValor: '',
  agregacao: 'sum',
  // Linhas da planilha usadas no mapa: [{coluna, operador, valor | valores}] (vêm do chat)
  filtros: [],
  // Aparência
  tipoViz: 'calorico',
  paleta: 'Blues',
  escalaCor: 'linear',
  catCores: {},
  // Linhas
  showMun: false, espMun: 0.02, corMun: 'black',   // fina: com 5.570 municípios, linha grossa "estoura" o mapa
  showUf: false, espUf: 0.8, corUf: 'black',
  showReg: false, espReg: 1.5, corReg: 'black',
  semDadoHachura: false,   // área sem valor: só o cinza, sem as linhas da hachura
  corSemDado: '#f0f0f0',   // quase branco: área fora da planilha é fundo, não informação
  corHachura: '#999999',
  corFundo: '#ffffff',     // fundo da imagem inteira
  // Legenda
  tipoLegenda: 'Sem legenda',
  orientLeg: 'vertical',
  locLeg: 'lower right',
  ordemLeg: 'decrescente', // faixas de valor: 'decrescente' (maior em cima) | 'crescente'
  kLegenda: 5,
  legLabels: {},
  tituloLegAtivo: true,
  tituloLeg: '',
  legFonte: 'DejaVu Sans',
  legTam: 9,
  bordaLeg: '',            // moldura da legenda: '' = cinza claro padrão | 'none' = sem | cor
  // Título
  tituloAtivo: false,
  tituloTexto: 'Mapa temático do Brasil',
  tituloFonte: 'DejaVu Sans',
  tituloTam: 16,
  negrito: false,
  italico: false,
  sublinhado: false,
  tituloHa: 'center',
  tituloX: 0.5,
  tituloY: 1.02,
  // Disposição livre (editor de layout): { mapa?: [x, y, w, h], legenda?: [x, y, w, h] }
  // em fração do quadro, y de cima. null = posição automática (locLeg)
  layout: null,
  // Nome em cima de cada área (só estado e região): '' | 'sigla' | 'nome' | 'sigla_valor'
  rotulos: '',
  // Saída
  tipoMapa: 'figura',
  tileLayer: 'urbano',
};

function montarFormData(arquivo, aba, c, extras = {}) {
  const fd = new FormData();
  const campos = {
    exportar: 'false',
    palette: c.paleta,
    show_mun: c.showMun, esp_mun: c.espMun, cor_mun: c.corMun,
    show_uf: c.showUf, esp_uf: c.espUf, cor_uf: c.corUf,
    show_reg: c.showReg, esp_reg: c.espReg, cor_reg: c.corReg,
    sem_dado_hachura: c.semDadoHachura,
    cor_sem_dado: c.corSemDado,
    cor_hachura: c.corHachura,
    // mapas antigos de "Meus mapas" não têm estes campos: caem no padrão
    cor_fundo: c.corFundo || '#ffffff',
    borda_leg: c.bordaLeg || '',
    escala_cor: c.escalaCor,
    tipo_viz: c.tipoViz,
    titulo_ativo: c.tituloAtivo,
    titulo_texto: c.tituloTexto || 'Mapa temático do Brasil',
    titulo_fonte: c.tituloFonte,
    titulo_tam: c.tituloTam,
    titulo_negrito: c.negrito,
    titulo_italico: c.italico,
    titulo_sublinhado: c.sublinhado,
    titulo_ha: c.tituloHa,
    titulo_x: c.tituloX,
    titulo_y: c.tituloY,
    filtro_uf: c.focoUf,
    filtro_regiao: c.focoRegiao,
    tipo_legenda: c.tipoLegenda,
    orient_leg: c.orientLeg,
    loc_leg: c.locLeg,
    ordem_leg: c.ordemLeg || 'decrescente',
    k_legenda: c.kLegenda,
    leg_labels: JSON.stringify(c.legLabels),
    titulo_leg_ativo: c.tituloLegAtivo,
    titulo_leg: c.tituloLeg,
    leg_fonte: c.legFonte,
    leg_tam: c.legTam,
    cat_cores: JSON.stringify(c.tipoViz === 'categorico' ? c.catCores : {}),
    arquivo,
    nivel: c.nivel,
    col_geo: c.colGeo,
    col_valor: c.colValor,
    agregacao: c.agregacao,
    filtros: JSON.stringify(c.filtros || []),
    layout: JSON.stringify(c.layout || null),
    rotulos: c.rotulos || '',
    ...extras,
  };
  if (aba) campos.sheet_name = aba;
  for (const [k, v] of Object.entries(campos)) {
    fd.append(k, typeof v === 'boolean' || typeof v === 'number' ? String(v) : v);
  }
  return fd;
}

async function lerJson(r) {
  try { return await r.json(); }
  catch { throw new Error(`o servidor respondeu ${r.status} sem dados`); }
}

export async function analisarArquivo(arquivo, aba) {
  const fd = new FormData();
  fd.append('arquivo', arquivo);
  if (aba) fd.append('sheet_name', aba);
  const r = await fetch('/analisar-csv', { method: 'POST', body: fd });
  return lerJson(r);
}

// Retorna { imagem, avisos } (figura) ou { html } (interativo); { erro } em caso de falha
export async function gerar(arquivo, aba, config) {
  if (config.tipoMapa === 'html') {
    const fd = montarFormData(arquivo, aba, config, { tile_layer: config.tileLayer });
    return lerJson(await fetch('/gerar-mapa-html', { method: 'POST', body: fd }));
  }
  return lerJson(await fetch('/gerar-mapa', { method: 'POST', body: montarFormData(arquivo, aba, config) }));
}

// Editor de layout: { proporcao, mapa: { imagem, caixa }, legenda: { imagem, caixa } | null } ou { erro }
export async function gerarCamadas(arquivo, aba, config) {
  return lerJson(await fetch('/gerar-mapa-camadas', { method: 'POST', body: montarFormData(arquivo, aba, config) }));
}

// Exportação em alta resolução: o servidor devolve o arquivo (png/svg) direto
export async function exportar(arquivo, aba, config, formato) {
  const fd = montarFormData(arquivo, aba, config, { exportar: 'true', formato_export: formato });
  const r = await fetch('/gerar-mapa', { method: 'POST', body: fd });
  if (!r.ok) {
    const j = await lerJson(r);
    throw new Error(j.erro || `erro ${r.status}`);
  }
  baixarBlob(await r.blob(), `mapa_cnm.${formato}`);
}

// ── Chat com IA ──────────────────────────────────────────────────────────────
// A planilha sobe uma vez e o servidor devolve { id, nome }; as mensagens mandam só o id.
export async function enviarPlanilhaChat(arquivo) {
  const fd = new FormData();
  fd.append('arquivo', arquivo);
  return lerJson(await fetch('/chat/planilha', { method: 'POST', body: fd }));
}

// O /chat responde em partes (uma linha JSON por evento): {tipo: 'progresso', texto} enquanto
// o agente trabalha (vai para aoProgresso) e, no fim, {tipo: 'fim', ...} ou {tipo: 'erro', erro}.
// Retorna { texto, mapa: { imagem, avisos, config } | null, aba } ou { erro }
export async function conversar({ mensagens, planilha, config, temMapa }, aoProgresso = () => {}) {
  const r = await fetch('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mensagens, planilha, config, tem_mapa: temMapa }),
  });
  if (!r.ok || !r.body) return lerJson(r);
  const leitor = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let resto = '';
  for (;;) {
    const { value, done } = await leitor.read();
    if (done) break;
    const linhas = (resto + value).split('\n');
    resto = linhas.pop();              // linha incompleta: espera o próximo pedaço
    for (const linha of linhas) {
      if (!linha.trim()) continue;
      const ev = JSON.parse(linha);
      if (ev.tipo === 'progresso') aoProgresso(ev.texto);
      else if (ev.tipo === 'erro') return { erro: ev.erro };
      else if (ev.tipo === 'fim') return ev;
    }
  }
  return { erro: 'Erro desconhecido.' };
}

// Feedback da versão beta: { tipo: 'positivo'|'negativo'|'geral', comentario, pedido, resposta, config, modo }
export async function enviarFeedback(dados) {
  const r = await fetch('/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(dados),
  });
  return lerJson(r);
}

export function baixarBlob(blob, nome) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = nome; a.click();
  URL.revokeObjectURL(url);
}
