// Modelos de planilha para baixar (gerados por preparar_exemplos.py em static/exemplos/).
import Modal from './Modal';

// Também usada nos cartões da tela inicial do chat (Chat.jsx): `resumo` é o texto curto do
// cartão, `pedido` é o pedido que o "Testar no chat" deixa pronto na caixa de mensagem e
// `sugestoes` são os pedidos clicáveis que aparecem com essa planilha anexada (usam as
// colunas reais do CSV: mudou o CSV em preparar_exemplos.py, confira aqui).
export const PLANILHAS = [
  {
    arquivo: 'exemplo_municipios.csv', icone: 'bi-buildings', titulo: 'Municípios',
    desc: 'Uma linha por município, identificado pelo código IBGE de 7 dígitos. Traz os 5.570 municípios do Brasil.',
    resumo: 'Os 5.570 municípios, pelo código IBGE',
    pedido: 'Faça um mapa dos municípios pela coluna valor_exemplo',
    sugestoes: [
      'Mostre só os municípios de Minas Gerais pela coluna valor_exemplo',
      'Legenda em 5 faixas, com quantos municípios há em cada uma',
      'Só os municípios com valor_exemplo acima de 5.000',
      'Pinte pela faixa_exemplo e mostre as divisas dos estados',
    ],
  },
  {
    arquivo: 'exemplo_estados.csv', icone: 'bi-map', titulo: 'Estados',
    desc: 'Uma linha por estado, identificado pela sigla (SP, BA, RS…).',
    resumo: 'Os 27 estados, pela sigla',
    pedido: 'Faça um mapa dos estados pela coluna faixa_exemplo',
    sugestoes: [
      'Pinte os estados pela coluna valor_exemplo, com a sigla de cada um',
      'Só o Nordeste, com o nome e o valor de cada estado na legenda',
      'Legenda em 5 faixas, com quantos estados há em cada uma',
      'Pinte pela faixa_exemplo e mostre as divisas das regiões',
    ],
  },
  {
    arquivo: 'exemplo_regioes.csv', icone: 'bi-globe-americas', titulo: 'Regiões',
    desc: 'Uma linha por região: Norte, Nordeste, Centro-Oeste, Sudeste e Sul.',
    resumo: 'As 5 regiões, pelo nome',
    pedido: 'Faça um mapa das regiões pela coluna valor_exemplo',
    sugestoes: [
      'Pinte as regiões pela coluna valor_exemplo, com o nome de cada uma',
      'Legenda com o nome e o valor de cada região',
      'Regiões em tons de verde, com o título "Valor por região"',
      'Legenda em barra contínua, do menor para o maior valor',
    ],
  },
];

// Sugestões sem planilha ou com a planilha do próprio usuário: não citam colunas
export const SUGESTOES_GERAIS = [
  'Pinte os estados pelo valor, com a sigla de cada um',
  'Legenda em 5 faixas, com quantos municípios há em cada uma',
  'Mostre só os municípios de Minas Gerais',
  'Só as linhas com valor acima de 1.000',
];

export default function PlanilhasExemplo({ aberto, aoFechar }) {
  return (
    <Modal aberto={aberto} aoFechar={aoFechar} titulo="Planilhas de exemplo" icone="bi-file-earmark-spreadsheet" largura={520}>
      <p className="modal-intro">
        Baixe um modelo, troque os valores pelos seus dados e envie no chat ou no modo manual.
        Os códigos e nomes são reais; as colunas terminadas em <i>_exemplo</i> têm valores fictícios.
      </p>
      <ul className="lista-exemplos">
        {PLANILHAS.map(p => (
          <li key={p.arquivo}>
            <i className={`bi ${p.icone}`}></i>
            <div>
              <b>{p.titulo}</b>
              <span>{p.desc}</span>
            </div>
            <a href={`/static/exemplos/${p.arquivo}`} download className="btn-baixar-exemplo">
              <i className="bi bi-download"></i>Baixar CSV
            </a>
          </li>
        ))}
      </ul>
    </Modal>
  );
}
