// Modelos de planilha para baixar (gerados por preparar_exemplos.py em static/exemplos/).
import Modal from './Modal';

// Também usada nos cartões da tela inicial do chat (Chat.jsx): `resumo` é o texto curto do
// cartão e `pedido` é o pedido que o "Testar no chat" deixa pronto na caixa de mensagem.
export const PLANILHAS = [
  {
    arquivo: 'exemplo_municipios.csv', icone: 'bi-buildings', titulo: 'Municípios',
    desc: 'Uma linha por município, identificado pelo código IBGE de 7 dígitos. Traz os 5.570 municípios do Brasil.',
    resumo: 'Os 5.570 municípios, pelo código IBGE',
    pedido: 'Faça um mapa dos municípios pela coluna valor_exemplo',
  },
  {
    arquivo: 'exemplo_estados.csv', icone: 'bi-map', titulo: 'Estados',
    desc: 'Uma linha por estado, identificado pela sigla (SP, BA, RS…).',
    resumo: 'Os 27 estados, pela sigla',
    pedido: 'Faça um mapa dos estados pela coluna faixa_exemplo',
  },
  {
    arquivo: 'exemplo_regioes.csv', icone: 'bi-globe-americas', titulo: 'Regiões',
    desc: 'Uma linha por região: Norte, Nordeste, Centro-Oeste, Sudeste e Sul.',
    resumo: 'As 5 regiões, pelo nome',
    pedido: 'Faça um mapa das regiões pela coluna valor_exemplo',
  },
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
