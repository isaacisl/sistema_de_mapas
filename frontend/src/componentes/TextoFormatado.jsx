// Formata o texto da IA (markdown simples): parágrafos, listas, **negrito**, *itálico*, `código`
// e ### títulos. Monta elementos React (nada de innerHTML): o texto nunca vira HTML.

// **negrito** | *itálico* ou _itálico_ | `código`
const INLINE = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|_[^_\s][^_]*_|`[^`]+`)/g;

function inline(texto) {
  return texto.split(INLINE).map((parte, i) => {
    if (/^\*\*[^*]+\*\*$/.test(parte)) return <strong key={i}>{parte.slice(2, -2)}</strong>;
    if (/^`[^`]+`$/.test(parte)) return <code key={i}>{parte.slice(1, -1)}</code>;
    if (/^(\*[^*]+\*|_[^_]+_)$/.test(parte)) return <em key={i}>{parte.slice(1, -1)}</em>;
    return parte;
  });
}

const ITEM_LISTA = /^\s*[-*•]\s+/;
const ITEM_NUMERO = /^\s*\d+[.)]\s+/;

export default function TextoFormatado({ texto }) {
  const linhas = (texto || '').replace(/\r/g, '').split('\n');
  const blocos = [];
  let i = 0;
  while (i < linhas.length) {
    const linha = linhas[i];
    if (!linha.trim()) { i++; continue; }

    // Lista com marcador ou numerada: junta as linhas seguidas do mesmo tipo
    const tipo = ITEM_LISTA.test(linha) ? 'ul' : ITEM_NUMERO.test(linha) ? 'ol' : null;
    if (tipo) {
      const marcador = tipo === 'ul' ? ITEM_LISTA : ITEM_NUMERO;
      const itens = [];
      while (i < linhas.length && marcador.test(linhas[i])) {
        itens.push(linhas[i].replace(marcador, ''));
        i++;
      }
      const Lista = tipo;
      blocos.push(<Lista key={blocos.length}>{itens.map((t, j) => <li key={j}>{inline(t)}</li>)}</Lista>);
      continue;
    }

    const titulo = linha.match(/^\s*#{1,6}\s+(.*)$/);
    if (titulo) {
      blocos.push(<p key={blocos.length} className="tf-titulo"><strong>{inline(titulo[1])}</strong></p>);
      i++;
      continue;
    }

    // Parágrafo: linhas seguidas até uma linha vazia, lista ou título
    const par = [];
    while (i < linhas.length && linhas[i].trim() && !ITEM_LISTA.test(linhas[i])
           && !ITEM_NUMERO.test(linhas[i]) && !/^\s*#{1,6}\s/.test(linhas[i])) {
      par.push(linhas[i]);
      i++;
    }
    blocos.push(
      <p key={blocos.length}>
        {par.map((l, j) => <span key={j}>{j > 0 && <br />}{inline(l)}</span>)}
      </p>
    );
  }
  return <div className="texto-formatado">{blocos}</div>;
}
