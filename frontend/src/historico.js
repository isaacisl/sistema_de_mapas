// "Meus mapas": histórico dos mapas gerados, guardado SÓ neste navegador (IndexedDB).
// Usamos IndexedDB e não localStorage porque guardamos também a planilha (para baixar
// PNG/SVG e "Ajustar manualmente" depois), e o localStorage aceita só ~5 MB.
// A mesma planilha usada em vários mapas é guardada uma vez só (loja "arquivos").
import { NOMES_NIVEL } from './dados';

const BANCO = 'cnm-mapas';
const MAX_MAPAS = 30; // passou disso, apaga os mais antigos

function abrir() {
  return new Promise((ok, erro) => {
    const req = indexedDB.open(BANCO, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      db.createObjectStore('mapas', { keyPath: 'id' });
      db.createObjectStore('arquivos', { keyPath: 'chave' });
    };
    req.onsuccess = () => ok(req.result);
    req.onerror = () => erro(req.error);
  });
}

function pedido(req) {
  return new Promise((ok, erro) => { req.onsuccess = () => ok(req.result); req.onerror = () => erro(req.error); });
}

async function transacao(lojas, modo, fn) {
  const db = await abrir();
  try {
    const tx = db.transaction(lojas, modo);
    const resultado = await fn(...lojas.map(l => tx.objectStore(l)));
    await new Promise((ok, erro) => { tx.oncomplete = ok; tx.onerror = () => erro(tx.error); tx.onabort = () => erro(tx.error); });
    return resultado;
  } finally {
    db.close();
  }
}

const chaveDoArquivo = f => `${f.name}|${f.size}|${f.lastModified}`;

export function tituloDoMapa(c) {
  if (c.tituloAtivo && c.tituloTexto) return c.tituloTexto;
  const recorte = c.focoUf || c.focoRegiao;
  return `${c.colValor || 'Registros'} por ${NOMES_NIVEL[c.nivel] || c.nivel}${recorte ? ' — ' + recorte : ''}`;
}

// mapa: { imagem, avisos, config, aba, arquivo: File, origem: 'chat'|'manual', pedido? }
export async function salvarMapa(mapa) {
  const chave = chaveDoArquivo(mapa.arquivo);
  const registro = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    data: Date.now(),
    titulo: tituloDoMapa(mapa.config),
    imagem: mapa.imagem,
    avisos: mapa.avisos || null,
    config: mapa.config,
    aba: mapa.aba || null,
    origem: mapa.origem,
    pedido: mapa.pedido || '',
    arquivoNome: mapa.arquivo.name,
    arquivoChave: chave,
  };
  await transacao(['mapas', 'arquivos'], 'readwrite', async (mapas, arquivos) => {
    mapas.put(registro);
    if (!(await pedido(arquivos.get(chave)))) {
      arquivos.put({ chave, nome: mapa.arquivo.name, tipo: mapa.arquivo.type, dados: mapa.arquivo });
    }
  });
  await limpar();
  return registro;
}

export async function listarMapas() {
  const todos = await transacao(['mapas'], 'readonly', mapas => pedido(mapas.getAll()));
  return todos.sort((a, b) => b.data - a.data);
}

export async function obterArquivo(chave) {
  const r = await transacao(['arquivos'], 'readonly', arquivos => pedido(arquivos.get(chave)));
  if (!r) return null;
  return new File([r.dados], r.nome, { type: r.tipo });
}

export async function excluirMapa(id) {
  await transacao(['mapas'], 'readwrite', mapas => { mapas.delete(id); });
  await limpar();
}

// Mantém no máximo MAX_MAPAS e apaga planilhas que nenhum mapa usa mais
async function limpar() {
  await transacao(['mapas', 'arquivos'], 'readwrite', async (mapas, arquivos) => {
    const todos = (await pedido(mapas.getAll())).sort((a, b) => b.data - a.data);
    const ficam = todos.slice(0, MAX_MAPAS);
    todos.slice(MAX_MAPAS).forEach(m => mapas.delete(m.id));
    const usadas = new Set(ficam.map(m => m.arquivoChave));
    for (const chave of await pedido(arquivos.getAllKeys())) {
      if (!usadas.has(chave)) arquivos.delete(chave);
    }
  });
}
