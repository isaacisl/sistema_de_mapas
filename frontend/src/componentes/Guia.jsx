// "Tutorial" da navegação: galeria dos tipos de mapa que o sistema faz. Cada item tem uma
// imagem de exemplo (static/guia/<id>.webp, gerada por preparar_guia.py com a mesma config),
// quando usar e o pedido que o botão "Experimentar" leva ao chat com a planilha de exemplo.

const GUIA = [
  {
    grupo: 'Escolha o nível do mapa',
    itens: [
      {
        id: 'calor-municipios', titulo: 'Mapa de calor por município',
        texto: 'Pinta cada um dos 5.570 municípios conforme o valor. Bom para ver onde o indicador se concentra no país.',
        planilha: 'exemplo_municipios.csv',
        pedido: 'Faça um mapa de calor do Brasil com todos os municípios pela coluna valor_exemplo, em tons de amarelo a vermelho, com as divisas dos estados e legenda em 5 faixas mostrando quantos municípios há em cada uma.',
      },
      {
        id: 'estados-siglas', titulo: 'Mapa por estado',
        texto: 'Uma cor por estado, com a sigla em cima. Use quando os dados já vêm somados por UF ou para comparar os 27 estados.',
        planilha: 'exemplo_estados.csv',
        pedido: 'Pinte os estados pela coluna valor_exemplo em tons de azul, com a sigla de cada estado e legenda em 5 faixas mostrando quantos estados há em cada uma.',
      },
      {
        id: 'regioes', titulo: 'Mapa por região',
        texto: 'As 5 regiões do Brasil, com o nome de cada uma e a legenda listando os valores do maior para o menor.',
        planilha: 'exemplo_regioes.csv',
        pedido: 'Pinte as regiões pela coluna valor_exemplo em tons de verde, com o nome de cada região no mapa e legenda com o nome e o valor de cada uma.',
      },
    ],
  },
  {
    grupo: 'Escolha como colorir',
    itens: [
      {
        id: 'categorias', titulo: 'Categorias',
        texto: 'Para colunas de texto (Baixo/Médio/Alto, partido, situação). Cada categoria ganha uma cor, e você pode escolher qual.',
        planilha: 'exemplo_estados.csv',
        pedido: 'Faça um mapa categórico dos estados pela coluna faixa_exemplo: Baixo em verde, Médio em amarelo e Alto em vermelho, com a sigla de cada estado, as divisas das regiões e legenda com quantos estados há em cada categoria.',
      },
      {
        id: 'contagem', titulo: 'Contar linhas',
        texto: 'Quando a planilha tem uma linha por registro, o mapa mostra quantas linhas há em cada área. Aqui: quantos municípios cada estado tem.',
        planilha: 'exemplo_municipios.csv',
        pedido: 'Conte quantas linhas há em cada estado, pela coluna uf, e pinte os estados em tons de azul-esverdeado, com a sigla e o número de cada estado no mapa.',
      },
    ],
  },
  {
    grupo: 'Recorte o que aparece',
    itens: [
      {
        id: 'recorte-estado', titulo: 'Só um estado',
        texto: 'Mostra só os municípios de uma UF, com as divisas entre eles. Ideal para relatórios estaduais.',
        planilha: 'exemplo_municipios.csv',
        pedido: 'Mostre só os municípios de Minas Gerais pela coluna valor_exemplo, em tons de roxo, com as divisas dos municípios e legenda Natural Breaks em 5 classes.',
      },
      {
        id: 'recorte-regiao', titulo: 'Só uma região',
        texto: 'Aproxima o mapa de uma região. Com poucas áreas, a legenda pode listar o nome e o valor de cada uma.',
        planilha: 'exemplo_estados.csv',
        pedido: 'Mostre só os estados do Nordeste pela coluna valor_exemplo, em tons de laranja, com a sigla de cada estado e legenda com o nome e o valor de cada um.',
      },
      {
        id: 'filtro-linhas', titulo: 'Filtrar linhas da planilha',
        texto: 'Usa só as linhas que passam numa condição (valor acima de X, um ano, um cargo). O resto fica cinza, sem dado.',
        planilha: 'exemplo_municipios.csv',
        pedido: 'Use só os municípios com valor_exemplo acima de 5.000 e pinte-os em tons de vermelho, com as divisas dos estados e legenda em 5 faixas.',
      },
    ],
  },
];

export default function Guia({ ativo, aoExperimentar }) {
  return (
    <main id="guia" hidden={!ativo}>
      <div className="mm-coluna">
        <div className="mm-cabecalho">
          <h1>Tutorial</h1>
          <p>Os tipos de mapa que o sistema faz, com um exemplo de cada. Clique em
            Experimentar para abrir o chat com a planilha de exemplo e o pedido prontos; depois é
            só enviar. Tudo aqui também dá para fazer no modo manual.</p>
        </div>

        {GUIA.map(g => (
          <section key={g.grupo} className="guia-grupo" aria-labelledby={`guia-${g.itens[0].id}`}>
            <h2 id={`guia-${g.itens[0].id}`}>{g.grupo}</h2>
            <ul className="mm-grade">
              {g.itens.map(it => (
                <li key={it.id} className="mm-cartao guia-cartao">
                  <img src={`/static/guia/${it.id}.webp`} alt={`Exemplo: ${it.titulo}`} loading="lazy" />
                  <div className="mm-info">
                    <b>{it.titulo}</b>
                    <span>{it.texto}</span>
                  </div>
                  <div className="mm-acoes">
                    <button type="button" className="guia-experimentar" title={it.pedido}
                      onClick={() => aoExperimentar(it.planilha, it.pedido)}>
                      <i className="bi bi-stars" aria-hidden="true"></i>Experimentar
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </main>
  );
}
