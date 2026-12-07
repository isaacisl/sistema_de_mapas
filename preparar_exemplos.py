"""Gera as planilhas de exemplo de static/exemplos/ (botão "Planilhas de exemplo" na tela).

Os códigos e nomes são reais (IBGE); as colunas *_exemplo têm valores fictícios, só para
o usuário ver o formato que o sistema espera. Rodar de novo: `py preparar_exemplos.py`.
"""
import csv
import os
import random

import pandas as pd

PASTA = os.path.join(os.path.dirname(__file__), "static", "exemplos")
# Lista dos municípios sai da mesma malha que o sistema usa no mapa (todo código casa)
GEO_MUNICIPIOS = os.path.join(os.path.dirname(__file__), "geodata", "municipio.parquet")

ESTADOS = [
    ("AC", "Acre", "Norte"), ("AL", "Alagoas", "Nordeste"), ("AM", "Amazonas", "Norte"),
    ("AP", "Amapá", "Norte"), ("BA", "Bahia", "Nordeste"), ("CE", "Ceará", "Nordeste"),
    ("DF", "Distrito Federal", "Centro-Oeste"), ("ES", "Espírito Santo", "Sudeste"),
    ("GO", "Goiás", "Centro-Oeste"), ("MA", "Maranhão", "Nordeste"), ("MG", "Minas Gerais", "Sudeste"),
    ("MS", "Mato Grosso do Sul", "Centro-Oeste"), ("MT", "Mato Grosso", "Centro-Oeste"),
    ("PA", "Pará", "Norte"), ("PB", "Paraíba", "Nordeste"), ("PE", "Pernambuco", "Nordeste"),
    ("PI", "Piauí", "Nordeste"), ("PR", "Paraná", "Sul"), ("RJ", "Rio de Janeiro", "Sudeste"),
    ("RN", "Rio Grande do Norte", "Nordeste"), ("RO", "Rondônia", "Norte"), ("RR", "Roraima", "Norte"),
    ("RS", "Rio Grande do Sul", "Sul"), ("SC", "Santa Catarina", "Sul"), ("SE", "Sergipe", "Nordeste"),
    ("SP", "São Paulo", "Sudeste"), ("TO", "Tocantins", "Norte"),
]

REGIOES = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]
FAIXAS = ["Baixo", "Médio", "Alto"]


def municipios():
    """(código IBGE, nome, UF) dos 5.570 municípios, por UF e nome."""
    df = pd.read_parquet(GEO_MUNICIPIOS, columns=["CD_MUN", "NM_MUN", "SIGLA_UF"])
    # A malha traz as lagoas dos Patos e Mirim como "Área Operacional"; não são municípios
    df = df[~df["NM_MUN"].str.startswith("Área Operacional")]
    df = df.sort_values(["SIGLA_UF", "NM_MUN"])
    return list(df.itertuples(index=False, name=None))


def gravar(nome, cabecalho, linhas):
    # utf-8-sig + ";" para o Excel em português abrir com acentos e colunas certas
    with open(os.path.join(PASTA, nome), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(cabecalho)
        w.writerows(linhas)


if __name__ == "__main__":
    os.makedirs(PASTA, exist_ok=True)
    random.seed(2026)  # sempre os mesmos valores fictícios
    gravar("exemplo_municipios.csv", ["codigo_ibge", "municipio", "uf", "valor_exemplo", "faixa_exemplo"],
           [(c, n, u, random.randint(100, 9999), random.choice(FAIXAS)) for c, n, u in municipios()])
    gravar("exemplo_estados.csv", ["uf", "estado", "regiao", "valor_exemplo", "faixa_exemplo"],
           [(s, n, r, random.randint(100, 9999), random.choice(FAIXAS)) for s, n, r in ESTADOS])
    gravar("exemplo_regioes.csv", ["regiao", "valor_exemplo"],
           [(r, random.randint(1000, 99999)) for r in REGIOES])
    print("Planilhas geradas em", PASTA, ":", sorted(os.listdir(PASTA)))
