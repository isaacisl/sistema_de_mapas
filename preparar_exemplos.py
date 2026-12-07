"""Gera as planilhas de exemplo de static/exemplos/ (botão "Planilhas de exemplo" na tela).

Os códigos e nomes são reais (IBGE); as colunas *_exemplo têm valores fictícios, só para
o usuário ver o formato que o sistema espera. Rodar de novo: `py preparar_exemplos.py`.
"""
import csv
import os
import random

PASTA = os.path.join(os.path.dirname(__file__), "static", "exemplos")

CAPITAIS = [
    ("1200401", "Rio Branco", "AC"), ("2704302", "Maceió", "AL"), ("1302603", "Manaus", "AM"),
    ("1600303", "Macapá", "AP"), ("2927408", "Salvador", "BA"), ("2304400", "Fortaleza", "CE"),
    ("5300108", "Brasília", "DF"), ("3205309", "Vitória", "ES"), ("5208707", "Goiânia", "GO"),
    ("2111300", "São Luís", "MA"), ("3106200", "Belo Horizonte", "MG"), ("5002704", "Campo Grande", "MS"),
    ("5103403", "Cuiabá", "MT"), ("1501402", "Belém", "PA"), ("2507507", "João Pessoa", "PB"),
    ("2611606", "Recife", "PE"), ("2211001", "Teresina", "PI"), ("4106902", "Curitiba", "PR"),
    ("3304557", "Rio de Janeiro", "RJ"), ("2408102", "Natal", "RN"), ("1100205", "Porto Velho", "RO"),
    ("1400100", "Boa Vista", "RR"), ("4314902", "Porto Alegre", "RS"), ("4205407", "Florianópolis", "SC"),
    ("2800308", "Aracaju", "SE"), ("3550308", "São Paulo", "SP"), ("1721000", "Palmas", "TO"),
]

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
           [(c, n, u, random.randint(100, 9999), random.choice(FAIXAS)) for c, n, u in CAPITAIS])
    gravar("exemplo_estados.csv", ["uf", "estado", "regiao", "valor_exemplo", "faixa_exemplo"],
           [(s, n, r, random.randint(100, 9999), random.choice(FAIXAS)) for s, n, r in ESTADOS])
    gravar("exemplo_regioes.csv", ["regiao", "valor_exemplo"],
           [(r, random.randint(1000, 99999)) for r in REGIOES])
    print("Planilhas geradas em", PASTA, ":", sorted(os.listdir(PASTA)))
