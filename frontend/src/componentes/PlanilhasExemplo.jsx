// Modelos de planilha para baixar (gerados por preparar_exemplos.py em static/exemplos/).
import Modal from './Modal';

const PLANILHAS = [
  {
    arquivo: 'exemplo_municipios.csv', icone: 'bi-buildings', titulo: 'Municípios',
    desc: 'Uma linha por município, identificado pelo código IBGE de 7 dígitos. Traz as 27 capitais.',
  },
  {
    arquivo: 'exemplo_estados.csv', icone: 'bi-map', titulo: 'Estados',
    desc: 'Uma linha por estado, identificado pela sigla (SP, BA, RS…).',
  },
  {
    arquivo: 'exemplo_regioes.csv', icone: 'bi-globe-americas', titulo: 'Regiões',
    desc: 'Uma linha por região: Norte, Nordeste, Centro-Oeste, Sudeste e Sul.',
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
