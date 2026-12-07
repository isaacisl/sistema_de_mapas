// Modelos de planilha para ver e baixar (gerados por preparar_exemplos.py em static/exemplos/).
import { useEffect, useState } from 'react';

// Também usada nos cartões da tela inicial do chat (Chat.jsx): `resumo` é o texto curto do
// cartão, `pedido` é o pedido que o "Testar no chat" deixa pronto na caixa de mensagem e
// `sugestoes` são os pedidos clicáveis que aparecem com essa planilha anexada: o botão mostra
// `rotulo` e o clique põe `pedido` (detalhado, com contexto) na caixa. Os pedidos usam as
// colunas reais do CSV: mudou o CSV em preparar_exemplos.py, confira aqui.
export const PLANILHAS = [
  {
    arquivo: 'exemplo_municipios.csv', icone: 'bi-buildings', titulo: 'Municípios',
    desc: 'Uma linha por município, identificado pelo código IBGE de 7 dígitos. Traz os 5.570 municípios do Brasil.',
    resumo: 'Os 5.570 municípios, pelo código IBGE',
    pedido: 'Faça um mapa dos municípios pela coluna valor_exemplo',
    sugestoes: [
      { rotulo: 'Recorte de Minas Gerais', pedido:
        'Preciso de um mapa para um relatório sobre Minas Gerais. Mostre só os municípios de MG, ' +
        'pintados pela coluna valor_exemplo em tons de azul, com as divisas dos municípios e legenda ' +
        'Natural Breaks em 5 classes. Título: "Minas Gerais: valor por município".' },
      { rotulo: 'Panorama do Brasil', pedido:
        'Quero ver como o valor_exemplo se distribui pelos 5.570 municípios do país. Faça um mapa do ' +
        'Brasil inteiro em tons de amarelo a vermelho, com as divisas dos estados por cima para dar ' +
        'referência, e legenda em 5 faixas mostrando quantos municípios há em cada uma.' },
      { rotulo: 'Só os maiores valores', pedido:
        'Quero destacar onde estão os municípios com valores altos. Use só as linhas com valor_exemplo ' +
        'acima de 5.000 e pinte esses municípios em tons de vermelho, com as divisas dos estados. ' +
        'No título, deixe claro que o mapa mostra só valores acima de 5.000.' },
      { rotulo: 'Mapa por categoria', pedido:
        'A coluna faixa_exemplo classifica cada município em Baixo, Médio ou Alto. Faça um mapa ' +
        'categórico com essa coluna: Baixo em verde, Médio em amarelo e Alto em vermelho, com as ' +
        'divisas dos estados e legenda mostrando quantos municípios há em cada categoria.' },
    ],
  },
  {
    arquivo: 'exemplo_estados.csv', icone: 'bi-map', titulo: 'Estados',
    desc: 'Uma linha por estado, identificado pela sigla (SP, BA, RS…).',
    resumo: 'Os 27 estados, pela sigla',
    pedido: 'Faça um mapa dos estados pela coluna faixa_exemplo',
    sugestoes: [
      { rotulo: 'Ranking dos estados', pedido:
        'Vou apresentar à diretoria como o valor_exemplo se distribui pelos estados. Pinte os estados ' +
        'por essa coluna em tons de azul, com a sigla e o valor em cima de cada um e legenda com o nome ' +
        'e o valor de cada estado, do maior para o menor. Título: "Valor por estado".' },
      { rotulo: 'Recorte do Nordeste', pedido:
        'Preciso de um mapa só do Nordeste para um relatório regional. Mostre os 9 estados da região ' +
        'pintados pelo valor_exemplo em tons de laranja, com o nome e o valor de cada estado na legenda. ' +
        'Título: "Nordeste: valor por estado".' },
      { rotulo: 'Estados por categoria', pedido:
        'A coluna faixa_exemplo classifica cada estado em Baixo, Médio ou Alto. Faça um mapa categórico ' +
        'com essa coluna: Baixo em verde, Médio em amarelo e Alto em vermelho, com as divisas das regiões ' +
        'e a sigla em cima de cada estado.' },
      { rotulo: 'Faixas de valor', pedido:
        'Quero agrupar os estados em faixas para comparar. Pinte pelo valor_exemplo em tons de roxo, com ' +
        'legenda em 4 faixas mostrando o intervalo de valores e quantos estados há em cada uma, e as ' +
        'divisas das regiões por cima.' },
    ],
  },
  {
    arquivo: 'exemplo_regioes.csv', icone: 'bi-globe-americas', titulo: 'Regiões',
    desc: 'Uma linha por região: Norte, Nordeste, Centro-Oeste, Sudeste e Sul.',
    resumo: 'As 5 regiões, pelo nome',
    pedido: 'Faça um mapa das regiões pela coluna valor_exemplo',
    sugestoes: [
      { rotulo: 'Comparar regiões', pedido:
        'Vou mostrar numa apresentação qual região concentra mais. Pinte as regiões pelo valor_exemplo ' +
        'em tons de verde, com o nome de cada uma no mapa e legenda com o nome e o valor de cada região, ' +
        'do maior para o menor. Título: "Valor por região".' },
      { rotulo: 'Com divisas dos estados', pedido:
        'Quero ver as regiões sem perder a referência dos estados. Pinte as regiões pelo valor_exemplo em ' +
        'tons de azul, desenhe as divisas dos estados por cima e escreva o nome de cada região no mapa.' },
      { rotulo: 'Escala contínua', pedido:
        'Quero uma leitura rápida do menor para o maior. Pinte as regiões pelo valor_exemplo de amarelo a ' +
        'vermelho, com legenda em barra contínua e o título "Valor por região, do menor ao maior".' },
    ],
  },
];

