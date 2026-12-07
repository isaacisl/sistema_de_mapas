// Feedback da versão beta. Duas portas de entrada:
// - 👍/👎 em cada mapa do chat (BotoesAvaliacao); o 👎 abre o modal para dizer o que errou;
// - "Enviar feedback" na sidebar (comentário geral).
// Vai para POST /feedback, que grava em feedback/feedback.jsonl no servidor.
import { useEffect, useState } from 'react';
import { enviarFeedback } from '../api';
import Modal from './Modal';

// contexto: { tipo: 'negativo' | 'geral', pedido, resposta, config, modo }
export function ModalFeedback({ contexto, aoFechar, toast }) {
  const [comentario, setComentario] = useState('');
  const [enviando, setEnviando] = useState(false);
  useEffect(() => { setComentario(''); }, [contexto]);

  const geral = contexto?.tipo === 'geral';

  async function enviar(e) {
    e.preventDefault();
    if (geral && !comentario.trim()) return;
    setEnviando(true);
    try {
      const d = await enviarFeedback({ ...contexto, comentario });
      if (d.erro) { toast(d.erro, 'err'); return; }
      toast('Feedback enviado. Obrigado!', 'ok');
      aoFechar();
    } catch (err) {
      toast('Não foi possível enviar: ' + err.message, 'err');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <Modal aberto={!!contexto} aoFechar={aoFechar} icone="bi-chat-square-text"
      titulo={geral ? 'Enviar feedback' : 'O que ficou errado no mapa?'}>
      <form onSubmit={enviar} className="form-feedback">
        <p className="modal-intro">
          {geral
            ? 'Esta é uma versão de testes. Conte o que funcionou, o que atrapalhou ou o que faltou.'
            : 'Conte o que você esperava ver. O seu pedido e a configuração do mapa vão junto; a planilha não.'}
        </p>
        <textarea
          className="form-control" rows={5} value={comentario} onChange={e => setComentario(e.target.value)}
          placeholder={geral ? 'Escreva aqui…' : 'Ex.: pedi só o Nordeste e veio o Brasil todo'}
          maxLength={2000} autoFocus aria-label="Comentário"
        />
        <div className="form-feedback-acoes">
          <button type="button" className="btn-sec" onClick={aoFechar}>Cancelar</button>
          <button type="submit" className="btn-pri" disabled={enviando || (geral && !comentario.trim())}>
            {enviando ? <><span className="spinner-border spinner-border-sm me-2"></span>Enviando…</> : 'Enviar feedback'}
          </button>
        </div>
      </form>
    </Modal>
  );
}

// 👍 envia na hora; 👎 abre o modal (aoNegativo) para a pessoa explicar
export function BotoesAvaliacao({ contexto, aoNegativo, toast }) {
  const [avaliado, setAvaliado] = useState(null);

  async function positivo() {
    setAvaliado('positivo');
    try { await enviarFeedback({ ...contexto, tipo: 'positivo' }); toast('Obrigado pela avaliação!', 'ok'); }
    catch { setAvaliado(null); toast('Não foi possível enviar a avaliação.', 'err'); }
  }

  return (
    <span className="avaliacao" role="group" aria-label="Avaliar este mapa">
      <button type="button" className={avaliado === 'positivo' ? 'marcado' : ''} disabled={!!avaliado}
        onClick={positivo} title="O mapa ficou bom" aria-label="O mapa ficou bom">
        <i className={`bi ${avaliado === 'positivo' ? 'bi-hand-thumbs-up-fill' : 'bi-hand-thumbs-up'}`}></i>
      </button>
      {/* Não trava ao clicar: se a pessoa cancelar o modal, pode tentar de novo */}
      <button type="button" disabled={!!avaliado}
        onClick={() => aoNegativo({ ...contexto, tipo: 'negativo' })}
        title="O mapa ficou errado" aria-label="O mapa ficou errado">
        <i className="bi bi-hand-thumbs-down"></i>
      </button>
    </span>
  );
}
