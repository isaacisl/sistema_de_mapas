import os
import io
import json
import threading
import re
import queue
import time
import unicodedata
import base64

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.patches import Patch
from flask import Flask, request, jsonify, send_file, send_from_directory
from werkzeug.datastructures import FileStorage
import anthropic

import agente

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024

BASE_DIR = os.path.dirname(__file__)
SHP_DIR  = os.path.join(BASE_DIR, "shapefiles")
GEO_DIR  = os.path.join(BASE_DIR, "geodata")
DIST_DIR = os.path.join(BASE_DIR, "static", "dist")

# Nomes dos shapefiles originais do IBGE, por nível.
SHP_NOMES = {
    "pais":      "BR_Pais_2025",
    "uf":        "BR_UF_2025",
    "municipio": "BR_Municipios_2025",
}

# Tolerância de simplificação de geometria, por nível.
SIMPLIFY_TOL = {"municipio": 0.005}
TOL_PADRAO   = 0.001

_gdf      = {}
_gdf_lock = threading.Lock()


def ler_shapefile(nivel: str) -> gpd.GeoDataFrame:
    """Lê o shapefile bruto do IBGE, reprojeta e simplifica a geometria."""
    nome = SHP_NOMES[nivel]
    shp  = os.path.join(SHP_DIR, nome, f"{nome}.shp")
    gdf  = gpd.read_file(shp, encoding="utf-8").to_crs("EPSG:4326")
    tol  = SIMPLIFY_TOL.get(nivel, TOL_PADRAO)
    gdf["geometry"] = gdf["geometry"].simplify(tol, preserve_topology=True)
    return gdf


def get_gdf(nivel: str) -> gpd.GeoDataFrame:
    if nivel not in _gdf:
        with _gdf_lock:
            if nivel not in _gdf:
                # Preferimos o GeoParquet pré-simplificado (gerado por
                # preparar_geodata.py): são ~7 MB no total contra 336 MB de
                # shapefiles, e carrega em menos de 1 s em vez de ~25 s.
                pq = os.path.join(GEO_DIR, f"{nivel}.parquet")
                if os.path.exists(pq):
                    print(f"Carregando geodata {nivel} (parquet)...")
                    gdf = gpd.read_parquet(pq)
                else:
                    print(f"Carregando shapefile {nivel}...")
                    gdf = ler_shapefile(nivel)
                _gdf[nivel] = gdf
                print(f"  -> {len(gdf)} feicoes carregadas")
    return _gdf[nivel]


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s).strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _fmt_cat(v):
    """Formata valor categórico como string. Números inteiros representados como
    float (ex.: 0.0, 1.0) — comum após merge com o shapefile, que introduz NaN e
    força o pandas a converter a coluna inteira para float — voltam a "0", "1"."""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


# ── Rotas ──────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    # Front em React (pasta frontend/), compilado com `npm run build` para static/dist.
    if not os.path.exists(os.path.join(DIST_DIR, "index.html")):
        return ("Front não compilado: rode `npm install` e `npm run build` dentro de frontend/.", 500)
    return send_from_directory(DIST_DIR, "index.html")


@app.route("/analisar-csv", methods=["POST"])
def analisar_csv():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Nenhum arquivo enviado"}), 400
    sheet_name = request.form.get("sheet_name") or None
    # Descobre abas antes de ler (precisa dos bytes brutos)
    nome = arquivo.filename.lower()
    raw_peek = arquivo.read()
    abas = _listar_abas(raw_peek, nome)
    aba_atual = sheet_name if sheet_name in abas else (abas[0] if abas else None)
    arquivo.seek(0)  # rebobina para _ler_csv poder ler novamente
    try:
        df = _ler_csv(arquivo, sheet_name=aba_atual)
        df = _tratar_numeros_br(df)
    except Exception as e:
        return jsonify({"erro": f"Erro ao ler arquivo: {e}"}), 400

    try:
        resumo = _resumo_planilha(df)
        resumo.update(abas=abas, aba_atual=aba_atual)
        return jsonify(resumo)
    except Exception as e:
        return jsonify({"erro": f"Erro ao processar arquivo: {e}"}), 400


def _resumo_planilha(df):
    """Colunas, tipos, amostra e coluna geo detectada. Usado pelo modo manual e pelo agente."""
    nivel_detectado, col_geo = _detectar_geo(df)
    valores_unicos = {}
    for col in df.columns:
        try:
            unicos = df[col].dropna().unique()
            if len(unicos) <= 50:
                valores_unicos[col] = [_fmt_cat(v) for v in unicos]
        except Exception:
            pass
    amostra = []
    try:
        amostra = [
            {k: (v if isinstance(v, (str, int, float, bool)) or v is None else str(v))
             for k, v in row.items()}
            for row in df.head(3).fillna("").to_dict(orient="records")
        ]
    except Exception:
        pass
    return {
        "colunas":         df.columns.tolist(),
        "numericas":       df.select_dtypes("number").columns.tolist(),
        "nivel_detectado": nivel_detectado,
        "col_geo":         col_geo,
        "total_linhas":    len(df),
        "amostra":         amostra,
        "valores_unicos":  valores_unicos,
    }



@app.route("/gerar-mapa-html", methods=["POST"])
def gerar_mapa_html():
    import folium
    import branca.colormap as cm

    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Nenhum arquivo enviado"}), 400

    col_geo   = request.form.get("col_geo", "")
    col_valor = request.form.get("col_valor", "")
    if not col_geo:
        return jsonify({"erro": "Selecione a coluna de localização"}), 400

    try:
        df = _ler_csv(arquivo, sheet_name=request.form.get("sheet_name") or None)
        df = _tratar_numeros_br(df)
    except Exception as e:
        return jsonify({"erro": f"Erro ao ler arquivo: {e}"}), 400

    params = _extrair_params(request.form)
    params["col_geo"]   = col_geo
    params["col_valor"] = col_valor
    tile_layer = request.form.get("tile_layer", "urbano")

    nivel     = params["nivel"]
    agregacao = params["agregacao"]

    try:
        df = _aplicar_filtros(df, params.pop("filtros", None))
        gdf = get_gdf("uf" if nivel == "regiao" else nivel).copy()
        if nivel == "regiao":
            gdf["_dk"] = gdf["NM_REGIAO"].apply(normalizar)
            gdf = gdf.dissolve(by="_dk", aggfunc="first").reset_index()

        chaves = {
            "uf":        ["SIGLA_UF", "NM_UF", "CD_UF"],
            "municipio": ["NM_MUN", "CD_MUN"],
            "regiao":    ["NM_REGIAO"],
        }[nivel]

        def _limpar_ibge(v):
            try:    return str(int(float(v))).strip()
            except: return str(v).strip()

        df["_csv_norm"] = df[col_geo].apply(_limpar_ibge).apply(normalizar)
        chaves = _usar_nome_uf(df, col_geo, gdf, nivel) or chaves

        if nivel == "uf":
            sample = [s for s in df["_csv_norm"].dropna().unique() if str(s).strip() != ""][:20]
            if sample and all(s.isdigit() and 6 <= len(s) <= 8 for s in sample):
                df["_csv_norm"] = df[col_geo].apply(
                    lambda x: normalizar(str(int(float(x)))[:2]) if pd.notna(x) and str(x).strip() != "" else ""
                )

        melhor_chave, melhor_taxa = None, 0.0
        for chave in chaves:
            if chave not in gdf.columns: continue
            gdf_vals = set(gdf[chave].astype(str).str.strip().apply(normalizar))
            csv_vals = set(df["_csv_norm"].dropna().unique())
            taxa = len(csv_vals & gdf_vals) / max(len(csv_vals), 1)
            if taxa > melhor_taxa:
                melhor_taxa, melhor_chave = taxa, chave

        if not melhor_chave or melhor_taxa == 0:
            raise ValueError(f"Nenhum valor da coluna '{col_geo}' bateu com o shapefile de '{nivel}'.")

        gdf["_key_norm"] = gdf[melhor_chave].astype(str).str.strip().apply(normalizar)

        if col_valor and col_valor in df.columns and agregacao != "count":
            df[col_valor] = pd.to_numeric(df[col_valor], errors="coerce")
            agg_fn = {"sum": "sum", "mean": "mean", "max": "max", "min": "min"}.get(agregacao, "sum")
            dados = df.groupby("_csv_norm")[col_valor].agg(agg_fn).reset_index()
        else:
            dados = df.groupby("_csv_norm").size().reset_index(name="valor")
            col_valor = "valor"

        dados.columns = ["_key_norm", "valor"]
        merged = gdf.merge(dados, on="_key_norm", how="left")
        merged["valor"] = pd.to_numeric(merged["valor"], errors="coerce")
        merged = _filtrar(merged, params["filtro_uf"], params["filtro_regiao"])
        merged = merged[merged.geometry.notna() & ~merged.geometry.is_empty].copy()

        if len(merged) == 0:
            raise ValueError("Nenhuma geometria válida após filtros.")

        # Nome da coluna de label para tooltip
        nome_label = next((c for c in ["NM_MUN", "NM_UF", "NM_REGIAO", "SIGLA_UF"] if c in merged.columns), "_key_norm")

        vmin = float(merged["valor"].dropna().min())
        vmax = float(merged["valor"].dropna().max())

        palette_map = {
            "Blues":    ["#eff3ff","#bdd7e7","#6baed6","#2171b5","#084594"],
            "Reds":     ["#fee5d9","#fcae91","#fb6a4a","#de2d26","#a50f15"],
            "Greens":   ["#edf8e9","#bae4b3","#74c476","#31a354","#006d2c"],
            "Oranges":  ["#fff5eb","#fdd0a2","#fdae6b","#e6550d","#a63603"],
            "Purples":  ["#f2f0f7","#cbc9e2","#9e9ac8","#756bb1","#54278f"],
            "YlOrRd":   ["#ffffb2","#fecc5c","#fd8d3c","#f03b20","#bd0026"],
            "YlGnBu":   ["#ffffcc","#a1dab4","#41b6c4","#2c7fb8","#253494"],
            "RdPu":     ["#feebe2","#fbb4b9","#f768a1","#c51b8a","#7a0177"],
            "viridis":  ["#440154","#31688e","#35b779","#fde725","#fde725"],
            "plasma":   ["#0d0887","#7e03a8","#cc4778","#f89540","#f0f921"],
            "coolwarm": ["#3b4cc0","#6688ee","#dddddd","#ee8866","#b40426"],
            "RdYlGn":   ["#d73027","#fc8d59","#fee08b","#91cf60","#1a9850"],
        }
        palette_id = params.get("palette", "Blues")
        colors = palette_map.get(palette_id, palette_map["Blues"])
        colormap = cm.LinearColormap(colors, vmin=vmin, vmax=vmax, caption=col_valor)

        bounds = merged.total_bounds
        center_lat = (bounds[1] + bounds[3]) / 2
        center_lon = (bounds[0] + bounds[2]) / 2

        # Cria o mapa sem tile padrão para controlar os nomes manualmente
        m = folium.Map(location=[center_lat, center_lon], zoom_start=4, tiles=None)

        tile_urbano = folium.TileLayer(
            tiles="OpenStreetMap",
            name="Urbano",
        )
        tile_satelite = folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Tiles &copy; Esri",
            name="Satélite",
        )

        # Adiciona o tile não-selecionado primeiro, depois o selecionado (fica ativo por cima)
        if tile_layer == "satelite":
            tile_urbano.add_to(m)
            tile_satelite.add_to(m)
        else:
            tile_satelite.add_to(m)
            tile_urbano.add_to(m)

        geojson_data = merged[[nome_label, "valor", "geometry"]].to_json()

        folium.GeoJson(
            geojson_data,
            style_function=lambda feature: {
                "fillColor": colormap(feature["properties"]["valor"])
                             if feature["properties"]["valor"] is not None
                             else "#d9d9d9",
                "color": "#333",
                "weight": 0.5,
                "fillOpacity": 0.75,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=[nome_label, "valor"],
                aliases=["Área:", col_valor + ":"],
                localize=True,
            ),
        ).add_to(m)

        colormap.add_to(m)
        folium.LayerControl(collapsed=False).add_to(m)

        html_content = m._repr_html_()
        return jsonify({"html": html_content})

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"erro": str(e)}), 500


