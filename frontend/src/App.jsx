// Tela principal do Sistema de Mapas: navegação à esquerda com os modos chat com a IA
// (padrão), criar manualmente (sidebar de configuração + área do mapa), Meus mapas e Tutorial.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { analisarArquivo, baixarBlob, CONFIG_INICIAL, exportar, gerar } from './api';
import { NOMES_NIVEL, resolverCatCores } from './dados';
import EtapaPlanilha from './componentes/EtapaPlanilha';
import EtapaDados from './componentes/EtapaDados';
import EtapaAparencia from './componentes/EtapaAparencia';
import { SecaoLegenda, SecaoLinhas, SecaoRotulos, SecaoTitulo } from './componentes/AjustesOpcionais';
import RodapeGerar, { oQueFalta } from './componentes/RodapeGerar';
import AreaMapa from './componentes/AreaMapa';
import ModalAjuda from './componentes/ModalAjuda';
import Tutorial from './componentes/Tutorial';
import Chat from './componentes/Chat';
import MeusMapas from './componentes/MeusMapas';
import Guia from './componentes/Guia';
import PlanilhasExemplo from './componentes/PlanilhasExemplo';
import EditorLayout from './componentes/EditorLayout';
import { ModalFeedback } from './componentes/Feedback';
import { salvarMapa } from './historico';

let _idToast = 0;
let _idResultado = 0;

