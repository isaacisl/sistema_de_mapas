# CNM Sistema de Mapas

Aplicação web da CNM (Confederação Nacional de Municípios) que transforma uma planilha em
**mapa coroplético do Brasil** — áreas pintadas de acordo com um valor — por **estado (UF)**,
**região** ou **município**.

O usuário sobe uma planilha (CSV, XLSX ou XLS); o sistema descobre sozinho qual coluna tem a
localização e gera o mapa como imagem (PNG/SVG para relatórios) ou como mapa interativo (HTML).

---

## Sumário

1. [O que o sistema faz](#o-que-o-sistema-faz)
2. [Arquitetura](#arquitetura)
3. [Como rodar](#como-rodar)
4. [Estrutura de pastas](#estrutura-de-pastas)
5. [Como um mapa é gerado](#como-um-mapa-é-gerado)
6. [API (rotas do Flask)](#api-rotas-do-flask)
7. [Agente de IA](#agente-de-ia)
8. [Front-end (React)](#front-end-react)
9. [Dados geográficos](#dados-geográficos)
10. [Scripts de preparação](#scripts-de-preparação)
11. [Deploy](#deploy)
12. [Tarefas comuns](#tarefas-comuns)
13. [Problemas conhecidos e cuidados](#problemas-conhecidos-e-cuidados)

---

## O que o sistema faz

A tela tem quatro modos, escolhidos na barra lateral:

| Modo | Para quê |
|---|---|
| **Criar com IA** (padrão) | Chat: o usuário anexa a planilha e pede o mapa em português ("mapa da população por estado, tons de azul"). A IA escolhe colunas, filtros, cores e legenda. |
| **Criar manualmente** | Formulário em três etapas — **Planilha → Dados → Aparência** — mais ajustes opcionais (linhas de divisa, legenda, título, nomes no mapa). |
| **Meus mapas** | Histórico dos últimos 30 mapas, guardado no navegador do usuário (IndexedDB), com a planilha, para baixar ou ajustar depois. |
| **Tutorial** | Galeria dos tipos de mapa; o botão "Experimentar" abre o chat com uma planilha de exemplo e o pedido já prontos. |

A barra lateral também abre **Planilhas de exemplo** (modelos para baixar) e **Enviar feedback**.

Recursos principais:

- **Detecção automática** da coluna geográfica (sigla de UF, nome de região, nome do município
  com UF, código IBGE) e de cabeçalho fora da primeira linha.
- **Números no padrão brasileiro** (vírgula decimal, ponto de milhar) são convertidos sozinhos.
- **Agregação** dos valores por área (soma, média, máximo, mínimo ou contagem de linhas).
- **Dois tipos de visualização**: por valor (`calorico`, escala de cor contínua ou em faixas) e
  por categoria (`categorico`, uma cor para cada categoria).
- **Escala de cor** linear ou logarítmica; legendas em faixas (Natural Breaks, Quantis,
  Intervalos iguais, Faixa e Contagem), "Nome e valor" ou sem legenda.
- **Filtros de linhas** (ex.: só municípios do Nordeste com população > 50 mil) e **foco
  geográfico** (mostrar só uma UF ou região).
- **Nomes no mapa** (sigla, nome ou sigla + valor) para UF e região.
- **Editor de layout**: arrastar e redimensionar mapa e legenda no quadro.
- **Exportação** em PNG (300 dpi) ou SVG; mapa interativo via Folium.

---

## Arquitetura

```
┌───────────────────────────┐        ┌──────────────────────────────────────────┐
│  Front-end (React + Vite) │  HTTP  │  Back-end (Python / Flask, só API)        │
│  frontend/src             │ ─────▶ │  app.py                                   │
│                           │        │   ├─ leitura e limpeza da planilha       │
│  build → static/dist/     │ ◀───── │   ├─ junção com a malha do IBGE (GeoPandas)│
│  (servido pelo Flask)     │  JSON  │   ├─ desenho: Matplotlib (PNG/SVG)        │
└───────────────────────────┘ /PNG   │   └─ interativo: Folium (HTML)            │
                                     │  agente.py — chat com IA (Anthropic API)  │
                                     └──────────────────────────────────────────┘
```

- **Back-end**: 100% Python. Flask expõe as rotas; o servidor de produção é o `waitress`.
- **Front-end**: React 19 + Vite 7, Bootstrap 5 e Bootstrap Icons.
- Em produção **não há Node**: o Flask entrega o front já compilado, que fica versionado em
  `static/dist/`.
- O agente de IA (`agente.py`) **não desenha** nada: ele só escolhe a configuração do mapa, no
  mesmo formato que o formulário manual usa, e chama o mesmo pipeline de desenho.

---

## Como rodar

### Pré-requisitos

- **Python 3.12** com as dependências de `requirements.txt`.
  Nesta máquina, use `py` (o `python` padrão é o 3.11 sem as dependências).
- **Node.js** — só para mexer no front-end.
- **`ANTHROPIC_API_KEY`** — só para o chat com IA. Sem ela, o chat responde
  "A IA não está configurada" e o modo manual funciona normalmente.

### Uso normal (front já compilado)

```cmd
py -m pip install -r requirements.txt
py app.py
```

Abra http://localhost:5000. A porta pode ser trocada com a variável `PORT`.

Para ativar o chat com IA na sessão atual do cmd:

```cmd
set ANTHROPIC_API_KEY=sua-chave-aqui
py app.py
```

### Desenvolvendo o front-end

Dois terminais:

```cmd
py app.py
```

```cmd
cd frontend
npm install
npm run dev
```

Abra http://localhost:5173. O Vite recarrega a tela a cada alteração e repassa para o Flask
(porta 5000) as chamadas `/analisar-csv`, `/gerar-mapa*`, `/chat`, `/feedback` e `/static`.

> **Mudou algo em `frontend/`?** Antes de commitar, rode `npm run build` dentro de `frontend/`
> e inclua `static/dist/` no commit. O Render e a VPS servem o build que está no Git.

---

## Estrutura de pastas

```
.
├── app.py                 # Flask: rotas, leitura de planilha, pipeline do mapa
├── agente.py              # chat com IA (Tool Runner do SDK anthropic)
├── requirements.txt       # dependências Python
├── render.yaml            # configuração do deploy no Render
├── preparar_geodata.py    # shapefiles do IBGE → geodata/*.parquet
├── preparar_exemplos.py   # gera static/exemplos/ (planilhas modelo)
├── preparar_guia.py       # gera static/guia/*.webp (imagens do Tutorial)
├── scratch_deploy_vps.ps1 # atualização na VPS Windows (roda dentro da VPS)
├── scratch_listar_nssm.ps1# lista os serviços NSSM da VPS
├── geodata/               # malhas simplificadas (GeoParquet, ~7 MB) — versionado
├── shapefiles/            # shapefiles brutos do IBGE (~336 MB) — NÃO versionado
├── feedback/              # feedback.jsonl dos usuários — NÃO versionado
├── static/
│   ├── dist/              # build do front (gerado por npm run build) — versionado
│   ├── exemplos/          # planilhas de exemplo
│   └── guia/              # imagens do Tutorial
└── frontend/
    ├── vite.config.js
    └── src/
        ├── App.jsx        # modos, estado do modo manual, gerar/baixar
        ├── api.js         # CONFIG_INICIAL e chamadas ao Flask
        ├── dados.js       # paletas, cores, fontes, UFs
        ├── historico.js   # "Meus mapas" (IndexedDB)
        ├── estilos.css    # todo o CSS (cores CNM)
        ├── ajuda/         # textos dos modais de ajuda (HTML)
        └── componentes/   # telas e partes da interface
```

---

## Como um mapa é gerado

```
planilha
  │  _ler_csv
  │    ├─ _detectar_linha_cabecalho   (cabeçalho fora da linha 1)
  │    ├─ _limpar_colunas_vazias
  │    └─ _tratar_numeros_br          (1.234,56 → 1234.56)
  ▼
_detectar_geo            → nível (uf | regiao | municipio) e coluna de localização
  ▼
_aplicar_filtros         → filtros de linhas da config
  ▼
_gerar_choropleth_csv    → agrega por área e junta com a malha (get_gdf)
  ▼
_renderizar              → Matplotlib: cores, legenda, título, rótulos, layout
  ▼
PNG/SVG  (ou Folium → HTML, na rota /gerar-mapa-html)
```

Pontos importantes:

- Nomes de lugar são sempre comparados via `normalizar()` (minúsculo, sem acento).
- A junção com a malha pode criar valores vazios e transformar inteiros em decimais
  (0 → 0.0); categorias passam por `_fmt_cat` para corrigir isso.
- **Natural Breaks** é aleatório: a legenda classifica uma vez com semente fixa e reaproveita
  os cortes para pintar e contar, para os números da legenda baterem com as cores.
- Legenda com mais de `LIMITE_LEGENDA_DENTRO` (10) linhas vai para fora do mapa, à direita.
  A legenda "Nome e valor" aceita no máximo `LIMITE_NOME_VALOR` (30) áreas.

---

## API (rotas do Flask)

Todas recebem `multipart/form-data` (planilha + campos da configuração), exceto `/chat` e
`/feedback`, que recebem JSON. Erros voltam como `{"erro": "mensagem"}`.

| Rota | Método | O que faz |
|---|---|---|
| `/` | GET | Entrega o app React (`static/dist/index.html`). |
| `/analisar-csv` | POST | Lê a planilha, lista as abas, detecta a coluna geográfica e devolve as colunas. |
| `/gerar-mapa` | POST | Mapa estático (Matplotlib). Com `exportar=true`, devolve o arquivo PNG/SVG em 300 dpi. |
| `/gerar-mapa-camadas` | POST | Para o editor de layout: mapa e legenda em PNGs separados + a caixa de cada um. |
| `/gerar-mapa-html` | POST | Mapa interativo (Folium); devolve `{"html": ...}`. |
| `/chat/planilha` | POST | Guarda a planilha do chat numa pasta temporária (válida por 6 h) e devolve um id. |
| `/chat` | POST | Roda o agente. Responde em partes (NDJSON): eventos `progresso` e, no fim, `fim` (texto + mapa) ou `erro`. |
| `/feedback` | POST | Grava 👍/👎 e comentários em `feedback/feedback.jsonl`. |

Os nomes dos campos aceitos estão em `_extrair_params` (app.py) e precisam bater com os de
`CONFIG_INICIAL` / `montarFormData` em `frontend/src/api.js`. Os principais:

| Campo | Exemplo | Significado |
|---|---|---|
| `nivel` | `uf`, `regiao`, `municipio` | Nível geográfico |
| `col_geo`, `col_valor` | nomes de colunas | Coluna de localização e coluna de valor |
| `agregacao` | `sum`, `mean`, `max`, `min`, `count` | Como juntar várias linhas da mesma área |
| `tipo_viz` | `calorico`, `categorico` | Por valor ou por categoria |
| `palette` | `Blues`, `YlOrRd` … | Paleta de cores |
| `escala_cor` | `linear`, `log` | Distribuição das cores |
| `tipo_legenda` | `Natural Breaks`, `Quantiles` … | Tipo de legenda |
| `ordem_leg` | `decrescente`, `crescente` | Ordem das faixas na legenda |
| `filtro_uf`, `filtro_regiao` | `PE`, `Nordeste` | Foco geográfico |
| `filtros` | JSON | Filtros de linhas: `[{coluna, operador, valor\|valores}]` |
| `rotulos` | `sigla`, `nome`, `sigla_valor` | Nomes escritos sobre as áreas (UF e região) |
| `layout` | JSON | Caixas `{mapa, legenda}` do editor de layout |
| `exportar`, `formato_export` | `true`, `png`/`svg` | Baixar o arquivo final |

---

## Agente de IA

Arquivo `agente.py`. Usa o **Tool Runner** do SDK `anthropic` com o modelo definido em
`MODELO` (na tela aparece com o nome de fachada **"Meridiano 1"**).

- O resumo da planilha (colunas, tipos, exemplos) vai no prompt de sistema.
- Ferramentas disponíveis ao modelo:
  - `gerar_mapa` — escolhe a configuração e desenha o mapa;
  - `descrever_coluna` — estatísticas e valores de uma coluna;
  - `ver_aba` — troca a aba da planilha.
- A configuração produzida pelo agente está **no mesmo formato do front** (`CONFIG_INICIAL`).
  Por isso todo mapa do chat pode ser aberto em "Ajustar manualmente" e baixado pelas rotas
  normais. `config_para_form` (agente.py) espelha `montarFormData` (api.js): **mudou um, mude
  o outro**.
- `app.py` injeta as funções do pipeline (`agente.Pipeline`); `agente.py` não importa `app.py`
  (evita duplicar o cache das geometrias).
- O servidor **não guarda conversas**: o front manda o histórico (só texto) a cada mensagem;
  vão no máximo `MAX_HISTORICO` mensagens e `MAX_RODADAS` chamadas de ferramenta por resposta.
- Cada mensagem registra no console os tokens e o custo estimado (linhas `[agente] ...`).

---

## Front-end (React)

| Arquivo | Papel |
|---|---|
| `App.jsx` | Modo ativo, estado do modo manual (config, arquivo, resultado), gerar/baixar, atalhos |
| `componentes/Chat.jsx` | Chat com a IA: anexo, mensagens, mapa na resposta, 👍/👎, "Ajustar manualmente" |
| `componentes/TextoFormatado.jsx` | Mostra o markdown simples da IA (sem `innerHTML`) |
| `componentes/EtapaPlanilha.jsx`, `EtapaDados.jsx`, `EtapaAparencia.jsx` | As três etapas do modo manual |
| `componentes/AjustesOpcionais.jsx` | Linhas de divisa, legenda, título, nomes no mapa |
| `componentes/EditorLayout.jsx` | Editor de layout (mapa e legenda arrastáveis) |
| `componentes/AreaMapa.jsx`, `RodapeGerar.jsx` | Área do mapa e botão "Gerar mapa" fixo no rodapé |
| `componentes/Guia.jsx`, `Tutorial.jsx` | Galeria de tipos de mapa |
| `componentes/MeusMapas.jsx` + `historico.js` | Histórico no IndexedDB |
| `componentes/Modal.jsx`, `ModalAjuda.jsx`, `Feedback.jsx`, `PlanilhasExemplo.jsx` | Modais |
| `api.js` | `CONFIG_INICIAL` e chamadas ao Flask |
| `dados.js` | Paletas, cores, fontes, UFs, prévias de legenda |
| `estilos.css` | Todo o CSS. Cor principal CNM: `--blue #003DA5` |

Regras de interface:

- **Não mudar as cores** da identidade CNM.
- Os botões de download usam a configuração **do mapa que está na tela** (`resultado.config`),
  não a do formulário — assim o arquivo baixado é igual ao que o usuário vê.

---

## Dados geográficos

- Fonte: malhas territoriais do **IBGE 2025** (`BR_Pais_2025`, `BR_UF_2025`,
  `BR_Municipios_2025`), em `shapefiles/<nome>/<nome>.shp`.
- Os shapefiles brutos (~336 MB) **não vão para o Git**. O app usa os arquivos
  `geodata/<nivel>.parquet` (~7 MB no total), já reprojetados para EPSG:4326 e simplificados.
- `get_gdf()` carrega o parquet em menos de 1 s; só cai no shapefile (~25 s) se o parquet não
  existir.
- Ao iniciar, `preaquecer()` carrega UF e município em segundo plano, para o primeiro mapa não
  esperar.
- A simplificação das geometrias (`SIMPLIFY_TOL`, `TOL_PADRAO`) é aplicada ao gerar o parquet.

---

## Scripts de preparação

| Script | Quando rodar | O que gera |
|---|---|---|
| `py preparar_geodata.py` | Trocou os shapefiles de ano ou mudou a tolerância de simplificação | `geodata/*.parquet` |
| `py preparar_exemplos.py` | Quer atualizar as planilhas modelo | `static/exemplos/` (`exemplo_municipios.csv`, `exemplo_estados.csv`, `exemplo_regioes.csv` — códigos e nomes reais do IBGE, valores fictícios) |
| `py preparar_guia.py` | Mudou o visual dos mapas ou um item de `GUIA` (Guia.jsx) | `static/guia/*.webp` — o `id` do item é o nome da imagem |

---

## Deploy

### Render

- Configurado em `render.yaml` (plano free, Python 3.12.7, `startCommand: python app.py`).
- **Deploy = push na branch `master`.**
- Defina `ANTHROPIC_API_KEY` nas variáveis de ambiente do serviço.
- Atenção: no plano free o disco é apagado a cada deploy/reinício, então o
  `feedback/feedback.jsonl` some.

### VPS Windows

- O app roda como serviço **NSSM** chamado `MapaCNM`.
- Para atualizar, **dentro da VPS**, como Administrador, na pasta do repositório:

  ```powershell
  .\scratch_deploy_vps.ps1
  ```

  O script para o serviço, faz `git pull`, roda `pip install -r requirements.txt` e sobe o
  serviço de novo.
- `scratch_listar_nssm.ps1` lista os serviços NSSM instalados.
- `ANTHROPIC_API_KEY` precisa estar no ambiente do serviço NSSM.

---

## Tarefas comuns

| Quero… | Faça |
|---|---|
| Mudar algo na tela | Edite `frontend/src`, teste com `npm run dev`, rode `npm run build` e commite `static/dist/` |
| Adicionar um campo de configuração | Inclua em `CONFIG_INICIAL`/`montarFormData` (api.js), em `_extrair_params` (app.py) e em `config_para_form` + parâmetros de `gerar_mapa` (agente.py) |
| Adicionar um tipo de mapa ao Tutorial | Novo item em `GUIA` (Guia.jsx) e exemplo em `EXEMPLOS` (preparar_guia.py); rode `py preparar_guia.py` |
| Atualizar a malha do IBGE | Coloque os novos shapefiles em `shapefiles/`, ajuste `SHP_NOMES` (app.py) e rode `py preparar_geodata.py` |
| Trocar o modelo de IA | Mude `MODELO` e `PRECOS_USD` em agente.py |
| Ler o feedback dos usuários | `feedback/feedback.jsonl` (uma avaliação por linha) |

---

## Problemas conhecidos e cuidados

- **`python` x `py`**: nesta máquina o `python` é o 3.11 sem as dependências; use `py`.
- **Vite fixado na 7.x**: a 8.x depende do `rolldown`, que deu erro 404 no registro do npm
  (out/2026).
- **Commit pelo Windows PowerShell 5.1**: mensagem com aspas quebra o `git commit -m`; use
  `git commit -F arquivo.txt`.
- **Planilhas grandes**: o limite de upload é 300 MB (`MAX_CONTENT_LENGTH`).
- **Front desatualizado em produção**: quase sempre é `static/dist/` que não foi recompilado
  e commitado.
