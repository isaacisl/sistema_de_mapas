# CNM Sistema de Mapas

App web: backend **100% Python** (Flask + GeoPandas + Matplotlib/Folium, só API) e front em
**React** (Vite, pasta `frontend/`). O usuário sobe uma planilha (CSV/XLSX/XLS), o sistema
detecta a coluna geográfica e gera mapa coroplético do Brasil por UF, região ou município:
imagem estática (Matplotlib) ou mapa interativo (Folium).

Modos na tela: **chat com IA** (padrão; `agente.py`), **criar manualmente** (o formulário) e
**Meus mapas** (histórico) e **Tutorial** (galeria dos tipos de mapa). Sidebar também abre Planilhas de exemplo e Enviar feedback.

## Rodar
- Uso normal: `py app.py` (o `python` desta máquina é o 3.11, sem as dependências) → http://localhost:5000. O Flask serve o front já compilado
  de `static/dist/` (porta vem de `PORT`; servidor é o waitress).
- Desenvolver o front: `python app.py` + `npm run dev` em `frontend/` → http://localhost:5173
  (o Vite repassa `/analisar-csv`, `/gerar-mapa*`, `/chat` e `/static` para o Flask).
- Chat com IA precisa de `ANTHROPIC_API_KEY` no ambiente (Render, VPS e local). Sem ela o
  chat responde "A IA não está configurada"; o modo manual funciona normalmente.
- **Mudou algo em `frontend/`? Rode `npm run build` em `frontend/` e commite `static/dist/`.**
  O Render e a VPS não têm Node: eles servem o build que está no Git.
- Planilhas de exemplo (`static/exemplos/`) saem de `py preparar_exemplos.py` (27 capitais, estados, regiões).
- Imagens do Tutorial (`static/guia/*.webp`) saem de `py preparar_guia.py` (passa pela rota `/gerar-mapa`).
  Mudou o visual dos mapas ou um item de `GUIA` (Guia.jsx)? Rode de novo; o `id` do item = nome da imagem.
- Trocou os shapefiles do IBGE de ano → `python preparar_geodata.py` regenera `geodata/*.parquet`.

## Deploy
- **Render**: `render.yaml` (plano free, `startCommand: python app.py`). Deploy = push no master.
- **VPS Windows**: serviço NSSM `MapaCNM`. `scratch_deploy_vps.ps1` roda **dentro da VPS**
  (stop → git pull → pip install → start); `scratch_listar_nssm.ps1` lista os serviços NSSM.

## Fluxo das rotas (app.py)
| Rota | O que faz |
|---|---|
| `/` | entrega `static/dist/index.html` (o app React) |
| `/analisar-csv` | lê a planilha, lista abas, detecta coluna geo (`_detectar_geo`) e colunas |
| `/gerar-mapa` | mapa estático (`_gerar_choropleth_csv` → `_renderizar`, Matplotlib); com `exportar=true` devolve o arquivo PNG/SVG |
| `/gerar-mapa-camadas` | editor de layout: mesmo mapa, mas mapa e legenda em PNGs separados + a caixa de cada um (`_gerar_camadas`) |
| `/gerar-mapa-html` | mapa interativo Folium (import do folium é tardio, dentro da rota) |
| `/chat/planilha` | salva a planilha do chat numa pasta temporária (6 h) e devolve um id |
| `/chat` | roda o agente (`agente.responder`) com histórico + id da planilha + config do mapa na tela; responde em partes (NDJSON): `progresso` a cada etapa do agente, depois `fim` ou `erro` |
| `/feedback` | 👍/👎 dos mapas do chat e feedback geral → uma linha em `feedback/feedback.jsonl` (fora do Git; no Render some a cada deploy) |

## Agente de IA (agente.py)
- Tool Runner do SDK `anthropic` (modelo `MODELO`, hoje `claude-opus-5-5`); tools: `gerar_mapa`,
  `descrever_coluna`, `ver_aba`. O resumo da planilha vai no prompt de sistema.
- O agente só escolhe a **config no formato do front** (`CONFIG_INICIAL`); `config_para_form` é o
  espelho de `montarFormData` (api.js): **mudou um, muda o outro**. Por isso o mapa do chat abre
  em "Ajustar manualmente" e baixa PNG/SVG pelas rotas de sempre.
- app.py injeta as funções do pipeline (`agente.Pipeline`); agente.py não importa app.py.
- Um modelo só, com nome de fachada "Meridiano 1" (Opus). O seletor na caixa do chat (Chat.jsx,
  `MODELOS_IA`) lista só ele; o front não manda o modelo e o servidor usa sempre `agente.MODELO`.
- O histórico vai do front a cada mensagem (só texto); o servidor não guarda conversa.
- Cada mensagem loga no console os tokens gastos (`[agente] ...`).

Filtros de linhas (`filtros` na config: `[{coluna, operador, valor|valores}]`) são aplicados por
`_aplicar_filtros` nas duas rotas de mapa; o agente preenche, o modo manual só mostra e remove
(etapa Dados). Legenda "Nome e valor" (uma linha por área, máx. `LIMITE_NOME_VALOR`) é montada
em `_renderizar` depois do plot.
Ordem das faixas (`ordemLeg` / `ordem_leg`: decrescente (padrão) | crescente) vale para as legendas de
`LEGENDAS_FAIXA` (app.py e AjustesOpcionais.jsx); o agente tem `ordem_legenda`. Legenda com mais de
`LIMITE_LEGENDA_DENTRO` linhas vai para fora do mapa, à direita (sem layout livre).