@app.route("/gerar-mapa", methods=["POST"])
def gerar_mapa():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Nenhum arquivo enviado"}), 400

    col_geo   = request.form.get("col_geo", "")
    col_valor = request.form.get("col_valor", "")
    if not col_geo:
        return jsonify({"erro": "Selecione a coluna de localização"}), 400

    try:
        df = _ler_csv(arquivo, sheet_name=request.form.get("sheet_name") or None)
        df = _tratar_numeros_br(df)
    except Exception as e:
        return jsonify({"erro": f"Erro ao ler arquivo: {e}"}), 400

    params = _extrair_params(request.form)
    params["col_geo"]   = col_geo
    params["col_valor"] = col_valor

    try:
        png, avisos = _gerar_choropleth_csv(df, **params)
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"erro": str(e)}), 500

    fmt = params.get("formato_export", "png")
    if params["exportar"]:
        if fmt == "svg":
            return send_file(io.BytesIO(png), mimetype="image/svg+xml",
                             as_attachment=True, download_name="mapa_cnm.svg")
        return send_file(io.BytesIO(png), mimetype="image/png",
                         as_attachment=True, download_name="mapa_cnm.png")
    resp = {"imagem": "data:image/png;base64," + base64.b64encode(png).decode()}
    if avisos:
        resp["avisos"] = avisos
    return jsonify(resp)


@app.route("/gerar-mapa-camadas", methods=["POST"])
def gerar_mapa_camadas():
    """Editor de layout: o mesmo mapa de /gerar-mapa, mas com o mapa e a legenda em
    imagens separadas e a posição de cada um no quadro (ver _gerar_camadas)."""
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Nenhum arquivo enviado"}), 400
    try:
        df = _ler_csv(arquivo, sheet_name=request.form.get("sheet_name") or None)
        df = _tratar_numeros_br(df)
    except Exception as e:
        return jsonify({"erro": f"Erro ao ler arquivo: {e}"}), 400

    params = _extrair_params(request.form)
    params["col_geo"]   = request.form.get("col_geo", "")
    params["col_valor"] = request.form.get("col_valor", "")
    params["camadas"]   = True
    try:
        camadas, _ = _gerar_choropleth_csv(df, **params)
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"erro": str(e)}), 500
    return jsonify(camadas)


# ── Chat com IA (lógica do agente em agente.py) ────────────────────────────────
# A planilha é enviada uma vez (/chat/planilha) e fica numa pasta temporária; cada
# mensagem (/chat) manda só o id dela, o histórico do chat e a config do mapa na tela.

_cache_df      = {}   # (caminho, aba) -> DataFrame já lido, para não reler a cada mensagem
_cache_df_lock = threading.Lock()
MAX_CACHE_DF   = 4


def _ler_planilha_salva(caminho, nome, aba):
    chave = (caminho, aba)
    with _cache_df_lock:
        if chave in _cache_df:
            return _cache_df[chave].copy()
    with open(caminho, "rb") as fh:
        df = _ler_csv(FileStorage(stream=fh, filename=nome), sheet_name=aba)
    df = _tratar_numeros_br(df)
    with _cache_df_lock:
        if len(_cache_df) >= MAX_CACHE_DF:
            _cache_df.pop(next(iter(_cache_df)))   # descarta o mais antigo
        _cache_df[chave] = df
    return df.copy()


def _listar_abas_salva(caminho, nome):
    with open(caminho, "rb") as fh:
        return _listar_abas(fh.read(), nome.lower())


def _gerar_png_config(df, config):
    """Gera o PNG a partir da config do front (mesmo caminho do modo manual)."""
    params = _extrair_params(agente.config_para_form(config))
    params["col_geo"]   = config["colGeo"]
    params["col_valor"] = config["colValor"]
    return _gerar_choropleth_csv(df, **params)


_PIPELINE = agente.Pipeline(
    ler_planilha=_ler_planilha_salva,
    resumir=_resumo_planilha,
    listar_abas=_listar_abas_salva,
    gerar_png=_gerar_png_config,
)


@app.route("/chat/planilha", methods=["POST"])
def chat_planilha():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Nenhum arquivo enviado"}), 400
    try:
        return jsonify(agente.salvar_planilha(arquivo))
    except ValueError as e:
        return jsonify({"erro": str(e)}), 400


def _mensagem_erro_chat(e: Exception) -> str:
    """Erro do agente → frase para o usuário (a resposta já começou, então não há status HTTP).
    O usuário nunca vê o motivo (saldo, chave, limite...): só "Erro desconhecido". O detalhe
    fica no console do servidor."""
    if isinstance(e, agente.IANaoConfigurada):
        print("[chat] IA não configurada (falta ANTHROPIC_API_KEY)")
    elif isinstance(e, anthropic.APIError):
        print(f"[chat] erro da API: {e}")
    else:
        import traceback; traceback.print_exception(e)
    return "Erro desconhecido."


@app.route("/chat", methods=["POST"])
def chat():
    """Responde em partes (NDJSON, uma linha JSON por evento) para o front mostrar o progresso:
    {"tipo": "progresso", "texto"} ... e por fim {"tipo": "fim", "texto", "mapa", "aba"}
    ou {"tipo": "erro", "erro"}. O agente roda numa thread e avisa por uma fila."""
    d = request.get_json(silent=True) or {}
    fila = queue.Queue()

    def rodar():
        try:
            r = agente.responder(
                mensagens=d.get("mensagens") or [],
                planilha=d.get("planilha"),
                config_base=d.get("config") or {},
                tem_mapa=bool(d.get("tem_mapa")),
                pipeline=_PIPELINE,
                avisar=lambda texto: fila.put({"tipo": "progresso", "texto": texto}),
            )
            mapa = None
            if r["mapa"]:
                mapa = {
                    "imagem": "data:image/png;base64," + base64.b64encode(r["mapa"]["png"]).decode(),
                    "avisos": r["mapa"]["avisos"],
                    "config": r["mapa"]["config"],
                }
            fila.put({"tipo": "fim", "texto": r["texto"], "mapa": mapa, "aba": r["aba"]})
        except Exception as e:
            fila.put({"tipo": "erro", "erro": _mensagem_erro_chat(e)})

    threading.Thread(target=rodar, daemon=True).start()

    def eventos():
        while True:
            ev = fila.get()
            yield json.dumps(ev, ensure_ascii=False, default=str) + "\n"
            if ev["tipo"] in ("fim", "erro"):
                return

    return app.response_class(eventos(), mimetype="application/x-ndjson", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",   # proxies (nginx/Render) não devem segurar as partes
    })


# ── Feedback (versão beta) ─────────────────────────────────────────────────────
# Cada avaliação vira uma linha em feedback/feedback.jsonl (fora do Git). Guarda o pedido,
# a resposta e a config do mapa, nunca a planilha. Atenção: no Render (plano free) o disco
# é apagado a cada deploy/reinício; na VPS o arquivo fica.
FEEDBACK_DIR = os.path.join(BASE_DIR, "feedback")
_feedback_lock = threading.Lock()


