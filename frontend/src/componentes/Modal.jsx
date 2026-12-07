// Modal simples no mesmo visual dos modais de ajuda (cabeçalho azul, caixa branca).
// Fecha no X, no Esc e clicando fora.
import { useEffect, useRef } from 'react';

export default function Modal({ aberto, titulo, icone, aoFechar, largura = 500, children }) {
  const fecharRef = useRef(null);

  useEffect(() => {
    if (!aberto) return;
    fecharRef.current?.focus();
    const esc = e => { if (e.key === 'Escape') aoFechar(); };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [aberto, aoFechar]);

  if (!aberto) return null;
  return (
    <div className="modal-cnm" role="dialog" aria-modal="true" aria-label={titulo}
      onClick={e => { if (e.target === e.currentTarget) aoFechar(); }}>
      <div className="csv-mbox" style={{ maxWidth: largura }}>
        <div className="csv-mhd">
          <h6>{icone && <i className={`bi ${icone} me-2`}></i>}{titulo}</h6>
          <button ref={fecharRef} type="button" className="csv-mclose" aria-label="Fechar" onClick={aoFechar}>
            <i className="bi bi-x-lg"></i>
          </button>
        </div>
        <div className="csv-mbody">{children}</div>
      </div>
    </div>
  );
}