Fundo e moldura da legenda (`corFundo` / `cor_fundo`, `bordaLeg` / `borda_leg`: '' = cinza padrão,
'none' = sem): aplicados no fim de `_renderizar`, depois do layout (que recria a legenda). Cores passam
por `_cor_valida`. Só valem para a imagem (Matplotlib); o mapa interativo (Folium) ignora.

Editor de layout (`EditorLayout.jsx`, botão "Editar layout" no modo manual e em cada mapa do chat):
`layout` na config = `{mapa?, legenda?}` com caixas `[x, y, w, h]` em fração do quadro (y de cima).
`_aplicar_layout` encaixa o eixo do mapa (com título) e a legenda nelas. Redimensionar a legenda
muda o tamanho da letra. Com layout, a imagem sai do quadro inteiro, sem recorte `tight`.
Escolher um canto da legenda (manual ou `posicao_legenda` do agente) desfaz a legenda livre.

Rótulos (`rotulos`: sigla | nome | sigla_valor; seção "Nomes no mapa" e parâmetro do agente):
`_desenhar_rotulos` escreve no `representative_point()` de cada área, só em UF e região (região
mostra sempre o nome). No chat, mapa por UF sai com `sigla` por padrão (primeiro mapa ou quando o
nível vira UF; `gerar_mapa` em agente.py). A cor do texto vem do pixel já pintado embaixo do ponto (claro → preto).

Leitura de planilha: `_ler_csv` → `_detectar_linha_cabecalho` (cabeçalho fora da linha 1)
→ `_limpar_colunas_vazias` → `_tratar_numeros_br` (vírgula decimal, ponto de milhar).

## Front (frontend/src)
| Arquivo | Papel |
|---|---|
| `App.jsx` | modo (chat/manual), estado do modo manual (config, arquivo, resultado), gerar/baixar, atalhos |
| `componentes/Chat.jsx` | chat com a IA: anexo, mensagens, mapa na resposta, 👍/👎, "Ajustar manualmente". `TextoFormatado.jsx` mostra o markdown simples da IA (sem innerHTML) |
| `componentes/Guia.jsx` | "Tutorial": galeria por grupo; "Experimentar" abre conversa nova com a planilha de exemplo e o pedido (`Chat.experimentar`) |
| `historico.js` + `componentes/MeusMapas.jsx` | "Meus mapas": últimos 30 mapas (chat e manual) no IndexedDB do navegador, com a planilha, para baixar/ajustar depois |
| `componentes/Modal.jsx`, `Feedback.jsx`, `PlanilhasExemplo.jsx` | modal base, feedback e download dos modelos de planilha |
| `api.js` | `CONFIG_INICIAL` e chamadas ao Flask. **Nomes dos campos = os que `_extrair_params` lê** |
| `dados.js` | paletas, cores, fontes, UFs, prévias de legenda |
| `componentes/` | `EtapaPlanilha`, `EtapaDados`, `EtapaAparencia`, `AjustesOpcionais` (linhas/legenda/título), `RodapeGerar`, `AreaMapa`, `Tutorial`, `ModalAjuda`, `Basicos` |
| `ajuda/*.html` | conteúdo estático dos modais de ajuda (renderizado como HTML) |
| `estilos.css` | todo o CSS (cores CNM: `--blue #003DA5`); Bootstrap 5 + ícones vêm do npm |

- Tela: etapas numeradas (Planilha → Dados → Aparência) + ajustes opcionais recolhíveis;
  Gerar mapa fixo no rodapé com linha de status; downloads no cabeçalho do mapa, ativos só
  com mapa na tela. **Não mudar as cores** (pedido do usuário).
- Baixar PNG/SVG usa a config do mapa que está na tela (`resultado.config`), não a do formulário.

## Pegadinhas técnicas
- Geometria: `get_gdf()` prefere `geodata/<nivel>.parquet` (~7 MB, <1 s) e só cai no
  shapefile bruto (`shapefiles/`, ~336 MB, ~25 s) se o parquet não existir. Shapefiles
  **não vão para o Git**; os parquets vão.
- Tolerância de simplificação (`SIMPLIFY_TOL`) é aplicada ao gerar o parquet: mudou a
  tolerância → rodar `preparar_geodata.py` de novo.
- `preaquecer()` carrega UF e município em thread no start; `_gdf_lock` evita carga dupla.
- Merge com shapefile cria NaN e vira int em float (0 → 0.0): categorias passam por `_fmt_cat`.
- Comparar nomes de lugar sempre via `normalizar()` (minúsculo, sem acento).
- `MAX_CONTENT_LENGTH` = 300 MB (planilhas grandes de município).
- Natural Breaks é aleatório: a legenda classifica uma vez com semente fixa e reusa os cortes
  para pintar e contar (senão os números da legenda não batem com as cores).
- npm: Vite fixado na 7.x (a 8.x depende do `rolldown`, que deu 404 no registry em out/2026).
- Windows PowerShell 5.1: mensagem de commit com aspas quebra o `git commit -m`; usar `-F arquivo`.

## Economia de contexto
- **Nunca** ler/buscar em `shapefiles/`, `geodata/`, `__pycache__/`, `.claude/worktrees/`,
  `frontend/node_modules/`, `static/dist/` nem `*.png`.
- `app.py` (~1.200 linhas): achar o trecho com Grep e ler por offset/limit.
- Buscas amplas ("onde X é usado?") → agente `explorador` (Haiku), que devolve só o resumo.
- Mudanças visuais/novas telas → skill `frontend-design`, em componentes React.
- Código e comentários em português, seguindo o estilo existente.
