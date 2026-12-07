"""Gera as imagens da página Tutorial (galeria de tipos de mapa) em static/guia/.

Cada exemplo usa uma planilha de static/exemplos/ e passa pela rota /gerar-mapa de verdade
(mesmo pipeline do app). Rodar de novo quando mudar o visual dos mapas ou as planilhas de
exemplo:  py preparar_guia.py

A lista do front fica em frontend/src/componentes/Guia.jsx (GUIA): o `id` de cada item de lá
é o nome da imagem daqui.
"""
import base64
import io
import json
import os

from PIL import Image

import app as sistema

PASTA_EX = os.path.join("static", "exemplos")
PASTA_SAIDA = os.path.join("static", "guia")
LARGURA = 720  # px; a imagem aparece com ~340 px na tela (2x para telas de alta densidade)

BASE = {
    "exportar": "false", "titulo_ativo": "false", "show_uf": "false", "show_reg": "false",
    "show_mun": "false", "tipo_legenda": "Faixa e Contagem", "k_legenda": "5",
    "loc_leg": "lower right",
}

EXEMPLOS = {
    "calor-municipios": ("exemplo_municipios.csv", {
        "nivel": "municipio", "col_geo": "codigo_ibge", "col_valor": "valor_exemplo",
        "palette": "YlOrRd", "show_uf": "true", "esp_uf": "0.5"}),
    "estados-siglas": ("exemplo_estados.csv", {
        "nivel": "uf", "col_geo": "uf", "col_valor": "valor_exemplo",
        "palette": "Blues", "rotulos": "sigla"}),
    "regioes": ("exemplo_regioes.csv", {
        "nivel": "regiao", "col_geo": "regiao", "col_valor": "valor_exemplo",
        "palette": "Greens", "rotulos": "nome", "tipo_legenda": "Nome e valor",
        "show_uf": "true", "esp_uf": "0.3", "cor_uf": "#ffffff"}),
    "categorias": ("exemplo_estados.csv", {
        "nivel": "uf", "col_geo": "uf", "col_valor": "faixa_exemplo", "tipo_viz": "categorico",
        "tipo_legenda": "Contagem", "show_reg": "true", "rotulos": "sigla",
        "cat_cores": json.dumps({"Baixo": "#2e7d32", "Médio": "#f9a825", "Alto": "#c62828"})}),
    "recorte-estado": ("exemplo_municipios.csv", {
        "nivel": "municipio", "col_geo": "codigo_ibge", "col_valor": "valor_exemplo",
        "palette": "Purples", "filtro_uf": "MG", "show_mun": "true", "esp_mun": "0.1",
        "tipo_legenda": "Natural Breaks"}),
    "recorte-regiao": ("exemplo_estados.csv", {
        "nivel": "uf", "col_geo": "uf", "col_valor": "valor_exemplo",
        "palette": "Oranges", "filtro_regiao": "Nordeste", "rotulos": "sigla",
        "tipo_legenda": "Nome e valor"}),
    "filtro-linhas": ("exemplo_municipios.csv", {
        "nivel": "municipio", "col_geo": "codigo_ibge", "col_valor": "valor_exemplo",
        "palette": "Reds", "show_uf": "true", "esp_uf": "0.5",
        "filtros": json.dumps([{"coluna": "valor_exemplo", "operador": "maior", "valor": 5000}])}),
    "contagem": ("exemplo_municipios.csv", {
        "nivel": "uf", "col_geo": "uf", "col_valor": "", "agregacao": "count",
        "palette": "YlGnBu", "rotulos": "sigla_valor", "tipo_legenda": "Sem legenda"}),
}


def gerar(cliente, nome, planilha, campos):
    form = {**BASE, **campos}
    with open(os.path.join(PASTA_EX, planilha), "rb") as f:
        form["arquivo"] = (io.BytesIO(f.read()), planilha)
    r = cliente.post("/gerar-mapa", data=form, content_type="multipart/form-data")
    dados = r.get_json()
    if r.status_code != 200:
        raise RuntimeError(f"{nome}: {dados.get('erro')}")
    png = base64.b64decode(dados["imagem"].split(",", 1)[1])
    img = Image.open(io.BytesIO(png)).convert("RGB")
    img.thumbnail((LARGURA, LARGURA * 2))
    destino = os.path.join(PASTA_SAIDA, f"{nome}.webp")
    img.save(destino, "WEBP", quality=82, method=6)
    print(f"  {destino}  {img.size[0]}x{img.size[1]}  {os.path.getsize(destino) // 1024} KB")


if __name__ == "__main__":
    os.makedirs(PASTA_SAIDA, exist_ok=True)
    cliente = sistema.app.test_client()
    for nome, (planilha, campos) in EXEMPLOS.items():
        gerar(cliente, nome, planilha, campos)