@app.route("/feedback", methods=["POST"])
def feedback():
    d = request.get_json(silent=True) or {}
    tipo = d.get("tipo")
    if tipo not in ("positivo", "negativo", "geral"):
        return jsonify({"erro": "Tipo de feedback inválido"}), 400
    corta = lambda v, n: str(v or "")[:n]
    registro = {
        "quando":     time.strftime("%Y-%m-%d %H:%M:%S"),
        "tipo":       tipo,
        "comentario": corta(d.get("comentario"), 2000),
        "pedido":     corta(d.get("pedido"), 2000),
        "resposta":   corta(d.get("resposta"), 2000),
        "config":     d.get("config") if isinstance(d.get("config"), dict) else None,
        "modo":       corta(d.get("modo"), 20),
    }
    if tipo == "geral" and not registro["comentario"].strip():
        return jsonify({"erro": "Escreva o seu comentário"}), 400
    os.makedirs(FEEDBACK_DIR, exist_ok=True)
    with _feedback_lock, open(os.path.join(FEEDBACK_DIR, "feedback.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(registro, ensure_ascii=False) + "\n")
    print(f"[feedback] {tipo}: {registro['comentario'][:80]}")
    return jsonify({"ok": True})



# ── Helpers de parsing ─────────────────────────────────────────────────────────

def _cor_valida(cor, padrao):
    """Cor vinda do formulário ou do agente: só passa o que o matplotlib entende.
    "none" vale (sem borda); cor inválida volta ao padrão em vez de derrubar o mapa."""
    from matplotlib.colors import is_color_like
    cor = (cor or "").strip()
    return cor if cor and (cor == "none" or is_color_like(cor)) else padrao


def _extrair_params(form):
    def f(k, default=""):  return form.get(k, default)
    def fb(k, default=False): return f(k, "true" if default else "false") == "true"
    def ff(k, default=0.0):
        try: return float(f(k, str(default)))
        except: return default
    def fi(k, default=0):
        try: return max(2, int(f(k, str(default))))
        except: return default

    return dict(
        exportar      = fb("exportar"),
        formato_export = f("formato_export", "png"),
        nivel         = f("nivel", "municipio"),
        agregacao     = f("agregacao", "sum"),
        palette       = f("palette", "Blues"),
        # linha municípios
        show_mun      = fb("show_mun"),
        esp_mun       = ff("esp_mun", 0.02),
        cor_mun       = f("cor_mun", "black"),
        # linha UF
        show_uf       = fb("show_uf"),
        esp_uf        = ff("esp_uf", 0.8),
        cor_uf        = f("cor_uf", "black"),
        # linha região
        show_reg      = fb("show_reg"),
        esp_reg       = ff("esp_reg", 1.5),
        cor_reg       = f("cor_reg", "black"),
        # foco geográfico
        filtro_uf     = f("filtro_uf", ""),
        filtro_regiao = f("filtro_regiao", ""),
        # distribuição de cores
        escala_cor    = f("escala_cor", "linear"),
        # título
        titulo_texto  = f("titulo_texto", "Mapa temático do Brasil"),
        titulo_fonte  = f("titulo_fonte", "DejaVu Sans"),
        titulo_tam    = ff("titulo_tam", 16.0),
        titulo_negrito= fb("titulo_negrito"),
        titulo_italico= fb("titulo_italico"),
        titulo_sublinhado= fb("titulo_sublinhado"),
        titulo_ha     = f("titulo_ha", "center"),
        titulo_x      = ff("titulo_x", 0.5),
        titulo_y      = ff("titulo_y", 1.02),
        # tipo de visualização
        tipo_viz      = f("tipo_viz", "calorico"),
        # legenda
        tipo_legenda  = f("tipo_legenda", "Sem legenda"),
        orient_leg    = f("orient_leg", "vertical"),
        loc_leg       = f("loc_leg", "lower right"),
        # faixas de valor na legenda: "decrescente" (maior em cima) ou "crescente"
        ordem_leg     = "crescente" if f("ordem_leg") == "crescente" else "decrescente",
        k_legenda     = fi("k_legenda", 5),
        leg_labels    = json.loads(f("leg_labels", "{}") or "{}"),
        titulo_leg    = f("titulo_leg", ""),
        titulo_leg_ativo = fb("titulo_leg_ativo", True),
        titulo_ativo  = fb("titulo_ativo", True),
        leg_fonte     = f("leg_fonte", "DejaVu Sans"),
        leg_tam       = fi("leg_tam", 9),
        cat_cores     = json.loads(f("cat_cores", "{}") or "{}"),
        filtros       = json.loads(f("filtros", "[]") or "[]"),
        # nome em cima de cada área: "" | "sigla" | "nome" | "sigla_valor" (só UF e região)
        rotulos       = f("rotulos", ""),
        # disposição livre do mapa e da legenda (editor de layout); null = automática
        layout        = _layout_valido(json.loads(f("layout", "null") or "null")),
        sem_dado_hachura = fb("sem_dado_hachura", False),
        cor_sem_dado  = f("cor_sem_dado", "#f0f0f0"),
        cor_hachura   = f("cor_hachura", "#999999"),
        # cor de fundo da imagem e da borda da legenda ("" = cinza claro padrão; "none" = sem borda)
        cor_fundo     = _cor_valida(f("cor_fundo"), "#ffffff"),
        borda_leg     = _cor_valida(f("borda_leg"), ""),
        dpi           = 300 if fb("exportar") else 120,
    )


# ── Geração de coroplético ─────────────────────────────────────────────────────

SIGLAS_UF = {"AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA",
             "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"}

# "Acrelândia/AC", "Acrelândia - AC", "Acrelândia (AC)", "Acrelândia, AC" → ("Acrelândia", "AC").
# O nome pode ter hífen ("Embu-Guaçu/SP"): o regex pega a ÚLTIMA sigla de 2 letras no fim.
_RE_NOME_UF = re.compile(r"^\s*(.+?)\s*(?:/|-|–|,|\()\s*([A-Za-z]{2})\s*\)?\s*$")


def _separar_nome_uf(v):
    """Devolve (nome, SIGLA) se o texto for "Município/UF" (ou - , ( )); senão None."""
    m = _RE_NOME_UF.match(str(v))
    if m and m.group(2).upper() in SIGLAS_UF:
        return m.group(1), m.group(2).upper()
    return None


def _parece_nome_uf(serie, minimo=0.8) -> bool:
    """A coluna está no formato "Município/UF"? (≥ 80% de uma amostra, ignorando vazios)."""
    amostra = [v for v in serie.dropna().astype(str).str.strip().unique()[:200] if v]
    if not amostra:
        return False
    return sum(_separar_nome_uf(v) is not None for v in amostra) / len(amostra) >= minimo


# ── Filtros de linhas ("só prefeitos", "só 2024", "população > 50 mil") ───────
# Genéricos: qualquer coluna, qualquer valor. Fazem parte da config do mapa (campo "filtros"),
# então PNG/SVG, mapa interativo e "Ajustar manualmente" refazem o MESMO mapa da tela.
# Cada filtro: {"coluna", "operador", "valor"} ou {"coluna", "operador", "valores": [...]}.
OPERADORES_FILTRO = ("igual", "diferente", "um_de", "nenhum_de", "maior", "maior_igual",
                     "menor", "menor_igual", "entre", "contem", "nao_contem")


def _txt_celula(v) -> str:
    """Texto comparável de uma célula: sem acento, minúsculo; 2024.0 vira "2024"."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return normalizar(str(v))


def _numero(v):
    try:
        return float(str(v).replace(",", ".")) if not isinstance(v, (int, float)) else float(v)
    except (TypeError, ValueError):
        return None


def _descrever_filtro(f) -> str:
    vals = f.get("valores") if f.get("valores") is not None else [f.get("valor")]
    return f"{f.get('coluna')} {f.get('operador', 'igual')} {', '.join(map(str, vals))}"


def _aplicar_filtros(df, filtros):
    """Mantém só as linhas que passam em TODOS os filtros. Erro claro (ValueError) se a coluna
    não existe, se o operador não serve, ou se um filtro elimina todas as linhas (mostra os
    valores que existem, para quem pediu — usuário ou IA — corrigir)."""
    if not filtros:
        return df
    mask = pd.Series(True, index=df.index)
    for f in filtros:
        col, op = f.get("coluna"), f.get("operador") or "igual"
        if col not in df.columns:
            raise ValueError(f"Filtro: a coluna '{col}' não existe. Colunas: {list(df.columns)}")
        if op not in OPERADORES_FILTRO:
            raise ValueError(f"Filtro: operador '{op}' inválido. Use um de: {', '.join(OPERADORES_FILTRO)}")
        vals = f.get("valores") if f.get("valores") is not None else [f.get("valor")]
        vals = [v for v in vals if v is not None and str(v).strip() != ""]
        if not vals:
            raise ValueError(f"Filtro em '{col}' sem valor.")
        s = df[col]
        num = pd.to_numeric(s, errors="coerce")
        nums = [n for n in (_numero(v) for v in vals) if n is not None]

        if op in ("igual", "diferente", "um_de", "nenhum_de"):
            alvo = {_txt_celula(v) for v in vals}
            m = s.map(lambda x: pd.notna(x) and _txt_celula(x) in alvo)
            if nums:
                m = m | num.isin(nums)
            if op in ("diferente", "nenhum_de"):
                m = ~m
        elif op in ("contem", "nao_contem"):
            partes = [normalizar(str(v)) for v in vals]
            m = s.map(lambda x: pd.notna(x) and any(p in _txt_celula(x) for p in partes))
            if op == "nao_contem":
                m = ~m
        else:
            if num.notna().sum() == 0:
                raise ValueError(f"Filtro: a coluna '{col}' não é numérica; '{op}' só vale para números.")
            if len(nums) < (2 if op == "entre" else 1):
                raise ValueError(f"Filtro em '{col}': '{op}' precisa de "
                                 f"{'dois números (mínimo e máximo)' if op == 'entre' else 'um número'}.")
            if op == "entre":
                lo, hi = min(nums[:2]), max(nums[:2])
                m = (num >= lo) & (num <= hi)
            else:
                n = nums[0]
                m = {"maior": num > n, "maior_igual": num >= n,
                     "menor": num < n, "menor_igual": num <= n}[op]
        m = m.fillna(False).astype(bool)

        if not (mask & m).any():
            existentes = s.dropna().map(lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x))
            exemplos = ", ".join(existentes.value_counts().index[:15])
            raise ValueError(f"Nenhuma linha passou no filtro '{_descrever_filtro(f)}'"
                             f"{' (junto com os anteriores)' if not mask.all() else ''}. "
                             f"Valores que existem em '{col}': {exemplos}")
        mask &= m
    return df[mask].copy()


def _usar_nome_uf(df, col_geo, gdf, nivel):
    """Município escrito como "Nome/UF": troca a chave de ligação por nome + UF.

    Além de funcionar com esse formato, resolve os ~500 municípios com nome repetido no país
    (só pelo nome, pintaria todos os homônimos). Altera df["_csv_norm"] e gdf["_NOME_UF"] e
    devolve as chaves a testar, ou None se a coluna não está nesse formato.
    """
    if nivel != "municipio" or not _parece_nome_uf(df[col_geo]):
        return None

    def _chave(v):
        par = _separar_nome_uf(v) if pd.notna(v) else None
        return f"{normalizar(par[0])}|{par[1].lower()}" if par else ""

    df["_csv_norm"] = df[col_geo].apply(_chave)
    gdf["_NOME_UF"] = gdf["NM_MUN"].astype(str).apply(normalizar) + "|" + gdf["SIGLA_UF"].astype(str).str.lower()
    return ["_NOME_UF"]


def _gerar_choropleth_csv(df, nivel, col_geo, col_valor, agregacao, **kw):
    filtros = kw.pop("filtros", None)
    linhas_antes = len(df)
    df = _aplicar_filtros(df, filtros)
    is_cat = kw.get("tipo_viz") == "categorico"
    gdf = get_gdf("uf" if nivel == "regiao" else nivel).copy()

    if nivel == "regiao":
        gdf["_dk"] = gdf["NM_REGIAO"].apply(normalizar)
        gdf = gdf.dissolve(by="_dk", aggfunc="first").reset_index()

    chaves = {
        "uf":        ["SIGLA_UF", "NM_UF", "CD_UF"],
        "municipio": ["NM_MUN", "CD_MUN"],
        "regiao":    ["NM_REGIAO"],
    }[nivel]

    # Converte a coluna geo para string limpa (trata float como 3550308.0 → "3550308")
    def _limpar_ibge(v):
        try:
            return str(int(float(v))).strip()
        except (ValueError, TypeError):
            return str(v).strip()

    df["_csv_norm"] = df[col_geo].apply(_limpar_ibge).apply(normalizar)

    chaves = _usar_nome_uf(df, col_geo, gdf, nivel) or chaves

    # Se nivel=UF e os valores parecem código IBGE de 6-7 dígitos de município,
    # extrai os 2 primeiros dígitos para obter o código da UF
    if nivel == "uf":
        sample = [s for s in df["_csv_norm"].dropna().unique() if str(s).strip() != ""][:20]
        if len(sample) > 0 and all(s.isdigit() and 6 <= len(s) <= 8 for s in sample):
            df["_csv_norm"] = df[col_geo].apply(
                lambda x: normalizar(str(int(float(x)))[:2]) if pd.notna(x) and str(x).strip() != "" else ""
            )

    melhor_chave, melhor_taxa = None, 0.0

    for chave in chaves:
        if chave not in gdf.columns:
            continue
        gdf_vals = set(gdf[chave].astype(str).str.strip().apply(normalizar))
        csv_vals = set(df["_csv_norm"].dropna().unique())
        taxa = len(csv_vals & gdf_vals) / max(len(csv_vals), 1)
        if taxa > melhor_taxa:
            melhor_taxa, melhor_chave = taxa, chave

    if not melhor_chave or melhor_taxa == 0:
        raise ValueError(
            f"Nenhum valor da coluna '{col_geo}' bateu com o shapefile de '{nivel}'. "
            f"Verifique o nível geográfico e a coluna selecionada."
        )

    gdf["_key_norm"] = gdf[melhor_chave].astype(str).str.strip().apply(normalizar)

    if col_valor and col_valor in df.columns and agregacao != "count":
        if is_cat:
            # Coluna de texto: mantém o valor como string, pega o mais frequente por área
            dados = df.groupby("_csv_norm")[col_valor].agg(
                lambda x: x.dropna().mode().iloc[0] if len(x.dropna()) > 0 else None
            ).reset_index()
        else:
            df[col_valor] = pd.to_numeric(df[col_valor], errors="coerce")
            agg_fn = {"sum": "sum", "mean": "mean", "max": "max", "min": "min"}.get(agregacao, "sum")
            dados = df.groupby("_csv_norm")[col_valor].agg(agg_fn).reset_index()
        dados.columns = ["_key_norm", "valor"]
        nome_val = kw["titulo_leg"] or col_valor
    else:
        dados = df.groupby("_csv_norm").size().reset_index(name="valor")
        dados.columns = ["_key_norm", "valor"]
        nome_val = kw["titulo_leg"] or ("Contagem de registros" if agregacao == "count" else f"Registros por {nivel}")

    # Sanitiza: garante que o título da legenda nunca apareça como "nan" ou "None"
    if not nome_val or str(nome_val).strip().lower() in ("nan", "none", ""):
        nome_val = "Valor"

    # ── Rastrear códigos não encontrados no shapefile ──────────────────────────
    gdf_keys = set(gdf["_key_norm"].unique())
    csv_keys = set(df["_csv_norm"].unique()) - {"", "nan"}
    unmatched_norm = csv_keys - gdf_keys
    # Mapeia chave normalizada de volta para o valor original
    orig_map = dict(zip(df["_csv_norm"], df[col_geo].astype(str)))
    unmatched_orig = sorted(orig_map.get(k, k) for k in unmatched_norm)

    merged = gdf.merge(dados, on="_key_norm", how="left")
    if not is_cat:
        merged["valor"] = pd.to_numeric(merged["valor"], errors="coerce")
    merged = _filtrar(merged, kw["filtro_uf"], kw["filtro_regiao"])
    if len(merged) == 0:
        raise ValueError("Nenhuma geometria encontrada para o filtro selecionado.")

    # ── Diagnóstico: valores após merge ───────────────────────────────────────
    vals_validos = merged["valor"].dropna()
    n_com_dado   = len(vals_validos)
    n_total      = len(merged)

    # Nenhum dado bateu com o shapefile
    if n_com_dado == 0:
        raise ValueError(
            f"Nenhum valor da coluna '{col_geo}' conseguiu ser associado ao mapa de "
            f"'{nivel}'. Verifique se a coluna selecionada realmente contém "
            f"códigos/nomes geográficos do nível escolhido."
        )

    # Todos os valores são idênticos → mapa seria uma cor só (só para numérico)
    if not is_cat and vals_validos.nunique() == 1:
        valor_unico = vals_validos.iloc[0]
        dica = ""
        if agregacao == "count" or not (col_valor and col_valor in df.columns):
            dica = " Você usou 'Contagem' — se há 1 linha por área, todos ficam com valor 1."
        else:
            try:    dica = f" Todos os registros têm '{col_valor}' = {float(valor_unico):.4g}."
            except: dica = f" Todos os registros têm '{col_valor}' = {valor_unico}."
        raise ValueError(
            f"Todos os {n_com_dado} polígonos têm o mesmo valor ({valor_unico}), "
            f"impossível gerar gradiente de cores.{dica} "
            f"Tente trocar a coluna de valor ou o tipo de agregação."
        )

    # Aviso parcial: áreas sem dado — identifica quais são pelo nome no shapefile
    sem_dado = n_total - n_com_dado
    sem_dado_nomes = []
    if sem_dado > 0:
        print(f"[AVISO] {sem_dado}/{n_total} áreas sem dado (NaN) — aparecerão em cinza no mapa.")
        mask_sem = merged["valor"].isna()
        for col_nome in ["NM_MUN", "NM_UF", "NM_REGIAO", "SIGLA_UF"]:
            if col_nome in merged.columns:
                nomes = merged.loc[mask_sem, col_nome].dropna().astype(str).tolist()
                if nomes:
                    sem_dado_nomes = sorted(set(nomes))
                    break

    avisos = {}
    if unmatched_orig:
        avisos["sem_match"] = unmatched_orig
    if sem_dado_nomes:
        avisos["sem_dado"] = sem_dado_nomes

    diag = {}
    png = _renderizar(merged, "valor", nome_val, nivel=nivel, diag=diag, **kw)
    if diag:
        avisos["diagnostico"] = diag   # para o agente de IA conferir o mapa (a tela ignora)
    if filtros:
        avisos["filtro"] = {"linhas_antes": linhas_antes, "linhas_depois": len(df)}
    return png, avisos




def _filtrar(gdf, filtro_uf, filtro_regiao):
    if filtro_uf:
        for col in ["SIGLA_UF", "uf", "UF"]:
            if col in gdf.columns:
                return gdf[gdf[col].astype(str).str.upper().str.strip() == filtro_uf.upper()].copy()
    if filtro_regiao:
        for col in ["NM_REGIAO", "_dk"]:
            if col in gdf.columns:
                return gdf[gdf[col].astype(str).str.strip() == filtro_regiao].copy()
        # fallback: derivar região a partir de SIGLA_UF
        MAPA_REGIOES = {
            "RO":"Norte","AC":"Norte","AM":"Norte","RR":"Norte","PA":"Norte","AP":"Norte","TO":"Norte",
            "MA":"Nordeste","PI":"Nordeste","CE":"Nordeste","RN":"Nordeste","PB":"Nordeste",
            "PE":"Nordeste","AL":"Nordeste","SE":"Nordeste","BA":"Nordeste",
            "MT":"Centro-Oeste","MS":"Centro-Oeste","GO":"Centro-Oeste","DF":"Centro-Oeste",
            "MG":"Sudeste","ES":"Sudeste","RJ":"Sudeste","SP":"Sudeste",
            "PR":"Sul","SC":"Sul","RS":"Sul",
        }
        for col in ["SIGLA_UF"]:
            if col in gdf.columns:
                g = gdf.copy()
                g["__R"] = g[col].astype(str).str.upper().map(MAPA_REGIOES)
                return g[g["__R"] == filtro_regiao].copy()
    return gdf.copy()


# Paletas sequenciais que começam no (quase) branco: a faixa mais clara se confundiria com
# o fundo e com as áreas sem dado (#f0f0f0). Começam a 18% da escala, já com um tom visível.
_PALETAS_DO_BRANCO = {"Blues", "Reds", "Greens", "Oranges", "Purples", "YlOrRd", "YlGnBu", "RdPu"}


def _paleta_sem_branco(nome):
    if nome not in _PALETAS_DO_BRANCO:
        return nome
    base = matplotlib.colormaps[nome]
    return mcolors.LinearSegmentedColormap.from_list(f"{nome}_cnm", base(np.linspace(0.18, 1.0, 256)))


LIMITE_NOME_VALOR = 30   # máximo de linhas na legenda "Nome e valor"
LIMITE_LEGENDA_DENTRO = 10   # legenda com mais linhas que isso vai para fora do mapa, à direita
# Legendas em faixas de valor: seguem a ordem do parâmetro ordem_leg (crescente | decrescente)
LEGENDAS_FAIXA = ("Faixa e Contagem", "Natural Breaks", "Quantiles", "Equal Interval")


def _nome_area(linha, nivel):
    """Nome legível de uma área do mapa: região, estado ou "Município/UF"."""
    if nivel == "regiao":
        return str(linha.get("NM_REGIAO", ""))
    if nivel == "uf":
        return str(linha.get("NM_UF", linha.get("SIGLA_UF", "")))
    nome, uf = linha.get("NM_MUN", ""), linha.get("SIGLA_UF", "")
    return f"{nome}/{uf}" if uf else str(nome)


def _fmt_valor_br(v):
    """Número no formato brasileiro: 1.234 / 1.234,5."""
    v = float(v)
    if v.is_integer():
        return f"{int(v):,}".replace(",", ".")
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _diagnostico_cores(merged, col_plot, col_render, escala, norm_log, vmin, vmax,
                       scheme, contagem_counts, tipo_legenda, k):
    """Como as áreas se distribuíram nas cores do mapa (para o agente de IA julgar o resultado).

    Devolve estatísticas do valor pintado por área e "faixas": % de áreas em cada cor, da mais
    clara à mais escura. Com legenda por faixas, uma faixa = uma cor; na Contínua, divide a
    paleta em 5 partes iguais. Um mapa "lavado" tem quase tudo na primeira.
    """
    v = pd.to_numeric(merged[col_plot], errors="coerce")
    r = pd.to_numeric(merged[col_render], errors="coerce")
    com = v.notna()
    n = int(com.sum())
    if n == 0:
        return {}
    vv = v[com]
    info = {
        "areas_com_dado": n, "areas_sem_dado": int((~com).sum()),
        "minimo": float(vv.min()), "mediana": float(vv.median()),
        "p90": float(vv.quantile(.9)), "maximo": float(vv.max()),
        "zeros_pct": round(100 * float((vv == 0).mean()), 1),
        "valores_distintos": int(vv.nunique()),
    }
    rr = r[com].values
    if scheme:
        if contagem_counts is not None:
            counts = list(contagem_counts)
        else:
            import mapclassify as _mc
            _cls = {"quantiles": _mc.Quantiles, "equal_interval": _mc.EqualInterval}.get(scheme)
            counts = list(_cls(rr, k=k).counts) if _cls else []
        modo = "faixas"
    else:
        if escala == "proporcional":
            pos = rr
        elif norm_log is not None:
            pos = np.asarray(norm_log(rr), dtype=float)
        else:
            pos = (rr - vmin) / (vmax - vmin) if vmax > vmin else np.zeros(len(rr))
        counts = list(np.histogram(np.clip(pos, 0, 1), bins=5, range=(0, 1))[0])
        modo = "paleta em 5 partes"
    total = sum(counts) or 1
    info["cores"] = {"modo": modo, "pct_areas_por_cor": [round(100 * c / total, 1) for c in counts]}
    return info


# ── Rótulos: nome de cada área em cima dela ────────────────────────────────────
ROTULOS = ("sigla", "nome", "sigla_valor")


def _desenhar_rotulos(fig, ax, merged, nivel, modo, col_plot):
    """Escreve a sigla/nome (e o valor) no meio de cada estado ou região. Município não
    entra: com milhares de áreas o mapa vira uma mancha de texto. Região não tem sigla,
    então mostra sempre o nome (Norte, Nordeste…).
    A cor do texto segue a cor que ficou embaixo dele: branco em área escura, preto em
    área clara (vale para qualquer paleta e tipo de legenda, porque lê o mapa já pintado)."""
    if modo not in ROTULOS or nivel not in ("uf", "regiao"):
        return
    import matplotlib.patheffects as pe

    leg = ax.get_legend()
    if leg: leg.set_visible(False)        # a legenda não pode atrapalhar a leitura da cor
    fig.canvas.draw()
    if leg: leg.set_visible(True)
    img = np.asarray(fig.canvas.buffer_rgba())[..., :3] / 255
    H, W = img.shape[:2]
    # Estado com valor ocupa duas linhas: letra menor, senão o Nordeste se embola
    tam = 13 if nivel == "regiao" else 8 if modo == "sigla_valor" else 9

    for _, lin in merged.iterrows():
        geom = lin.geometry
        if geom is None or geom.is_empty:
            continue
        # representative_point fica sempre DENTRO da área (o centroide pode cair fora)
        p = geom.representative_point()
        if nivel == "regiao":
            texto = str(lin.get("NM_REGIAO", ""))
        else:
            texto = str(lin.get("NM_UF" if modo == "nome" else "SIGLA_UF", ""))
        v = lin.get(col_plot)
        if modo == "sigla_valor" and v is not None and pd.notna(v):
            try:
                texto += "\n" + _fmt_valor_br(v)
            except (TypeError, ValueError):
                texto += "\n" + str(v)          # categórico: mostra a categoria

        # cor embaixo do ponto: mediana de uma janelinha (evita cair bem na linha de divisa)
        x, y = ax.transData.transform((p.x, p.y))
        xi, yi = int(round(x)), int(round(H - y))
        claro = True
        if 0 <= xi < W and 0 <= yi < H:
            jan = img[max(0, yi - 3):yi + 4, max(0, xi - 3):xi + 4].reshape(-1, 3)
            r, g, b = np.median(jan, axis=0)
            claro = 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55
        cor, contorno = ("#1a1a1a", "white") if claro else ("white", "#1a1a1a")
        ax.text(p.x, p.y, texto, ha="center", va="center", fontsize=tam, fontweight="bold",
                color=cor, zorder=6, linespacing=1.1,
                path_effects=[pe.withStroke(linewidth=2, foreground=contorno, alpha=0.5)])


# ── Editor de layout ───────────────────────────────────────────────────────────
# A posição de cada peça (mapa e legenda) vai na config como caixa [x, y, largura, altura],
# em fração do quadro (0–1), com y medido DE CIMA (como no navegador). A caixa do mapa
# inclui o título. Com layout, a imagem final é o quadro inteiro (sem recorte "tight"),
# para sair igual ao que a pessoa montou no editor.

def _layout_valido(layout):
    """Só aceita {mapa?: [x,y,w,h], legenda?: [x,y,w,h]} com números no quadro."""
    if not isinstance(layout, dict):
        return None
    saida = {}
    for peca in ("mapa", "legenda"):
        cx = layout.get(peca)
        try:
            x, y, w, h = (float(v) for v in cx)
        except (TypeError, ValueError):
            continue
        if w > 0.01 and h > 0.01:
            saida[peca] = [min(max(x, -0.5), 1), min(max(y, -0.5), 1), min(w, 1.5), min(h, 1.5)]
    return saida or None


def _caixa_fig(artista, fig, renderer):
    """Caixa ocupada pelo artista, em fração do quadro, com y de cima: [x, y, w, h]."""
    bb = artista.get_tightbbox(renderer)
    W, H = fig.bbox.width, fig.bbox.height
    return [float(bb.x0 / W), float(1 - bb.y1 / H), float(bb.width / W), float(bb.height / H)]


def _encaixar_eixo(fig, eixo, alvo, proporcional=True):
    """Move/escala o eixo até a caixa desenhada (com título e rótulos) caber no alvo.
    O texto não muda de tamanho junto, então corrige em algumas rodadas."""
    for _ in range(3):
        fig.canvas.draw()
        x, y, w, h = _caixa_fig(eixo, fig, fig.canvas.get_renderer())
        if w <= 0 or h <= 0:
            return
        sx, sy = alvo[2] / w, alvo[3] / h
        if proporcional:
            sx = sy = min(sx, sy)
        # centro do que está desenhado → centro do alvo (y de baixo, como o matplotlib)
        cx0, cy0 = x + w / 2, 1 - (y + h / 2)
        cx1, cy1 = alvo[0] + alvo[2] / 2, 1 - (alvo[1] + alvo[3] / 2)
        p = eixo.get_position(original=True)
        eixo.set_position([cx1 + (p.x0 - cx0) * sx, cy1 + (p.y0 - cy0) * sy,
                           p.width * sx, p.height * sy])


def _encaixar_legenda(fig, ax, alvo, leg_fonte):
    """Redimensionar a legenda = mudar o tamanho da letra (os quadradinhos acompanham).
    Recria a legenda com a fonte nova, ancorada no canto de cima à esquerda do alvo."""
    for _ in range(3):
        leg = ax.get_legend()
        if not leg:
            return
        fig.canvas.draw()
        _, _, w, h = _caixa_fig(leg, fig, fig.canvas.get_renderer())
        if w <= 0 or h <= 0:
            return
        s = min(alvo[2] / w, alvo[3] / h)
        textos = leg.get_texts()
        tam = (textos[0].get_fontsize() if textos else 9) * s
        tit = leg.get_title()
        tam_tit = (tit.get_fontsize() if tit.get_text() else tam) * s
        handles = list(leg.legend_handles)
        for hd in handles:   # marcadores (legenda categórica do geopandas) crescem junto
            if hasattr(hd, "set_markersize") and hasattr(hd, "get_markersize"):
                hd.set_markersize(hd.get_markersize() * s)
        # centraliza no alvo quando a proporção não bate
        x0 = alvo[0] + (alvo[2] - w * s) / 2
        y0 = alvo[1] + (alvo[3] - h * s) / 2
        leg.remove()
        nova = ax.legend(handles, [t.get_text() for t in textos], title=tit.get_text() or None,
                         loc="upper left", bbox_to_anchor=(x0, 1 - y0), bbox_transform=fig.transFigure,
                         borderaxespad=0, frameon=True, framealpha=0.9,
                         fontsize=tam, title_fontsize=tam_tit)
        for t in nova.get_texts() + [nova.get_title()]:
            try: t.set_fontfamily(leg_fonte)
            except Exception: pass


def _aplicar_layout(fig, ax, layout, leg_fonte):
    barras = [a for a in fig.axes if a is not ax]   # colorbar da legenda "Contínua"
    leg = ax.get_legend()
    if layout.get("mapa"):
        if leg: leg.set_visible(False)              # a caixa do mapa não conta a legenda
        _encaixar_eixo(fig, ax, layout["mapa"])
        if leg: leg.set_visible(True)
    if layout.get("legenda"):
        if barras:
            _encaixar_eixo(fig, barras[0], layout["legenda"], proporcional=False)
        elif leg:
            _encaixar_legenda(fig, ax, layout["legenda"], leg_fonte)


def _recorte_png(fig, caixa, dpi):
    """PNG transparente só da caixa [x, y, w, h] (fração, y de cima) do quadro."""
    from matplotlib.transforms import Bbox
    Wi, Hi = fig.get_size_inches()
    x, y, w, h = caixa
    bb = Bbox.from_bounds(x * Wi, (1 - y - h) * Hi, w * Wi, h * Hi)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches=bb, transparent=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _gerar_camadas(fig, ax, dpi):
    """Mapa e legenda em imagens separadas + a caixa de cada um, para o editor do front.
    Devolve {proporcao: largura/altura do quadro, mapa: {imagem, caixa}, legenda: ... | None}."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    leg = ax.get_legend()
    barras = [a for a in fig.axes if a is not ax]
    folga = 2 / fig.dpi / max(fig.get_size_inches())   # ~2 px para não cortar a borda

    def com_folga(c):
        return [c[0] - folga, c[1] - folga, c[2] + 2 * folga, c[3] + 2 * folga]

    legenda = None
    if barras:
        cx = com_folga(_caixa_fig(barras[0], fig, r))
        ax.set_visible(False)
        for b in barras[1:]: b.set_visible(False)
        legenda = {"imagem": _recorte_png(fig, cx, dpi), "caixa": cx}
        ax.set_visible(True)
        for b in barras: b.set_visible(False)
    elif leg and leg.get_visible():
        cx = com_folga(_caixa_fig(leg, fig, r))
        escondidos = [a for a in ax.get_children() if a is not leg and a.get_visible()]
        for a in escondidos: a.set_visible(False)
        legenda = {"imagem": _recorte_png(fig, cx, dpi), "caixa": cx}
        for a in escondidos: a.set_visible(True)
        leg.set_visible(False)

    fig.canvas.draw()
    cx = com_folga(_caixa_fig(ax, fig, fig.canvas.get_renderer()))
    mapa = {"imagem": _recorte_png(fig, cx, dpi), "caixa": cx}
    Wi, Hi = fig.get_size_inches()
    return {"proporcao": Wi / Hi, "mapa": mapa, "legenda": legenda}


def _renderizar(merged, col_plot, nome_val,
                palette, escala_cor, tipo_viz,
                tipo_legenda, orient_leg, loc_leg, k_legenda,
                show_mun, esp_mun, cor_mun,
                show_uf, esp_uf, cor_uf,
                show_reg, esp_reg, cor_reg,
                filtro_uf, filtro_regiao,
                titulo_texto, titulo_fonte, titulo_tam,
                titulo_negrito, titulo_italico, titulo_sublinhado, titulo_ha, titulo_x, titulo_y,
                titulo_ativo=True,
                titulo_leg_ativo=True,
                leg_labels=None,
                leg_fonte="DejaVu Sans", leg_tam=9,
                cat_cores=None,
                sem_dado_hachura=False,
                cor_sem_dado="#f0f0f0", cor_hachura="#999999",
                diag=None,
                layout=None, camadas=False, rotulos="", ordem_leg="decrescente",
                cor_fundo="#ffffff", borda_leg="",
                dpi=120, formato_export="png", nivel="municipio", **_):

    # Nome das áreas usado nas legendas "Contagem" e "Faixa e Contagem"
    _nome_areas = {"uf": "estados", "regiao": "regiões"}.get(nivel, "municípios")

    # Descarta geometrias nulas/vazias (evita erro "aspect must be finite and positive")
    merged = merged[merged.geometry.notna() & ~merged.geometry.is_empty].copy()
    if len(merged) == 0:
        raise ValueError("Nenhuma geometria válida para renderizar. Verifique o recorte geográfico.")

    import numpy as np

    # ── Distribuição de cores ──────────────────────────────────────────────────
    # "proporcional": substitui valores pelo rank percentual (0→1)
    #   → cada faixa de municípios recebe a mesma largura de cor
    #   → resolve o problema de regiões dominantes "lavarem" o mapa
    # "log": comprime valores altos, expande baixos
    # "linear": comportamento padrão
    col_plot_render = col_plot   # coluna usada para colorir (pode ser substituída)
    _escala = str(escala_cor).strip().lower()
    _orig_vals_cb = None   # valores originais para rótulos do colorbar

    _missing_color = cor_sem_dado
    if _escala == "proporcional":
        mask = merged[col_plot].notna()
        if mask.sum() > 1:
            _orig_vals_cb = pd.to_numeric(merged.loc[mask, col_plot], errors="coerce").dropna().values
            merged["_rank_pct"] = np.nan
            merged.loc[mask, "_rank_pct"] = (
                merged.loc[mask, col_plot]
                      .rank(method="average", pct=True)
            )
            col_plot_render = "_rank_pct"
        _missing_hatch = None
    elif _escala == "log":
        _orig_vals_cb = pd.to_numeric(merged[col_plot], errors="coerce").dropna().values
        _missing_hatch = "///" if sem_dado_hachura else None
    else:
        _missing_hatch = "///" if sem_dado_hachura else None

    fig, ax = plt.subplots(1, 1, figsize=(12, 10))
    fig.patch.set_facecolor(cor_fundo)
    ax.set_facecolor(cor_fundo)

    mun_visivel = show_mun and cor_mun != 'none'
    edge   = cor_mun if mun_visivel else 'none'
    lw_mun = esp_mun if mun_visivel else 0.3
    # Hachura de "sem dado" usa cor própria (não depende da linha de município), mas a
    # BORDA em volta de cada município sem dado só aparece se a linha de município
    # estiver ligada — senão o contorno "vaza" e parece linha de município mesmo desligada.
    # linewidth=0 não afeta o hachurado: o matplotlib desenha o padrão com espessura própria.
    missing = {"color": _missing_color, "edgecolor": cor_hachura if _missing_hatch else edge,
               "linewidth": lw_mun if mun_visivel else 0}
    if _missing_hatch:
        missing["hatch"] = _missing_hatch

    com_legenda = tipo_legenda != "Sem legenda"

    if tipo_viz == "categorico":
        merged[col_plot] = merged[col_plot].apply(
            lambda v: _fmt_cat(v) if pd.notna(v) and str(v).strip().lower() not in ("nan", "none", "") else None
        )
        fmt_n = lambda n: f"{n:,}".replace(",", ".")

        if cat_cores:
            # Renderiza cada categoria separadamente (color=list-of-strings não é suportado
            # pelo geopandas para coloração por feição — única cor por chamada é confiável)

            # 1. Áreas sem dado (NaN) → cor/hachura configuradas em "Estilos de Linha"
            mask_nan = merged[col_plot].isna()
            if mask_nan.any():
                merged[mask_nan].plot(ax=ax, aspect=None, **missing)

            # 2. Cada categoria com sua cor customizada
            for cat_val, cor in cat_cores.items():
                mask = merged[col_plot] == str(cat_val)
                if mask.any():
                    merged[mask].plot(ax=ax, color=cor,
                                      linewidth=lw_mun, edgecolor=edge, aspect=None)

            # 3. Categorias não mapeadas (não estão em cat_cores) → cinza padrão
            cats_conhecidas = {str(k) for k in cat_cores}
            mask_outros = merged[col_plot].notna() & ~merged[col_plot].isin(cats_conhecidas)
            if mask_outros.any():
                merged[mask_outros].plot(ax=ax, color="#cccccc",
                                         linewidth=lw_mun, edgecolor=edge, aspect=None)

            if com_legenda:
                cats_no_mapa = [c for c in cat_cores
                                if c in merged[col_plot].dropna().values]
                patches = []
                for c in cats_no_mapa:
                    n = int((merged[col_plot] == c).sum())
                    patches.append(Patch(color=cat_cores[c],
                                         label=f"{c}  —  {fmt_n(n)}"))
                ax.legend(handles=patches, title=nome_val, loc=loc_leg,
                          frameon=True, framealpha=0.9, fontsize=leg_tam)
        else:
            # Renderiza com paleta automática
            kw = dict(column=col_plot, categorical=True, cmap=palette,
                      linewidth=lw_mun, edgecolor=edge, ax=ax,
                      missing_kwds=missing, legend=com_legenda, aspect=None)
            if com_legenda:
                kw["legend_kwds"] = {"title": nome_val, "loc": loc_leg,
                                     "frameon": True, "fontsize": leg_tam}
            merged.plot(**kw)
            if com_legenda:
                try:
                    _leg = ax.get_legend()
                    if _leg:
                        cats = merged[col_plot].dropna().unique()
                        counts = {str(c): int((merged[col_plot] == str(c)).sum()) for c in cats}
                        for txt in _leg.get_texts():
                            label = txt.get_text().strip()
                            if label.lower() not in ("nan", "none", "") and label in counts:
                                txt.set_text(f"{label}  —  {fmt_n(counts[label])}")
                except Exception as _e:
                    print(f"[WARN] Contagem categórica: {_e}")

    else:
        # Calcula range real dos dados (ignorando NaN)
        vals_numericos = pd.to_numeric(merged[col_plot_render], errors="coerce").dropna()
        vmin_data = float(vals_numericos.min()) if len(vals_numericos) > 0 else 0.0
        vmax_data = float(vals_numericos.max()) if len(vals_numericos) > 0 else 1.0

        # vmin == vmax: abre intervalo artificial para evitar cor única
        if vmin_data == vmax_data:
            delta = abs(vmin_data) * 0.1 if vmin_data != 0 else 1.0
            vmin_data = vmin_data - delta
            vmax_data = vmax_data + delta

        # Dados muito assimétricos com escala linear → Natural Breaks automático
        usar_breaks = False
        if _escala == "linear" and tipo_legenda == "Contínua" and len(vals_numericos) >= 3:
            mediana = float(np.median(vals_numericos))
            if mediana > 0 and (vmax_data / mediana) > 5:
                usar_breaks = True
                print(f"[INFO] Assimetria detectada (max={vmax_data:.1f}, mediana={mediana:.1f})."
                      f" Usando Natural Breaks.")

        # Normalização Log (escala_cor="log")
        norm_log = None
        _log_shift = 0
        if _escala == "log":
            if vmin_data <= 0:
                _log_shift = int(abs(vmin_data)) + 1
                merged[col_plot_render] = merged[col_plot_render] + _log_shift
                vmin_data += _log_shift
                vmax_data += _log_shift
            norm_log = mcolors.LogNorm(vmin=max(vmin_data, 1e-9), vmax=vmax_data)

        kw_plot = {
            "column": col_plot_render, "cmap": _paleta_sem_branco(palette),
            "linewidth": esp_mun, "edgecolor": edge,
            "ax": ax, "missing_kwds": missing, "aspect": None,
        }

        if norm_log:
            kw_plot["norm"] = norm_log

        # Contagem consistente com as cores desenhadas (preenchida no ramo classificado)
        _contagem_counts = None
        _contagem_bins   = None
        _contagem_min    = None

        if not com_legenda:
            kw_plot["legend"] = False
            if not usar_breaks and not norm_log:
                kw_plot["vmin"] = vmin_data
                kw_plot["vmax"] = vmax_data
        elif tipo_legenda == "Contínua" and not usar_breaks:
            kw_plot["legend"] = True
            if not norm_log:
                kw_plot["vmin"] = vmin_data
                kw_plot["vmax"] = vmax_data
            leg = {"label": nome_val, "shrink": 0.55}
            if orient_leg == "horizontal":
                leg["orientation"] = "horizontal"
                leg["pad"] = 0.04
            kw_plot["legend_kwds"] = leg
        elif tipo_legenda == "Nome e valor":
            # Cores contínuas; a legenda (uma linha por área) é montada depois do plot
            kw_plot["legend"] = False
            if not norm_log:
                kw_plot["vmin"] = vmin_data
                kw_plot["vmax"] = vmax_data
        else:
            # Classificado (ou fallback automático de dados assimétricos)
            # "Contagem" usa Natural Breaks e depois injeta contagem em cada faixa
            scheme_map = {"Quantiles":        "quantiles",
                          "Equal Interval":   "equal_interval",
                          "Natural Breaks":   "natural_breaks",
                          "Contagem":         "natural_breaks",
                          "Faixa e Contagem": "natural_breaks"}
            kw_plot["legend"] = True
            kw_plot["legend_kwds"] = {"title": nome_val, "fmt": "{:.1f}", "loc": loc_leg}

            _scheme = "natural_breaks" if usar_breaks else scheme_map.get(tipo_legenda)

            if _scheme == "natural_breaks":
                # Natural Breaks (Jenks) é NÃO-determinístico (k-means com início
                # aleatório): duas chamadas dão cortes diferentes. Se pintarmos o mapa
                # com uma classificação e contarmos a legenda com outra, os números não
                # batem com as cores. Por isso classificamos UMA única vez, de forma
                # reprodutível, e reaproveitamos exatamente estes cortes para pintar
                # (scheme "user_defined") e para contar (_contagem_counts).
                import mapclassify as _mc
                _vals_clf = pd.to_numeric(merged[col_plot_render], errors="coerce").dropna().values
                _k = int(min(k_legenda, max(1, len(np.unique(_vals_clf)))))
                np.random.seed(42)
                _clf = _mc.NaturalBreaks(_vals_clf, k=_k)
                _contagem_counts = list(int(c) for c in _clf.counts)
                _contagem_bins   = list(float(b) for b in _clf.bins)
                _contagem_min    = float(_vals_clf.min())
                kw_plot["scheme"] = "user_defined"
                kw_plot["classification_kwds"] = {"bins": list(_clf.bins)}
            elif _scheme:
                kw_plot["scheme"] = _scheme
                kw_plot["k"]      = k_legenda

        # Com faixas (scheme), cada área é pintada pelo NÚMERO da faixa (0, 1, 2…), espalhado
        # na paleta. A LogNorm é só para a legenda Contínua: aplicada às faixas, log(0) não
        # existe (faixa 0 ficava sem cor, bolinha preta na legenda) e as demais ficavam
        # espremidas no início da paleta (mapa quase branco). A assimetria já é tratada
        # pelos cortes do Natural Breaks.
        if "scheme" in kw_plot:
            kw_plot.pop("norm", None)

        def _faixa_real(bins, i):
            """Rótulo "mín–máx" da faixa i com os valores ORIGINAIS das áreas que caíram nela.
            Usado na escala proporcional, em que os cortes (bins) estão no ranking 0→1."""
            _r = pd.to_numeric(merged[col_plot_render], errors="coerce")
            _o = pd.to_numeric(merged[col_plot], errors="coerce")
            _na_faixa = (_r <= bins[i]) & ((_r > bins[i - 1]) if i > 0 else _r.notna())
            _v = _o[_na_faixa].dropna()
            if _v.empty:
                return "—"
            lo, hi = float(_v.min()), float(_v.max())
            _f = (lambda x: f"{int(x)}") if lo.is_integer() and hi.is_integer() else (lambda x: f"{x:.1f}")
            return _f(lo) if lo == hi else f"{_f(lo)}–{_f(hi)}"

        try:
            merged.plot(**kw_plot)
            if diag is not None:
                try:
                    diag.update(_diagnostico_cores(
                        merged, col_plot, col_plot_render, _escala, norm_log, vmin_data, vmax_data,
                        kw_plot.get("scheme"), _contagem_counts, tipo_legenda, k_legenda))
                except Exception as _e:
                    print(f"[WARN] Diagnóstico das cores falhou: {_e}")

            # ── "Nome e valor": uma linha por área, do maior para o menor ────────
            if tipo_legenda == "Nome e valor" and com_legenda:
                try:
                    _cmap = kw_plot["cmap"]
                    _cmap = matplotlib.colormaps[_cmap] if isinstance(_cmap, str) else _cmap
                    _norm = norm_log or mcolors.Normalize(vmin=vmin_data, vmax=vmax_data)
                    _ord = merged[merged[col_plot].notna()].copy()
                    _ord["_v_orig"] = pd.to_numeric(_ord[col_plot], errors="coerce")
                    _ord = _ord.dropna(subset=["_v_orig"]).sort_values("_v_orig", ascending=False)
                    _hs, _ls = [], []
                    for _, _lin in _ord.head(LIMITE_NOME_VALOR).iterrows():
                        _hs.append(Patch(facecolor=_cmap(_norm(float(_lin[col_plot_render]))),
                                         edgecolor="#b5b5b5", linewidth=0.6))
                        _ls.append(f"{_nome_area(_lin, nivel)}  —  {_fmt_valor_br(_lin['_v_orig'])}")
                    _resto = len(_ord) - LIMITE_NOME_VALOR
                    if _resto > 0:
                        _hs.append(Patch(facecolor="none", edgecolor="none"))
                        _ls.append(f"+ {_resto:,}".replace(",", ".") + f" {_nome_areas}")
                    if _hs:
                        ax.legend(_hs, _ls, title=nome_val, loc=loc_leg,
                                  frameon=True, framealpha=0.9, fontsize=leg_tam)
                except Exception as _e:
                    print(f"[WARN] Legenda Nome e valor falhou: {_e}")

            # ── Colorbar: mostra valores reais do dado (log e proporcional) ──────
            if com_legenda and tipo_legenda == "Contínua" and _orig_vals_cb is not None and len(_orig_vals_cb) > 0:
                try:
                    def _fmt_real(v):
                        if v >= 1_000_000: return f"{v/1e6:.1f}M".replace(".", ",")
                        if v >= 1_000:     return f"{int(v/1e3)}k"
                        if v >= 1:         return f"{int(round(v))}"
                        return f"{v:.2g}"

                    _fig = ax.get_figure()
                    for _cax in _fig.axes:
                        if _cax is ax:
                            continue
                        _horiz = orient_leg == "horizontal"

                        if _escala == "log" and norm_log:
                            # Posições no espaço shiftado; labels mostram valores originais
                            _v0s = float(norm_log.vmin)
                            _v1s = float(norm_log.vmax)
                            _inner = list(np.logspace(np.log10(_v0s), np.log10(_v1s), 5))[1:-1]
                            _ticks = [_v0s] + _inner + [_v1s]
                            _labels = [_fmt_real(t - _log_shift) for t in _ticks]
                            if _horiz:
                                _cax.set_xticks(_ticks)
                                _cax.set_xticklabels(_labels)
                            else:
                                _cax.set_yticks(_ticks)
                                _cax.set_yticklabels(_labels)

                        elif _escala == "proporcional":
                            # Mostra só min e max reais, igual à escala linear
                            _tks = list(_cax.get_xticks() if _horiz else _cax.get_yticks())
                            _v_min = float(np.min(_orig_vals_cb))
                            _v_max = float(np.max(_orig_vals_cb))
                            _new_lbls = [''] * len(_tks)
                            if _tks:
                                _new_lbls[0]  = _fmt_real(_v_min)
                                _new_lbls[-1] = _fmt_real(_v_max)
                            if _horiz:
                                _cax.set_xticks(_tks)
                                _cax.set_xticklabels(_new_lbls)
                            else:
                                _cax.set_yticks(_tks)
                                _cax.set_yticklabels(_new_lbls)
                except Exception as _e:
                    print(f"[WARN] Formatação colorbar real falhou: {_e}")

            # ── Oculta título da colorbar se desativado ───────────────────────
            if com_legenda and tipo_legenda == "Contínua" and not titulo_leg_ativo:
                try:
                    for _cax in ax.get_figure().axes:
                        if _cax is ax:
                            continue
                        _cax.set_xlabel("")
                        _cax.set_ylabel("")
                        _cax.set_title("")
                except Exception:
                    pass

            # ── Pós-processamento "Contagem": injeta nº de itens em cada faixa ──
            if tipo_legenda == "Contagem" and com_legenda:
                try:
                    # Reutiliza os MESMOS cortes usados para pintar o mapa (calculados
                    # uma única vez acima), garantindo que a contagem bata com as cores.
                    _counts = _contagem_counts
                    if _counts is None:
                        import mapclassify as _mc
                        _vals   = pd.to_numeric(
                            merged[col_plot_render], errors="coerce"
                        ).dropna().values
                        _counts = list(int(c) for c in _mc.NaturalBreaks(_vals, k=k_legenda).counts)
                    _leg    = ax.get_legend()
                    if _leg:
                        for i, _txt in enumerate(_leg.get_texts()):
                            if i >= len(_counts):
                                break
                            _n = int(_counts[i])
                            _txt.set_text(f"{_n:,}".replace(",", ".") + f" {_nome_areas}")
                except Exception as _e:
                    print(f"[WARN] Contagem – pós-processamento de legenda falhou: {_e}")

            # ── Pós-processamento "Faixa e Contagem": faixa de valor + nº de itens ──
            # Mostra "faixa de valor — N municípios" em ORDEM DE VALOR (claro→escuro),
            # para a legenda continuar interpretável (cor → faixa → quantidade).
            if tipo_legenda == "Faixa e Contagem" and com_legenda:
                try:
                    if _contagem_bins is None or _contagem_counts is None:
                        import mapclassify as _mc
                        _vals = pd.to_numeric(
                            merged[col_plot_render], errors="coerce"
                        ).dropna().values
                        np.random.seed(42)
                        _clf_f = _mc.NaturalBreaks(_vals, k=k_legenda)
                        _contagem_bins   = list(float(b) for b in _clf_f.bins)
                        _contagem_counts = list(int(c) for c in _clf_f.counts)
                        _contagem_min    = float(_vals.min())

                    _inteiro = (float(_contagem_min).is_integer()
                                and all(float(b).is_integer() for b in _contagem_bins))

                    def _fmt_faixa(i):
                        if _escala == "proporcional":
                            return _faixa_real(_contagem_bins, i)
                        # Na escala log os valores foram deslocados (+_log_shift) se havia
                        # zero ou negativo; a legenda mostra o valor original
                        hi = _contagem_bins[i] - _log_shift
                        lo = (_contagem_min if i == 0 else _contagem_bins[i - 1]) - _log_shift
                        if _inteiro:
                            lo_i = int(lo) if i == 0 else int(lo) + 1
                            hi_i = int(hi)
                            return f"{lo_i}" if lo_i >= hi_i else f"{lo_i}–{hi_i}"
                        return f"{lo:.1f}–{hi:.1f}"

                    _leg = ax.get_legend()
                    if _leg:
                        for i, _txt in enumerate(_leg.get_texts()):
                            if i >= len(_contagem_counts):
                                break
                            _n = int(_contagem_counts[i])
                            _nm = f"{_n:,}".replace(",", ".")
                            _txt.set_text(f"{_fmt_faixa(i)}  —  {_nm} {_nome_areas}")
                except Exception as _e:
                    print(f"[WARN] Faixa e Contagem – pós-processamento de legenda falhou: {_e}")

            # ── Escala proporcional: legendas de faixa mostram o valor real ─────
            # As faixas foram calculadas sobre o ranking (0→1); sem isto a legenda
            # mostraria "0.1–0.4" em vez dos valores da planilha.
            if (_escala == "proporcional" and com_legenda
                    and tipo_legenda in ("Natural Breaks", "Quantiles", "Equal Interval")):
                try:
                    _bins_p = _contagem_bins
                    if _bins_p is None:
                        import mapclassify as _mc
                        _vals_p = pd.to_numeric(merged[col_plot_render], errors="coerce").dropna().values
                        _cls = _mc.Quantiles if tipo_legenda == "Quantiles" else _mc.EqualInterval
                        _bins_p = list(float(b) for b in _cls(_vals_p, k=k_legenda).bins)
                    _leg = ax.get_legend()
                    if _leg:
                        for i, _txt in enumerate(_leg.get_texts()):
                            if i >= len(_bins_p):
                                break
                            _txt.set_text(_faixa_real(_bins_p, i))
                except Exception as _e:
                    print(f"[WARN] Legenda proporcional – valores reais falharam: {_e}")

            # ── Remove entradas "nan" da legenda (áreas sem dados) ──────────────
            if com_legenda:
                try:
                    _leg = ax.get_legend()
                    if _leg:
                        _hs = list(_leg.legend_handles)
                        _ts = [t.get_text() for t in _leg.get_texts()]
                        _tit = _leg.get_title().get_text()
                        _pairs = [(h, t) for h, t in zip(_hs, _ts)
                                  if t.strip().lower() not in ("nan", "none", "")]
                        if len(_pairs) < len(_hs):   # havia entradas inválidas
                            _leg.remove()
                            if _pairs:
                                _hs2, _ts2 = zip(*_pairs)
                                ax.legend(list(_hs2), list(_ts2),
                                          title=_tit, loc=loc_leg,
                                          frameon=True, framealpha=0.9, fontsize=leg_tam)
                except Exception as _e:
                    print(f"[WARN] Remoção de nan da legenda falhou: {_e}")

            # ── Fonte e tamanho da legenda ────────────────────────────────────
            try:
                _leg = ax.get_legend()
                if _leg:
                    for _txt in _leg.get_texts():
                        _txt.set_fontsize(leg_tam)
                        try: _txt.set_fontfamily(leg_fonte)
                        except Exception: pass
                    _tit = _leg.get_title()
                    if _tit:
                        if not titulo_leg_ativo:
                            _tit.set_text("")
                        elif _tit.get_text():
                            _tit.set_fontsize(leg_tam + 1)
                            try: _tit.set_fontfamily(leg_fonte)
                            except Exception: pass
            except Exception as _e:
                print(f"[WARN] Estilo de fonte da legenda falhou: {_e}")

        except Exception:
            # Fallback: remove classificação e plota contínuo com range explícito
            kw_plot.pop("scheme", None)
            kw_plot.pop("k", None)
            # SEMPRE define vmin/vmax no fallback (evita cor única quando range=0)
            kw_plot["vmin"] = vmin_data
            kw_plot["vmax"] = vmax_data
            kw_plot["legend"] = com_legenda
            if com_legenda:
                kw_plot["legend_kwds"] = {"label": nome_val, "shrink": 0.55}
            merged.plot(**kw_plot)

    # Camadas de contorno
    if show_uf and cor_uf != "none":
        uf = get_gdf("uf").copy()
        if filtro_uf or filtro_regiao:
            uf = _filtrar(uf, filtro_uf, filtro_regiao)
        uf.boundary.plot(ax=ax, color=cor_uf, linewidth=esp_uf, zorder=2, aspect=None)

    if show_reg and cor_reg != "none":
        rg = get_gdf("uf").copy()
        rg["_dk"] = rg["NM_REGIAO"].apply(normalizar)
        rg = rg.dissolve(by="_dk", aggfunc="first").reset_index()
        if filtro_uf or filtro_regiao:
            rg = _filtrar(rg, filtro_uf, filtro_regiao)
        rg.boundary.plot(ax=ax, color=cor_reg, linewidth=esp_reg, zorder=3, aspect=None)

    # Restaura proporção correta após os plots com aspect=None
    try:
        ax.set_aspect("equal")
    except Exception:
        pass

    try:
        _desenhar_rotulos(fig, ax, merged, nivel, rotulos, col_plot)
    except Exception as _e:
        print(f"[WARN] Rótulos falharam: {_e}")

    # Título
    if not titulo_ativo:
        titulo_texto = ""
    peso   = "bold"   if titulo_negrito else "normal"
    estilo = "italic" if titulo_italico else "normal"
    t = ax.set_title(titulo_texto, fontsize=titulo_tam, fontweight=peso, fontstyle=estilo, pad=10)
    try:
        ax.title.set_position([titulo_x, titulo_y])
        ax.title.set_ha(titulo_ha)
        ax.title.set_fontfamily(titulo_fonte)
        if titulo_sublinhado:
            ax.annotate('', xy=(0, -0.1), xycoords=t, xytext=(1, -0.1), textcoords=t,
                        arrowprops=dict(arrowstyle="-", color="black", lw=max(1, titulo_tam/12)))
    except Exception:
        pass

    # ── Renomeação, ordenação por qtd e estilo de fonte da legenda ───────────
    if com_legenda and tipo_legenda != "Contínua":
        try:
            _leg = ax.get_legend()
            if _leg:
                _handles = list(_leg.legend_handles)
                _labels  = [t.get_text() for t in _leg.get_texts()]
                _tit_txt = _leg.get_title().get_text()

                # Renomeação: suporta label exato ou "label  —  contagem"
                if leg_labels:
                    _renamed = []
                    for _lbl in _labels:
                        _new = _lbl
                        for _k, _v in leg_labels.items():
                            if _lbl == _k:
                                _new = _v; break
                            if _lbl.startswith(_k + "  —  "):
                                _new = _v + "  —  " + _lbl[len(_k) + 5:]; break
                        _renamed.append(_new)
                    _labels = _renamed

                # Ordenação por quantidade (maior → menor)
                def _parse_count(txt):
                    import re as _re
                    # Número BR com pontos de milhar: "3.257", "1.154.000"
                    ms = _re.findall(r'\b\d{1,3}(?:\.\d{3})+\b', txt)
                    if ms:
                        return max(int(m.replace('.', '')) for m in ms)
                    # Número simples
                    ms2 = _re.findall(r'\b\d+\b', txt)
                    if ms2:
                        return max(int(m) for m in ms2)
                    return -1

                # Faixas de valor (escala graduada) seguem a ordem por valor: o geopandas
                # monta do menor para o maior; "decrescente" (padrão) põe o maior em cima.
                # "Nome e valor" já vem ordenada pelo valor (e termina em "+ N outras").
                # Os demais tipos (Contagem, categorias) são ordenados por quantidade.
                _counts = [_parse_count(l) for l in _labels]
                if tipo_legenda in LEGENDAS_FAIXA:
                    if ordem_leg == "decrescente":
                        _handles, _labels = _handles[::-1], _labels[::-1]
                elif (tipo_legenda != "Nome e valor"
                        and any(c >= 0 for c in _counts)):
                    _sorted = sorted(zip(_handles, _labels, _counts),
                                     key=lambda x: x[2], reverse=True)
                    _handles, _labels = [x[0] for x in _sorted], [x[1] for x in _sorted]

                # "Sem dado" sempre por último na legenda, com a mesma cor (e hachura) do mapa:
                # sem isso o leitor não sabe o que é a área clara/cinza
                _n_sem = int(merged[col_plot].isna().sum())
                if _n_sem > 0:
                    _handles.append(Patch(facecolor=_missing_color, edgecolor="#b5b5b5", linewidth=0.6,
                                          hatch=_missing_hatch or None))
                    _sufixo = f" {_nome_areas}" if any(l.endswith(_nome_areas) for l in _labels) else ""
                    _labels.append(f"Sem dado  —  {_n_sem:,}".replace(",", ".") + _sufixo)

                # Recria legenda com rótulos renomeados e ordenados. Lista longa ("Nome e
                # valor" com os 27 estados, p.ex.) vai para fora do mapa, à direita, para não
                # cobrir as áreas; o recorte "tight" da imagem inclui ela.
                _leg.remove()
                _pos = dict(loc=loc_leg)
                if len(_labels) > LIMITE_LEGENDA_DENTRO:
                    _pos = dict(loc="center left", bbox_to_anchor=(1.01, 0.5))
                _new_leg = ax.legend(
                    _handles, _labels, title=_tit_txt, **_pos,
                    frameon=True, framealpha=0.9, fontsize=leg_tam,
                    title_fontsize=leg_tam + 1,
                )
                for _txt in _new_leg.get_texts():
                    _txt.set_fontsize(leg_tam)
                    try: _txt.set_fontfamily(leg_fonte)
                    except Exception: pass
                _new_tit = _new_leg.get_title()
                if _new_tit and _new_tit.get_text():
                    _new_tit.set_fontsize(leg_tam + 1)
                    try: _new_tit.set_fontfamily(leg_fonte)
                    except Exception: pass
        except Exception as _e:
            print(f"[WARN] Legenda (rename/sort/style) falhou: {_e}")

    ax.axis("off")
    if layout:
        _aplicar_layout(fig, ax, layout, leg_fonte)
    # Borda da legenda por último: o editor de layout recria a legenda e perderia a cor
    if borda_leg:
        _leg = ax.get_legend()
        if _leg:
            _leg.get_frame().set_edgecolor(borda_leg)
        for _barra in [a for a in fig.axes if a is not ax]:   # legenda "Contínua" (colorbar)
            for _sp in _barra.spines.values():
                _sp.set_edgecolor(borda_leg)
    if camadas:
        try:
            camadas_ = _gerar_camadas(fig, ax, dpi)
            camadas_["fundo"] = cor_fundo   # o editor pinta o quadro com a mesma cor
            return camadas_
        finally:
            plt.close(fig)
    buf = io.BytesIO()
    # Com layout a imagem é o quadro inteiro, do jeito que a pessoa montou no editor
    fig.savefig(buf, format=formato_export, dpi=dpi, bbox_inches=None if layout else "tight",
                facecolor=cor_fundo)
    buf.seek(0)
    plt.close(fig)
    return buf.read()


# ── Utilitários CSV ────────────────────────────────────────────────────────────

def _listar_abas(raw, nome):
    """Retorna lista de abas para Excel, lista vazia para CSV."""
    if nome.endswith((".xlsx", ".xlsm")):
        try:
            return pd.ExcelFile(io.BytesIO(raw), engine="openpyxl").sheet_names
        except Exception:
            return []
    if nome.endswith(".xls"):
        for eng in ("xlrd", "openpyxl"):
            try:
                return pd.ExcelFile(io.BytesIO(raw), engine=eng).sheet_names
            except Exception:
                continue
    return []


def _detectar_linha_cabecalho(df_raw, max_linhas=30):
    """Retorna o índice da primeira linha com >= 2 células não-vazias."""
    for i in range(min(max_linhas, len(df_raw))):
        if df_raw.iloc[i].notna().sum() >= 2:
            return i
    return 0


def _limpar_colunas_vazias(df):
    """Remove colunas e linhas completamente vazias (tabela não começa na col A ou linha 1)."""
    df = df.dropna(axis=1, how="all")  # colunas vazias
    df = df.dropna(axis=0, how="all")  # linhas vazias entre dados
    df = df.reset_index(drop=True)
    return df


def _ler_csv(arquivo, sheet_name=None):
    nome = arquivo.filename.lower()
    raw  = arquivo.read()

    # ── Excel ──────────────────────────────────────────────────────────────────
    if nome.endswith((".xlsx", ".xlsm")):
        try:
            abas = pd.ExcelFile(io.BytesIO(raw), engine="openpyxl").sheet_names
            aba  = sheet_name if sheet_name in abas else abas[0]
            df_raw = pd.read_excel(io.BytesIO(raw), sheet_name=aba, engine="openpyxl", header=None)
            hr = _detectar_linha_cabecalho(df_raw)
            df = pd.read_excel(io.BytesIO(raw), sheet_name=aba, engine="openpyxl", skiprows=hr)
            return _limpar_colunas_vazias(df)
        except Exception as e:
            raise ValueError(f"Erro ao ler .xlsx/.xlsm: {e}")

    if nome.endswith(".xls"):
        for eng in ("xlrd", "openpyxl"):
            try:
                abas = pd.ExcelFile(io.BytesIO(raw), engine=eng).sheet_names
                aba  = sheet_name if sheet_name in abas else abas[0]
                df_raw = pd.read_excel(io.BytesIO(raw), sheet_name=aba, engine=eng, header=None)
                hr = _detectar_linha_cabecalho(df_raw)
                df = pd.read_excel(io.BytesIO(raw), sheet_name=aba, engine=eng, skiprows=hr)
                return _limpar_colunas_vazias(df)
            except Exception:
                continue
        raise ValueError("Erro ao ler .xls")

    # ── CSV / TXT ───────────────────────────────────────────────────────────────
    encodings = ("utf-8-sig", "utf-8", "latin1", "cp1252", "iso-8859-1")
    separators = (None, ",", ";", "\t", "|")

    for enc in encodings:
        for sep in separators:
            try:
                kwargs = dict(encoding=enc, low_memory=False)
                if sep is None:
                    kwargs["sep"] = None
                    kwargs["engine"] = "python"
                else:
                    kwargs["sep"] = sep
                # Lê sem cabeçalho para detectar linha inicial
                df_raw = pd.read_csv(io.BytesIO(raw), header=None, **kwargs)
                if df_raw.shape[1] < 2:
                    continue
                hr = _detectar_linha_cabecalho(df_raw)
                if sep is None:
                    df = pd.read_csv(io.BytesIO(raw), skiprows=hr, sep=None, engine="python",
                                     encoding=enc, low_memory=False)
                else:
                    df = pd.read_csv(io.BytesIO(raw), skiprows=hr, **kwargs)
                if df.shape[1] >= 2:
                    return _limpar_colunas_vazias(df)
            except Exception:
                continue

    raise ValueError("Não foi possível ler o arquivo. Verifique se é um CSV ou Excel válido.")


def _tratar_numeros_br(df):
    import re
    # Reconhece números do tipo BR: opcional sinal, pontos de milhar, vírgula decimal, ou só vírgula decimal
    padrao = re.compile(r'^-?\d{1,3}(\.\d{3})*(,\d+)?$|^-?\d+(,\d+)?$')
    for col in df.columns:
        if df[col].dtype == object:
            sample = df[col].dropna().astype(str).str.strip()
            sample = sample[sample != ""]
            if len(sample) > 0 and sample.head(50).apply(lambda x: bool(padrao.match(x))).all():
                try:
                    # Limpa pontuação e converte para numérico
                    df[col] = pd.to_numeric(
                        df[col].astype(str).str.replace('.', '', regex=False).str.replace(',', '.', regex=False),
                        errors='coerce'
                    )
                except Exception:
                    pass
    return df


def _detectar_geo(df):
    REGIOES = {"norte","nordeste","centro-oeste","sudeste","sul"}
    for col in df.columns:
        sample = df[col].dropna().astype(str).str.strip().unique()[:50]
        vals   = set(sample)
        primeiros = list(vals)[:10]
        if primeiros and all(v.upper() in SIGLAS_UF for v in primeiros):
            return "uf", col
        if df[col].dtype == object and _parece_nome_uf(df[col]):
            return "municipio", col
        if vals and all(normalizar(v) in REGIOES for v in list(vals)[:5]):
            return "regiao", col
        nm = col.lower()
        if any(k in nm for k in ("municipio","município","cidade","nm_mun","cd_mun")):
            return "municipio", col
        if any(k in nm for k in ("uf","estado","sigla_uf")):
            return "uf", col
        if any(k in nm for k in ("regiao","região","nm_regiao")):
            return "regiao", col
    return "uf", (df.columns[0] if len(df.columns) else "")


# ── Start ──────────────────────────────────────────────────────────────────────
def preaquecer():
    """Carrega as geometrias em background para a primeira requisição não pagar o custo."""
    for n in ("uf", "municipio"):
        threading.Thread(target=get_gdf, args=(n,), daemon=True).start()


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", 5000))
    preaquecer()
    print("=" * 50)
    print("  CNM Sistema de Mapas")
    print(f"  Acesse: http://localhost:{porta}")
    print("=" * 50)
    from waitress import serve
    serve(app, host="0.0.0.0", port=porta, threads=4)