export default function App() {
  const [modo, setModo] = useState('chat'); // 'chat' | 'manual' | 'mapas' | 'guia'
  const [versaoMapas, setVersaoMapas] = useState(0); // muda quando um mapa novo vai para "Meus mapas"
  const [exemplosAbertos, setExemplosAbertos] = useState(false);
  const [feedback, setFeedback] = useState(null);    // contexto do modal de feedback (null = fechado)
  const mapaSalvo = useCallback(() => setVersaoMapas(v => v + 1), []);
  const fecharExemplos = useCallback(() => setExemplosAbertos(false), []);
  const fecharFeedback = useCallback(() => setFeedback(null), []);
  // O convite do tutorial só aparece quando a pessoa escolhe "Criar manualmente",
  // não quando chega pelo "Ajustar manualmente" de um mapa do chat (está no meio da tarefa)
  const [oferecerTutorial, setOferecerTutorial] = useState(false);
  const chatRef = useRef(null);
  const [config, setConfig] = useState(CONFIG_INICIAL);
  const [arquivo, setArquivo] = useState(null);
  const [analise, setAnalise] = useState(null);     // resposta de /analisar-csv
  const [aba, setAba] = useState(null);
  const [resultado, setResultado] = useState(null); // mapa na tela
  const [carregando, setCarregando] = useState(null); // mensagem do overlay
  const [gerando, setGerando] = useState(false);
  const [exportando, setExportando] = useState(null); // 'png' | 'svg'
  const [modal, setModal] = useState(null);
  const [editorLayout, setEditorLayout] = useState(null); // { arquivo, aba, config } do mapa sendo editado
  const fecharEditor = useCallback(() => setEditorLayout(null), []);
  const [secoes, setSecoes] = useState({ linhas: false, legenda: false, rotulos: false, titulo: false });
  const [toasts, setToasts] = useState([]);
  const [arrastando, setArrastando] = useState(false);
  const inputRef = useRef(null);
  const tutorialRef = useRef(null);

  const mudar = useCallback(parcial => setConfig(c => ({ ...c, ...parcial })), []);

  const toast = useCallback((msg, tipo = 'ok') => {
    const id = ++_idToast;
    setToasts(t => [...t, { id, msg, tipo }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 3800);
  }, []);

  // ── Planilha ──────────────────────────────────────────────────────────────
  async function carregarArquivo(file, abaEscolhida) {
    setArquivo(file);
    toast('Lendo arquivo…', 'info');
    try {
      const d = await analisarArquivo(file, abaEscolhida);
      if (d.erro) { toast(d.erro, 'err'); return; }
      setAnalise(d);
      setAba(d.abas?.length > 1 ? d.aba_atual : null);
      // Começa sempre em município, com a coluna IBGE detectada pelo servidor
      mudar({
        nivel: 'municipio', focoUf: '', focoRegiao: '', showMun: false,
        colGeo: d.col_geo || '', colValor: '', catCores: {}, legLabels: {}, filtros: [],
      });
      toast(`${d.total_linhas.toLocaleString('pt-BR')} linhas · ${d.colunas.length} colunas`, 'ok');
    } catch (e) {
      toast('Erro: ' + e.message, 'err');
    }
  }

  function removerArquivo() {
    setArquivo(null); setAnalise(null); setAba(null);
    if (inputRef.current) inputRef.current.value = '';
    mudar({ colGeo: '', colValor: '', catCores: {}, legLabels: {}, filtros: [] });
    toast('Arquivo removido.', 'info');
  }

  // Arrastar o arquivo para qualquer ponto da tela
  useEffect(() => {
    const sobre = e => { e.preventDefault(); setArrastando(true); };
    const sai = e => { if (e.clientX === 0 && e.clientY === 0) setArrastando(false); };
    const solta = e => {
      e.preventDefault(); setArrastando(false);
      const f = e.dataTransfer?.files[0];
      if (!f) return;
      if (modo === 'chat') chatRef.current?.anexar(f);
      else if (modo === 'manual') carregarArquivo(f);
    };
    document.addEventListener('dragover', sobre);
    document.addEventListener('dragleave', sai);
    document.addEventListener('drop', solta);
    return () => {
      document.removeEventListener('dragover', sobre);
      document.removeEventListener('dragleave', sai);
      document.removeEventListener('drop', solta);
    };
  }); // recria a cada render para usar o carregarArquivo atual

  // ── Gerar / baixar ───────────────────────────────────────────────────────
  // Config pronta para envio: cores de categoria completas (escolhidas + padrão)
  function configParaEnvio() {
    const cats = analise?.valores_unicos?.[config.colValor];
    return { ...config, catCores: resolverCatCores(cats, config.catCores) };
  }

  async function gerarMapa() {
    const falta = oQueFalta(arquivo, config);
    if (falta) {
      toast(falta, 'err');
      const foco = !arquivo ? null : !config.colGeo ? 'sel-col-geo' : 'sel-col-num';
      if (foco) document.getElementById(foco)?.focus();
      return;
    }
    setGerando(true);
    setCarregando('Gerando mapa…');
    try {
      const d = await gerar(arquivo, aba, configParaEnvio());
      if (d.erro) { toast('Erro: ' + d.erro, 'err'); return; }
      const nivel = NOMES_NIVEL[config.nivel];
      const recorte = config.focoUf || config.focoRegiao;
      const base = {
        id: ++_idResultado,
        titulo: `${config.colValor} por ${nivel}${recorte ? ' — ' + recorte : ''}`,
        config: configParaEnvio(),
      };
      if (config.tipoMapa === 'html') {
        setResultado({ ...base, tipo: 'html', html: d.html, sub: `${arquivo.name} · Arraste para mover e use a roda do mouse para dar zoom.` });
        toast('Mapa interativo gerado!', 'ok');
      } else {
        setResultado({ ...base, tipo: 'figura', imagem: d.imagem, avisos: d.avisos, sub: `${arquivo.name} · Clique no mapa para ampliar.` });
        salvarMapa({ imagem: d.imagem, avisos: d.avisos, config: base.config, aba, arquivo, origem: 'manual' })
          .then(mapaSalvo).catch(() => {});
        toast('Mapa gerado!', 'ok');
      }
    } catch (e) {
      toast('Erro de conexão: ' + e.message, 'err');
    } finally {
      setGerando(false);
      setCarregando(null);
    }
  }

  // Baixa em alta resolução com a MESMA configuração do mapa que está na tela
  async function baixar(formato) {
    if (resultado?.tipo !== 'figura') return;
    setExportando(formato);
    setCarregando(formato === 'png' ? 'Gerando PNG em 300 dpi…' : 'Gerando SVG vetorial…');
    try {
      await exportar(arquivo, aba, resultado.config, formato);
      toast(`${formato.toUpperCase()} exportado com sucesso!`, 'ok');
    } catch (e) {
      toast('Erro: ' + e.message, 'err');
    } finally {
      setExportando(null);
      setCarregando(null);
    }
  }

  // Editor de layout: redesenha o mapa da tela com a nova disposição (layout null = automática)
  async function aplicarLayout(layout) {
    const novaConfig = { ...resultado.config, layout };
    try {
      const d = await gerar(arquivo, aba, novaConfig);
      if (d.erro) { toast('Erro: ' + d.erro, 'err'); return; }
      setResultado(r => ({ ...r, id: ++_idResultado, imagem: d.imagem, avisos: d.avisos, config: novaConfig }));
      mudar({ layout });   // o próximo "Gerar mapa" mantém a disposição
      salvarMapa({ imagem: d.imagem, avisos: d.avisos, config: novaConfig, aba, arquivo, origem: 'manual' })
        .then(mapaSalvo).catch(() => {});
      setEditorLayout(null);
      toast(layout ? 'Layout aplicado!' : 'Layout automático de volta.', 'ok');
    } catch (e) {
      toast('Erro de conexão: ' + e.message, 'err');
    }
  }

  function baixarHtml() {
    if (resultado?.tipo !== 'html') return;
    baixarBlob(new Blob([resultado.html], { type: 'text/html' }), 'mapa_cnm.html');
    toast('HTML exportado!', 'ok');
  }

  // Mapa do chat → modo manual, com o formulário preenchido pela config que a IA escolheu
  async function ajustarManual(mapa) {
    setModo('manual');
    setArquivo(mapa.arquivo);
    setCarregando('Abrindo o mapa no modo manual…');
    try {
      const d = await analisarArquivo(mapa.arquivo, mapa.aba);
      if (d.erro) { toast(d.erro, 'err'); return; }
      setAnalise(d);
      setAba(d.abas?.length > 1 ? d.aba_atual : null);
      setConfig(mapa.config);
      const c = mapa.config;
      const recorte = c.focoUf || c.focoRegiao;
      setResultado({
        id: ++_idResultado, tipo: 'figura', imagem: mapa.imagem, avisos: mapa.avisos, config: c,
        titulo: `${c.colValor || 'Registros'} por ${NOMES_NIVEL[c.nivel]}${recorte ? ' — ' + recorte : ''}`,
        sub: `${mapa.arquivo.name} · Mude o que quiser e clique em Gerar mapa.`,
      });
    } catch (e) {
      toast('Erro: ' + e.message, 'err');
    } finally {
      setCarregando(null);
    }
  }

  // Ctrl+Enter gera (modo manual); Esc fecha o modal de ajuda
  useEffect(() => {
    const tecla = e => {
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && modo === 'manual') {
        e.preventDefault();
        if (!gerando) gerarMapa();
      } else if (e.key === 'Escape') {
        setModal(null);
      }
    };
    document.addEventListener('keydown', tecla);
    return () => document.removeEventListener('keydown', tecla);
  });

  // Objeto estável: o tutorial reposiciona o balão quando ele muda
  const estadoTutorial = useMemo(() => ({ arquivo, config, resultado }), [arquivo, config, resultado]);

  const alternarSecao = nome => setSecoes(s => ({ ...s, [nome]: !s[nome] }));
  const abrirSecao = useCallback(nome => setSecoes(s => ({ ...s, [nome]: true })), []);

  return (
    <>
      <header id="topbar">
        <a className="logo" href="https://www.cnm.org.br" target="_blank" rel="noopener noreferrer" title="Abrir o portal da CNM">
          <img src="/static/logo-cnm-topo.png" alt="CNM — Confederação Nacional de Municípios" />
        </a>
        <div className="sep"></div>
        <span className="sys-title"><i className="bi bi-map-fill me-2"></i>Sistema de Mapas</span>
        <span className="selo-beta-topo" title="Versão de testes: confira cada mapa antes de usar">Beta</span>
        <div className="topo-dir">
          {modo === 'manual' && (
            <button type="button" className="btn-tutorial" onClick={() => tutorialRef.current?.abrir()}>
              <i className="bi bi-question-circle"></i> Tutorial
            </button>
          )}
        </div>
      </header>

      <div id="wrap">
        <nav id="nav" aria-label="Menu" hidden={modo === 'manual'}>
          <button type="button" className="nav-novo" title="Começar uma conversa nova"
            onClick={() => { setModo('chat'); chatRef.current?.novoChat(); }}>
            <i className="bi bi-plus-lg"></i><span>Novo chat</span>
          </button>
          <button type="button" className={modo === 'chat' ? 'ativo' : ''} aria-current={modo === 'chat' ? 'page' : undefined}
            onClick={() => setModo('chat')} title="Criar o mapa conversando com a IA">
            <i className="bi bi-chat-dots"></i><span>Criar com IA</span>
          </button>
          <button type="button" className={modo === 'manual' ? 'ativo' : ''} aria-current={modo === 'manual' ? 'page' : undefined}
            onClick={() => { setModo('manual'); setOferecerTutorial(true); }} title="Configurar o mapa campo a campo">
            <i className="bi bi-sliders"></i><span>Criar manualmente</span>
          </button>
          <button type="button" className={modo === 'mapas' ? 'ativo' : ''} aria-current={modo === 'mapas' ? 'page' : undefined}
            onClick={() => setModo('mapas')} title="Mapas que você já gerou neste navegador">
            <i className="bi bi-images"></i><span>Meus mapas</span>
          </button>
          <button type="button" className={modo === 'guia' ? 'ativo' : ''} aria-current={modo === 'guia' ? 'page' : undefined}
            onClick={() => setModo('guia')} title="Os tipos de mapa que o sistema faz, com exemplos">
            <i className="bi bi-book"></i><span>Tutorial</span>
          </button>

          <div className="nav-sep" role="separator"></div>
          <button type="button" onClick={() => setExemplosAbertos(true)} title="Modelos de planilha para baixar">
            <i className="bi bi-file-earmark-spreadsheet"></i><span>Planilhas de exemplo</span>
          </button>
        </nav>

        <Chat ref={chatRef} ativo={modo === 'chat'} arrastando={arrastando} toast={toast} aoAjustarManual={ajustarManual}
          aoFeedbackNegativo={setFeedback} aoMapaSalvo={mapaSalvo} />

        <MeusMapas ativo={modo === 'mapas'} versao={versaoMapas} toast={toast} aoAjustarManual={ajustarManual} />

        <Guia ativo={modo === 'guia'}
          aoExperimentar={(planilha, pedido) => { setModo('chat'); chatRef.current?.experimentar(planilha, pedido); }} />

        <div id="manual" hidden={modo !== 'manual'}>
        <aside id="sb">
          <div className="sb-head">
            {/* No modo manual a navegação some (fica só painel + mapa); a volta ao chat é por aqui */}
            <button type="button" className="sb-voltar" onClick={() => setModo('chat')}>
              <i className="bi bi-arrow-left"></i>Voltar para Criar com IA
            </button>
            <h6><i className="bi bi-sliders me-1"></i>Configurar mapa</h6>
            <small>Preencha de cima para baixo e clique em Gerar mapa.</small>
          </div>

          <div className="sb-body">
            <div id="modo-csv" style={{ display: 'flex', flexDirection: 'column', gap: 13 }}>
              <EtapaPlanilha
                arquivo={arquivo} analise={analise} aba={aba} inputRef={inputRef} arrastando={arrastando}
                aoEscolher={f => carregarArquivo(f)} aoRemover={removerArquivo}
                aoMudarAba={a => carregarArquivo(arquivo, a)} abrirModal={setModal}
                aoVerExemplos={() => setExemplosAbertos(true)}
              />
              <EtapaDados analise={analise} config={config} mudar={mudar} abrirModal={setModal} />
            </div>

            <EtapaAparencia analise={analise} config={config} mudar={mudar} abrirModal={setModal} />

            <div className="etapa-opc">Ajustes opcionais</div>
            <SecaoLinhas config={config} mudar={mudar} aberta={secoes.linhas} aoAlternar={() => alternarSecao('linhas')} />
            <SecaoLegenda analise={analise} config={config} mudar={mudar} aberta={secoes.legenda} aoAlternar={() => alternarSecao('legenda')} />
            <SecaoRotulos config={config} mudar={mudar} aberta={secoes.rotulos} aoAlternar={() => alternarSecao('rotulos')} />
            <SecaoTitulo config={config} mudar={mudar} aberta={secoes.titulo} aoAlternar={() => alternarSecao('titulo')} />
          </div>

          <RodapeGerar arquivo={arquivo} config={config} mudar={mudar} gerando={gerando} aoGerar={gerarMapa} />
        </aside>

        <AreaMapa
          resultado={resultado} tipoMapa={config.tipoMapa} temArquivo={!!arquivo}
          carregando={carregando} exportando={exportando}
          aoBaixar={baixar} aoBaixarHtml={baixarHtml}
          aoEditarLayout={() => setEditorLayout({ arquivo, aba, config: resultado.config })}
          aoEscolherArquivo={() => inputRef.current?.click()}
        />
        </div>
      </div>

      <div id="tc" aria-live="polite">
        {toasts.map(t => <div key={t.id} className={`tm ${t.tipo}`}>{t.msg}</div>)}
      </div>

      <ModalAjuda qual={modal} aoFechar={() => setModal(null)} />
      <EditorLayout alvo={editorLayout} aoFechar={fecharEditor} aoAplicar={aplicarLayout} />
      <PlanilhasExemplo aberto={exemplosAbertos} aoFechar={fecharExemplos} />
      <ModalFeedback contexto={feedback} aoFechar={fecharFeedback} toast={toast} />
      <Tutorial
        ref={tutorialRef}
        autoAbrir={modo === 'manual' && oferecerTutorial}
        estado={estadoTutorial}
        abrirSecao={abrirSecao}
        aoConcluir={() => toast('Tutorial concluído! Agora você já sabe usar o sistema. 🎉', 'ok')}
      />
    </>
  );
}