// Sugestões sem planilha ou com a planilha do próprio usuário: não citam colunas pelo nome.
// `rotulo` é o texto do botão; `pedido` é o que vai para a caixa de mensagem.
export const SUGESTOES_GERAIS = [
  { rotulo: 'Mapa de calor do Brasil', pedido:
    'Faça um mapa de calor do Brasil com todos os municípios, em tons de amarelo a vermelho, com as ' +
    'divisas dos estados por cima e legenda em 5 faixas mostrando quantos municípios há em cada uma.' },
  { rotulo: 'Estados em tons de azul', pedido:
    'Faça um mapa por estado em tons de azul, com a sigla de cada estado e legenda em 5 faixas.' },
  { rotulo: 'Só o Nordeste', pedido:
    'Mostre só os estados do Nordeste, com o nome e o valor de cada um na legenda.' },
  { rotulo: 'Municípios de São Paulo', pedido:
    'Mostre só os municípios de São Paulo em tons de verde, com as divisas dos municípios.' },
  { rotulo: 'Contar por município', pedido:
    'Conte quantas linhas da planilha há em cada município e mostre no mapa do Brasil.' },
];

// A prévia mostra só algumas linhas, para dar ideia do formato
const LIMITE_PREVIA = 8;

// Os CSVs de exemplo são simples (separador ";", sem aspas), então basta quebrar por linha
function lerCsv(texto) {
  const linhas = texto.replace(/^﻿/, '').split(/\r?\n/).filter(l => l.trim());
  const sep = linhas[0].includes(';') ? ';' : ',';
  return { colunas: linhas[0].split(sep), linhas: linhas.slice(1).map(l => l.split(sep)) };
}

// Página "Planilhas de exemplo": escolhe o modelo, vê a tabela e baixa o CSV
export default function PlanilhasExemplo({ ativo }) {
  const [atual, setAtual] = useState(PLANILHAS[0].arquivo);
  const [dados, setDados] = useState({});   // arquivo → { colunas, linhas } | { erro }
  const p = PLANILHAS.find(x => x.arquivo === atual);
  const d = dados[atual];

  useEffect(() => {
    if (!ativo || dados[atual]) return;
    fetch(`/static/exemplos/${atual}`)
      .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.text(); })
      .then(t => setDados(x => ({ ...x, [atual]: lerCsv(t) })))
      .catch(e => setDados(x => ({ ...x, [atual]: { erro: e.message } })));
  }, [ativo, atual, dados]);

  return (
    <main id="exemplos" hidden={!ativo}>
      <div className="mm-coluna">
        <div className="mm-cabecalho">
          <h1>Planilhas de exemplo</h1>
          <p>Veja como cada modelo é organizado e, se quiser, baixe para trocar os valores pelos
            seus dados. Os códigos e nomes são reais; as colunas terminadas
            em <i>_exemplo</i> têm valores fictícios.</p>
        </div>

        <div className="ex-abas" role="tablist" aria-label="Modelos de planilha">
          {PLANILHAS.map(x => (
            <button key={x.arquivo} type="button" role="tab" aria-selected={x.arquivo === atual}
              className={x.arquivo === atual ? 'ativo' : ''} onClick={() => setAtual(x.arquivo)}>
              <i className={`bi ${x.icone}`} aria-hidden="true"></i>
              <span><b>{x.titulo}</b><small>{x.resumo}</small></span>
            </button>
          ))}
        </div>

        <div className="ex-corpo" role="tabpanel">
          <div className="ex-tabela">
            {!d && <div className="ex-aviso"><span className="spinner-border spinner-border-sm"></span>Carregando a planilha…</div>}
            {d?.erro && <div className="ex-aviso">Não foi possível abrir a planilha ({d.erro}).</div>}
            {d?.colunas && (
              <div className="ex-rolagem">
                <table>
                  <thead>
                    <tr><th className="ex-num" aria-label="Linha"></th>{d.colunas.map(c => <th key={c}>{c}</th>)}</tr>
                  </thead>
                  <tbody>
                    {d.linhas.slice(0, LIMITE_PREVIA).map((l, i) => (
                      <tr key={i}><td className="ex-num">{i + 2}</td>{l.map((v, j) => <td key={j}>{v}</td>)}</tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {d?.linhas?.length > LIMITE_PREVIA && (
              <p className="ex-rodape">Mostrando as primeiras {LIMITE_PREVIA} de {d.linhas.length.toLocaleString('pt-BR')} linhas.
                Baixe o arquivo para ver todas.</p>
            )}
          </div>

          <aside className="ex-lado">
            <h2>{p.titulo}</h2>
            <p>{p.desc}</p>
            {d?.colunas && (
              <dl>
                <div><dt>Linhas</dt><dd>{d.linhas.length.toLocaleString('pt-BR')}</dd></div>
                <div><dt>Colunas</dt><dd>{d.colunas.length}</dd></div>
              </dl>
            )}
            <a href={`/static/exemplos/${p.arquivo}`} download className="btn-pri ex-baixar">
              <i className="bi bi-download" aria-hidden="true"></i>Baixar CSV
            </a>
            <small className="ex-arquivo">{p.arquivo}</small>
          </aside>
        </div>
      </div>
    </main>
  );
}
