// "Meus mapas": galeria dos mapas gerados (chat e manual), guardados neste navegador.
import { useEffect, useState } from 'react';
import { exportar } from '../api';
import { excluirMapa, listarMapas, obterArquivo } from '../historico';

const formatarData = t => new Date(t).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });

export default function MeusMapas({ ativo, versao, toast, aoAjustarManual }) {
  const [mapas, setMapas] = useState(null); // null = carregando
  const [ocupado, setOcupado] = useState(null); // `${id}-${acao}`

  // Recarrega quando a tela abre ou quando um mapa novo é salvo (versao)
  useEffect(() => {
    if (!ativo) return;
    listarMapas().then(setMapas).catch(() => { setMapas([]); toast('Não foi possível ler os mapas salvos.', 'err'); });
  }, [ativo, versao, toast]);

  async function comArquivo(m, acao, fn) {
    setOcupado(`${m.id}-${acao}`);
    try {
      const arquivo = await obterArquivo(m.arquivoChave);
      if (!arquivo) { toast('A planilha deste mapa não está mais salva.', 'err'); return; }
      await fn(arquivo);
    } catch (e) {
      toast('Erro: ' + e.message, 'err');
    } finally {
      setOcupado(null);
    }
  }

  async function excluir(m) {
    if (!window.confirm(`Excluir "${m.titulo}" de Meus mapas? Não dá para desfazer.`)) return;
    await excluirMapa(m.id);
    setMapas(ms => ms.filter(x => x.id !== m.id));
    toast('Mapa excluído.', 'info');
  }

  return (
    <main id="meus-mapas" hidden={!ativo}>
      <div className="mm-coluna">
        <div className="mm-cabecalho">
          <h1>Meus mapas</h1>
          <p>Os últimos 30 mapas que você gerou, no chat ou no modo manual. Ficam guardados só neste
            navegador: em outro computador, ou se você limpar os dados do navegador, eles não aparecem.</p>
        </div>

        {mapas === null && <p className="mm-vazio"><span className="spinner-border spinner-border-sm me-2"></span>Carregando…</p>}
        {mapas?.length === 0 && (
          <p className="mm-vazio">Nenhum mapa salvo ainda. Os mapas que você gerar aparecem aqui automaticamente.</p>
        )}

        <ul className="mm-grade">
          {mapas?.map(m => (
            <li key={m.id} className="mm-cartao">
              <img src={m.imagem} alt={m.titulo} loading="lazy" />
              <div className="mm-info">
                <b title={m.titulo}>{m.titulo}</b>
                <span>{formatarData(m.data)} · {m.origem === 'chat' ? 'Criado com IA' : 'Manual'}</span>
                <span className="mm-arquivo" title={m.arquivoNome}><i className="bi bi-file-earmark-spreadsheet"></i>{m.arquivoNome}</span>
              </div>
              <div className="mm-acoes">
                {['png', 'svg'].map(f => (
                  <button key={f} type="button" disabled={!!ocupado}
                    onClick={() => comArquivo(m, f, arq => exportar(arq, m.aba, m.config, f))}>
                    {ocupado === `${m.id}-${f}`
                      ? <span className="spinner-border spinner-border-sm"></span>
                      : <i className={`bi ${f === 'png' ? 'bi-download' : 'bi-filetype-svg'}`}></i>}
                    {f.toUpperCase()}
                  </button>
                ))}
                <button type="button" disabled={!!ocupado} title="Abrir no modo manual"
                  onClick={() => comArquivo(m, 'ajustar', arq => aoAjustarManual({ ...m, arquivo: arq }))}>
                  <i className="bi bi-sliders"></i>Ajustar
                </button>
                <button type="button" className="mm-excluir" disabled={!!ocupado} onClick={() => excluir(m)}
                  aria-label={`Excluir ${m.titulo}`} title="Excluir">
                  <i className="bi bi-trash3"></i>
                </button>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
