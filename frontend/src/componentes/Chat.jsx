// Chat com o agente de IA: o usuário anexa a planilha, descreve o mapa e o agente
// (agente.py, no Flask) devolve texto + mapa. O mapa vem com a mesma config do modo
// manual, então dá para baixar PNG/SVG e abrir em "Ajustar manualmente".
import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react';
import { CONFIG_INICIAL, conversar, enviarPlanilhaChat, exportar, gerar } from '../api';
import { Avisos } from './AreaMapa';
import { BotoesAvaliacao } from './Feedback';
import TextoFormatado from './TextoFormatado';
import { PLANILHAS, SUGESTOES_GERAIS } from './PlanilhasExemplo';
import EditorLayout from './EditorLayout';
import { salvarMapa } from '../historico';

// Modelos de IA do seletor. Hoje é um só (o servidor usa sempre agente.MODELO); a lista
// fica pronta para quando houver outro.
const MODELOS_IA = [
  { id: 'meridiano-1', nome: 'Meridiano 1', descricao: 'O assistente de mapas da CNM' },
];

// Seletor do modelo de IA, dentro da caixa de mensagem (abre para cima)
function SeletorModelo() {
  const [aberto, setAberto] = useState(false);
  const raiz = useRef(null);
  const atual = MODELOS_IA[0];

  useEffect(() => {
    if (!aberto) return;
    const fora = e => { if (!raiz.current?.contains(e.target)) setAberto(false); };
    const esc = e => { if (e.key === 'Escape') setAberto(false); };
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', fora); document.removeEventListener('keydown', esc); };
  }, [aberto]);

  return (
    <div className="seletor-modelo" ref={raiz}>
      <button type="button" className="seletor-modelo-botao" aria-haspopup="listbox" aria-expanded={aberto}
        onClick={() => setAberto(a => !a)} title="Modelo de IA">
        <i className="bi bi-stars" aria-hidden="true"></i>{atual.nome}
        <i className={`bi bi-chevron-${aberto ? 'up' : 'down'} seta`} aria-hidden="true"></i>
      </button>
      {aberto && (
        <ul className="seletor-modelo-lista" role="listbox" aria-label="Modelo de IA">
          {MODELOS_IA.map(m => (
            <li key={m.id} role="option" aria-selected={m.id === atual.id}>
              <button type="button" onClick={() => setAberto(false)}>
                <span className="nome">{m.nome}</span>
                <span className="descricao">{m.descricao}</span>
                {m.id === atual.id && <i className="bi bi-check-lg" aria-hidden="true"></i>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

let _idMsg = 0;

const Chat = forwardRef(function Chat({ ativo, arrastando, toast, aoAjustarManual, aoFeedbackNegativo, aoMapaSalvo }, ref) {
  const [mensagens, setMensagens] = useState([]);
  const [planilha, setPlanilha] = useState(null);   // { id, nome, aba, file }
  const [exemplo, setExemplo] = useState(null);     // planilha modelo anexada (item de PLANILHAS) ou null
  const [subindo, setSubindo] = useState(false);
  const [anexoNovo, setAnexoNovo] = useState(false); // planilha anexada que ainda não foi mencionada numa mensagem
  const [texto, setTexto] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [progresso, setProgresso] = useState(null);   // o que o agente está fazendo agora (vem do /chat)
  const [exportando, setExportando] = useState(null); // `${idMsg}-${formato}`
  const [ampliado, setAmpliado] = useState(null);     // imagem aberta em tela cheia
  const [mapaAtual, setMapaAtual] = useState(null);   // config do último mapa (o agente ajusta a partir dele)
  const [editando, setEditando] = useState(null);     // mensagem cujo mapa está no editor de layout
  const inputRef = useRef(null);
  const textoRef = useRef(null);
  const fimRef = useRef(null);

  useImperativeHandle(ref, () => ({ anexar, novoChat, experimentar }));

  const alvoEditor = useMemo(
    () => editando && { arquivo: editando.mapa.arquivo, aba: editando.mapa.aba, config: editando.mapa.config },
    [editando]);
  const fecharEditor = useCallback(() => setEditando(null), []);

  // Resposta nova: mostra o começo dela (o texto vem antes do mapa); no resto, vai ao fim
  useEffect(() => {
    const ultima = mensagens[mensagens.length - 1];
    if (ultima?.papel === 'assistente' && !enviando) {
      document.getElementById(`msg-${ultima.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else {
      fimRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
    }
  }, [mensagens, enviando]);
  useEffect(() => { if (ativo) textoRef.current?.focus(); }, [ativo]);

  // Caixa de texto cresce até ~6 linhas
  useEffect(() => {
    const el = textoRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 160) + 'px';
    // Barra de rolagem só quando o texto passa do limite (senão aparecem as setinhas à toa)
    el.style.overflowY = el.scrollHeight > 160 ? 'auto' : 'hidden';
  }, [texto]);

  useEffect(() => {
    if (!ampliado) return;
    const esc = e => { if (e.key === 'Escape') setAmpliado(null); };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [ampliado]);

  // Devolve true se a planilha foi anexada
  async function anexar(file) {
    if (!file) return false;
    setSubindo(true);
    try {
      const d = await enviarPlanilhaChat(file);
      if (d.erro) { toast(d.erro, 'err'); return false; }
      setPlanilha({ id: d.id, nome: d.nome, aba: null, file });
      setExemplo(null);   // testarExemplo marca de novo quando é um modelo
      setAnexoNovo(true);
      setMapaAtual(null); // planilha nova = colunas novas; o próximo mapa parte do zero
      return true;
    } catch (e) {
      toast('Erro ao enviar a planilha: ' + e.message, 'err');
      return false;
    } finally {
      setSubindo(false);
      if (inputRef.current) inputRef.current.value = '';
      textoRef.current?.focus();
    }
  }

  // Tira a planilha da caixa do chat (a conversa continua; o próximo mapa parte do zero)
  function desanexar() {
    setPlanilha(null);
    setExemplo(null);
    setAnexoNovo(false);
    setMapaAtual(null);
    textoRef.current?.focus();
  }

  // "Testar no chat" dos cartões de exemplo: anexa a planilha modelo e deixa um pedido
  // pronto na caixa (a pessoa revisa e envia)
  async function testarExemplo(p) {
    setSubindo(true);
    let file;
    try {
      const r = await fetch(`/static/exemplos/${p.arquivo}`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      file = new File([await r.blob()], p.arquivo, { type: 'text/csv' });
    } catch (e) {
      toast('Erro ao abrir a planilha de exemplo: ' + e.message, 'err');
      setSubindo(false);
      return;
    }
    if (await anexar(file)) { setExemplo(p); setTexto(p.pedido); }
  }

  // Sugestão clicada: vai para a caixa, sem enviar (a pessoa ainda pode ajustar)
  function usarSugestao(t) {
    setTexto(t);
    textoRef.current?.focus();
  }

  // Tutorial → "Experimentar": conversa nova com a planilha de exemplo e o pedido na caixa
  function experimentar(arquivo, pedido) {
    const p = PLANILHAS.find(x => x.arquivo === arquivo);
    if (!p) return;
    novoChat();
    testarExemplo({ ...p, pedido });
  }

  function novoChat() {
    setMensagens([]); setPlanilha(null); setExemplo(null); setAnexoNovo(false); setTexto(''); setMapaAtual(null);
    textoRef.current?.focus();
  }

  async function enviar(conteudo = texto) {
    const t = conteudo.trim();
    if (!t || enviando || subindo) return;
    const doUsuario = { id: ++_idMsg, papel: 'usuario', texto: t, anexo: anexoNovo ? planilha?.nome : null };
    const historico = [...mensagens, doUsuario];
    setMensagens(historico);
    setTexto('');
    setAnexoNovo(false);
    setEnviando(true);
    try {
      const d = await conversar({
        mensagens: historico.filter(m => !m.erro).map(m => ({ papel: m.papel, texto: m.texto })),
        planilha: planilha && { id: planilha.id, nome: planilha.nome, aba: planilha.aba },
        config: mapaAtual || CONFIG_INICIAL,
        temMapa: !!mapaAtual,
      }, setProgresso);
      if (d.erro) {
        setMensagens(ms => [...ms, { id: ++_idMsg, papel: 'assistente', texto: d.erro, erro: true }]);
        return;
      }
      if (d.aba && planilha) setPlanilha(p => ({ ...p, aba: d.aba }));
      if (d.mapa) {
        setMapaAtual(d.mapa.config);
        // Guarda em "Meus mapas" (neste navegador); se falhar (ex.: sem espaço), o chat segue normal
        salvarMapa({ ...d.mapa, aba: d.aba, arquivo: planilha.file, origem: 'chat', pedido: t })
          .then(aoMapaSalvo).catch(() => {});
      }
      setMensagens(ms => [...ms, {
        id: ++_idMsg, papel: 'assistente', texto: d.texto, pedido: t,
        mapa: d.mapa && { ...d.mapa, arquivo: planilha.file, aba: d.aba },
      }]);
    } catch (e) {
      setMensagens(ms => [...ms, { id: ++_idMsg, papel: 'assistente', texto: 'Erro desconhecido.', erro: true }]);
    } finally {
      setEnviando(false);
      setProgresso(null);
    }
  }

  async function baixar(msg, formato) {
    setExportando(`${msg.id}-${formato}`);
    try {
      await exportar(msg.mapa.arquivo, msg.mapa.aba, msg.mapa.config, formato);
      toast(`${formato.toUpperCase()} baixado.`, 'ok');
    } catch (e) {
      toast('Erro ao baixar: ' + e.message, 'err');
    } finally {
      setExportando(null);
    }
  }

  // Editor de layout: redesenha o mapa da mensagem com a nova disposição (null = automática)
  async function aplicarLayout(layout) {
    const msg = editando;
    const novaConfig = { ...msg.mapa.config, layout };
    try {
      const d = await gerar(msg.mapa.arquivo, msg.mapa.aba, novaConfig);
      if (d.erro) { toast('Erro: ' + d.erro, 'err'); return; }
      const mapa = { ...msg.mapa, imagem: d.imagem, avisos: d.avisos, config: novaConfig };
      setMensagens(ms => ms.map(m => (m.id === msg.id ? { ...m, mapa } : m)));
      // Se é o mapa mais recente, a IA continua os ajustes a partir dele (com o layout)
      const ultimoComMapa = [...mensagens].reverse().find(m => m.mapa);
      if (ultimoComMapa?.id === msg.id) setMapaAtual(novaConfig);
      salvarMapa({ ...mapa, origem: 'chat', pedido: msg.pedido }).then(aoMapaSalvo).catch(() => {});
      setEditando(null);
      toast(layout ? 'Layout aplicado!' : 'Layout automático de volta.', 'ok');
    } catch (e) {
      toast('Erro de conexão: ' + e.message, 'err');
    }
  }

  function teclou(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); enviar(); }
  }

  const vazio = mensagens.length === 0;
  const podeEnviar = texto.trim() && !enviando && !subindo;

  return (
    <main id="chat" hidden={!ativo}>
      {arrastando && (
        <div id="chat-soltar" aria-hidden="true">
          <div>
            <i className="bi bi-file-earmark-arrow-up"></i>
            <strong>Solte a planilha para anexar</strong>
            <span>CSV, XLSX ou XLS</span>
          </div>
        </div>
      )}
      <div id="chat-rolagem">
        <div className="chat-coluna">
          {vazio ? (
            <div id="chat-vazio">
              <div className="boas-vindas">
                <h1>Bem-vindo ao Sistema de Mapas da CNM</h1>
                <div className="boas-vindas-sub">
                  <span className="ia-icone" aria-hidden="true"><i className="bi bi-stars"></i></span>
                  Agora com IA generativa <span className="selo-beta">Beta</span>
                </div>
              </div>
              <p>Anexe a planilha com os códigos IBGE ou os nomes dos lugares (ou arraste para
                qualquer lugar da tela) e descreva o mapa. Depois é só pedir ajustes na mesma conversa.</p>
              <section className="exemplos-inicio" aria-labelledby="exemplos-inicio-titulo">
                <h2 id="exemplos-inicio-titulo">Ainda não tem uma planilha? Teste com um modelo</h2>
                <ul>
                  {PLANILHAS.map(p => (
                    <li key={p.arquivo} className={exemplo?.arquivo === p.arquivo ? 'ativo' : undefined}>
                      <i className={`bi ${p.icone}`} aria-hidden="true"></i>
                      <b>{p.titulo}</b>
                      <span>{p.resumo}</span>
                      <div className="exemplos-inicio-acoes">
                        <button type="button" className="btn-pri" onClick={() => testarExemplo(p)} disabled={subindo}>
                          <i className="bi bi-stars" aria-hidden="true"></i>Testar no chat
                        </button>
                        <a href={`/static/exemplos/${p.arquivo}`} download className="btn-sec"
                          title={`Baixar o modelo de ${p.titulo.toLowerCase()} (CSV)`} aria-label={`Baixar o modelo de ${p.titulo.toLowerCase()} (CSV)`}>
                          <i className="bi bi-download" aria-hidden="true"></i>
                        </a>
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="sugestoes-inicio" aria-labelledby="sugestoes-inicio-titulo">
                <h2 id="sugestoes-inicio-titulo">
                  <i className="bi bi-stars" aria-hidden="true"></i>Exemplos de pedido
                  {exemplo && <span> com a planilha de {exemplo.titulo.toLowerCase()}</span>}
                </h2>
                <ul>
                  {(exemplo?.sugestoes || SUGESTOES_GERAIS).map(s => (
                    <li key={s.rotulo}>
                      <button type="button" onClick={() => usarSugestao(s.pedido)} title={s.pedido}>{s.rotulo}</button>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          ) : (
            <ol id="chat-msgs" aria-live="polite">
              {mensagens.map(m => (
                <li key={m.id} id={`msg-${m.id}`} className={`msg ${m.papel}${m.erro ? ' erro' : ''}`}>
                  {m.papel === 'assistente' && <span className="msg-avatar" aria-hidden="true"><i className="bi bi-stars"></i></span>}
                  <div className="msg-corpo">
                  {m.anexo && <div className="msg-anexo"><i className="bi bi-file-earmark-spreadsheet"></i>{m.anexo}</div>}
                  <div className="msg-texto">
                    {m.papel === 'assistente' && !m.erro ? <TextoFormatado texto={m.texto} /> : m.texto}
                  </div>
                  {m.mapa && (
                    <figure className="prancha">
                      <button type="button" className="prancha-img" onClick={() => setAmpliado(m.mapa.imagem)} title="Ampliar">
                        <img src={m.mapa.imagem} alt={m.texto} />
                      </button>
                      <Avisos avisos={m.mapa.avisos} />
                      <figcaption className="prancha-acoes">
                        {['png', 'svg'].map(f => (
                          <button key={f} type="button" disabled={!!exportando} onClick={() => baixar(m, f)}>
                            {exportando === `${m.id}-${f}`
                              ? <><span className="spinner-border spinner-border-sm"></span>Baixando…</>
                              : <><i className={`bi ${f === 'png' ? 'bi-download' : 'bi-filetype-svg'}`}></i>Baixar {f.toUpperCase()}</>}
                          </button>
                        ))}
                        <button type="button" onClick={() => setEditando(m)} title="Arrastar e redimensionar o mapa e a legenda">
                          <i className="bi bi-aspect-ratio"></i>Editar layout
                        </button>
                        <BotoesAvaliacao
                          contexto={{ pedido: m.pedido, resposta: m.texto, config: m.mapa.config, modo: 'chat' }}
                          aoNegativo={aoFeedbackNegativo} toast={toast}
                        />
                        <button type="button" className="ajustar" onClick={() => aoAjustarManual(m.mapa)}>
                          <i className="bi bi-sliders"></i>Ajustar manualmente
                        </button>
                      </figcaption>
                    </figure>
                  )}
                  </div>
                </li>
              ))}
              {enviando && (
                <li className="msg assistente pensando">
                  <span className="msg-avatar pulsando" aria-hidden="true"><i className="bi bi-stars"></i></span>
                  <span key={progresso} className="pensando-texto">{progresso || 'Pensando…'}</span>
                </li>
              )}
            </ol>
          )}
          <div ref={fimRef}></div>
        </div>
      </div>

      <div id="chat-rodape">
        <div className="chat-coluna">
          <div id="chat-caixa">
            {(planilha || subindo) && (
              <div className="chip-planilha">
                {subindo
                  ? <><span className="spinner-border spinner-border-sm"></span>Enviando planilha…</>
                  : <>
                    <i className="bi bi-file-earmark-spreadsheet"></i>
                    <span className="nome">{planilha.nome}</span>
                    {planilha.aba && <span className="aba">aba {planilha.aba}</span>}
                    <button type="button" aria-label="Trocar planilha" title="Trocar planilha"
                      onClick={() => inputRef.current?.click()}><i className="bi bi-arrow-repeat"></i></button>
                    <button type="button" aria-label="Remover planilha" title="Remover planilha"
                      onClick={desanexar}><i className="bi bi-x-lg"></i></button>
                  </>}
              </div>
            )}
            <div className="chat-linha">
              <input ref={inputRef} type="file" accept=".csv,.txt,.xlsx,.xlsm,.xls" hidden
                onChange={e => anexar(e.target.files[0])} />
              <button type="button" className="btn-anexar" onClick={() => inputRef.current?.click()}
                disabled={subindo} aria-label="Anexar planilha" title="Anexar planilha (CSV, XLSX, XLS)">
                <i className="bi bi-paperclip"></i>
              </button>
              <textarea
                ref={textoRef} rows={1} value={texto} onChange={e => setTexto(e.target.value)} onKeyDown={teclou}
                placeholder={planilha ? 'Descreva o mapa ou peça um ajuste…' : 'Anexe a planilha e descreva o mapa…'}
                aria-label="Mensagem"
              />
              <SeletorModelo />
              <button type="button" className="btn-enviar" onClick={() => enviar()} disabled={!podeEnviar}
                aria-label="Enviar" title="Enviar (Enter)">
                <i className="bi bi-arrow-up"></i>
              </button>
            </div>
          </div>
          <small className="chat-nota">A IA pode errar: confira o mapa antes de usar. Shift + Enter quebra a linha.</small>
        </div>
      </div>

      {ampliado && (
        <div id="chat-ampliado" role="dialog" aria-label="Mapa ampliado" onClick={() => setAmpliado(null)}>
          <img src={ampliado} alt="Mapa ampliado" />
        </div>
      )}
      <EditorLayout alvo={alvoEditor} aoFechar={fecharEditor} aoAplicar={aplicarLayout} />
    </main>
  );
});

export default Chat;
