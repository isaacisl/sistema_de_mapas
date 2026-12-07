// Editor de layout: o mapa e a legenda viram duas peças num quadro com a proporção da
// imagem final. A pessoa arrasta (move) e puxa o canto (muda o tamanho, sem distorcer).
// "Aplicar" manda as caixas na config (`layout`) e o servidor redesenha o mapa assim:
// é essa imagem que aparece na tela e sai no PNG/SVG.
import { useEffect, useRef, useState } from 'react';
import Modal from './Modal';
import { gerarCamadas } from '../api';

const NOMES = { mapa: 'Mapa', legenda: 'Legenda' };
const MINIMO = 0.06;   // menor largura/altura de uma peça, em fração do quadro

const limitar = (v, min, max) => Math.min(Math.max(v, min), Math.max(min, max));
const arred = cx => cx.map(v => Math.round(v * 10000) / 10000);

// Move a caixa sem deixar sair do quadro
function mover([x, y, w, h], dx, dy) {
  return [limitar(x + dx, 0, 1 - w), limitar(y + dy, 0, 1 - h), w, h];
}

// Muda o tamanho pelo canto de baixo à direita, mantendo a proporção da peça
function redimensionar([x, y, w, h], fator) {
  const f = limitar(fator, Math.max(MINIMO / w, MINIMO / h), Math.min((1 - x) / w, (1 - y) / h));
  return [x, y, w * f, h * f];
}

// alvo = { arquivo, aba, config } do mapa que vai ser editado (null = fechado).
// aoAplicar(layout | null) gera o mapa novo; o editor espera e fecha.
export default function EditorLayout({ alvo, aoFechar, aoAplicar }) {
  const [camadas, setCamadas] = useState(null);
  const [caixas, setCaixas] = useState({});
  const [sel, setSel] = useState(null);
  const [erro, setErro] = useState(null);
  const [aplicando, setAplicando] = useState(false);
  const quadroRef = useRef(null);

  useEffect(() => {
    if (!alvo) return;
    let vivo = true;
    setCamadas(null); setErro(null); setSel(null); setAplicando(false);
    gerarCamadas(alvo.arquivo, alvo.aba, alvo.config)
      .then(d => {
        if (!vivo) return;
        if (d.erro) { setErro(d.erro); return; }
        setCamadas(d);
        setCaixas({ mapa: d.mapa.caixa, ...(d.legenda && { legenda: d.legenda.caixa }) });
      })
      .catch(e => vivo && setErro('Sem conexão com o servidor: ' + e.message));
    return () => { vivo = false; };
  }, [alvo]);

  const pecas = camadas ? ['mapa', 'legenda'].filter(p => camadas[p]) : [];

  function arrastar(e, peca, modo) {
    if (e.button !== 0 || aplicando) return;
    e.preventDefault();
    e.stopPropagation();
    setSel(peca);
    const quadro = quadroRef.current.getBoundingClientRect();
    const inicio = { x: e.clientX, y: e.clientY, caixa: caixas[peca] };
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    const aoMover = ev => {
      const dx = (ev.clientX - inicio.x) / quadro.width;
      const dy = (ev.clientY - inicio.y) / quadro.height;
      const [, , w, h] = inicio.caixa;
      const nova = modo === 'mover'
        ? mover(inicio.caixa, dx, dy)
        : redimensionar(inicio.caixa, ((w + dx) / w + (h + dy) / h) / 2);
      setCaixas(c => ({ ...c, [peca]: nova }));
    };
    const aoSoltar = () => {
      el.removeEventListener('pointermove', aoMover);
      el.removeEventListener('pointerup', aoSoltar);
      el.removeEventListener('pointercancel', aoSoltar);
    };
    el.addEventListener('pointermove', aoMover);
    el.addEventListener('pointerup', aoSoltar);
    el.addEventListener('pointercancel', aoSoltar);
  }

  // Teclado: setas movem (Shift = passo maior); + e − mudam o tamanho
  function teclou(e, peca) {
    const passo = e.shiftKey ? 0.05 : 0.01;
    const setas = { ArrowLeft: [-passo, 0], ArrowRight: [passo, 0], ArrowUp: [0, -passo], ArrowDown: [0, passo] };
    let nova = null;
    if (setas[e.key]) nova = mover(caixas[peca], ...setas[e.key]);
    else if (e.key === '+' || e.key === '=') nova = redimensionar(caixas[peca], 1.05);
    else if (e.key === '-') nova = redimensionar(caixas[peca], 1 / 1.05);
    if (!nova) return;
    e.preventDefault();
    setCaixas(c => ({ ...c, [peca]: nova }));
  }

  async function aplicar(layout) {
    setAplicando(true);
    try {
      await aoAplicar(layout);
    } finally {
      setAplicando(false);
    }
  }

  const layoutAtual = () => Object.fromEntries(pecas.map(p => [p, arred(caixas[p])]));

  return (
    <Modal aberto={!!alvo} aoFechar={aplicando ? () => {} : aoFechar} titulo="Editar layout" icone="bi-aspect-ratio" largura={980}>
      {erro && <p className="editor-erro"><i className="bi bi-exclamation-triangle"></i>{erro}</p>}
      {!erro && !camadas && (
        <div className="editor-carregando"><span className="spinner-border spinner-border-sm"></span>Preparando o mapa para edição…</div>
      )}
      {camadas && (
        <>
          <p className="modal-intro editor-dica">
            Arraste o mapa ou a legenda para mudar de lugar. Puxe o canto <i className="bi bi-arrow-down-right"></i> para mudar o tamanho.
            O quadro é a imagem final.
          </p>
          <div className="editor-palco">
            <div
              className="editor-quadro" ref={quadroRef} style={{ '--proporcao': camadas.proporcao, background: camadas.fundo || '#ffffff' }}
              onPointerDown={() => setSel(null)}
            >
              {pecas.map(p => {
                const [x, y, w, h] = caixas[p];
                return (
                  <div
                    key={p} className={`editor-peca${sel === p ? ' sel' : ''}`} tabIndex={0} role="group"
                    aria-label={`${NOMES[p]}. Setas movem, + e − mudam o tamanho.`}
                    style={{ left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` }}
                    onPointerDown={e => arrastar(e, p, 'mover')}
                    onKeyDown={e => teclou(e, p)} onFocus={() => setSel(p)}
                  >
                    <img src={camadas[p].imagem} alt="" draggable={false} />
                    <span className="editor-nome">{NOMES[p]}</span>
                    <span className="editor-alca" aria-hidden="true" onPointerDown={e => arrastar(e, p, 'redimensionar')}></span>
                  </div>
                );
              })}
            </div>
          </div>
          <div className="editor-rodape">
            <small>A letra da legenda cresce ou diminui junto com ela.</small>
            {alvo?.config.layout && (
              <button type="button" className="btn-sec" disabled={aplicando} onClick={() => aplicar(null)}
                title="Volta à posição automática (legenda no canto escolhido)">
                <i className="bi bi-arrow-counterclockwise"></i>Voltar ao automático
              </button>
            )}
            <button type="button" className="btn-sec" disabled={aplicando} onClick={aoFechar}>Cancelar</button>
            <button type="button" className="btn-pri" disabled={aplicando} onClick={() => aplicar(layoutAtual())}>
              {aplicando
                ? <><span className="spinner-border spinner-border-sm"></span>Aplicando…</>
                : <><i className="bi bi-check-lg"></i>Aplicar</>}
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}
