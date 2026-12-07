// Modelos de planilha para baixar (gerados por preparar_exemplos.py em static/exemplos/).
import Modal from './Modal';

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
  { rotulo: 'Ranking dos estados', pedido:
    'Vou apresentar à diretoria como este indicador se distribui pelo país. Faça um mapa por estado ' +
    'somando os valores de cada UF, em tons de azul, com a sigla em cima de cada estado e legenda em ' +
    '5 faixas mostrando quantos estados há em cada uma. Título: "Distribuição por estado".' },
  { rotulo: 'Recorte de um estado', pedido:
    'Preciso de um mapa para um relatório sobre Minas Gerais. Mostre só os municípios de MG, pintados ' +
    'pela coluna de valor da planilha, com as divisas dos municípios e legenda Natural Breaks em 5 classes. ' +
    'No título, deixe claro que é Minas Gerais e qual é o indicador.' },
  { rotulo: 'Contar registros', pedido:
    'Minha planilha tem uma linha por registro (por exemplo, um convênio ou um candidato). Conte quantas ' +
    'linhas há em cada município e mapeie o Brasil com essa contagem. Use escala logarítmica, porque poucos ' +
    'municípios concentram a maioria, e mostre na legenda quantos municípios há em cada faixa.' },
  { rotulo: 'Filtrar e comparar regiões', pedido:
    'Considere só as linhas com valor acima de 1.000. Some os valores por região e faça um mapa com o nome ' +
    'e o valor de cada região na legenda, em tons de verde, com um título que diga que é só acima de 1.000.' },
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
