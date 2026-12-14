#!/usr/bin/env python3
"""Baixa as tabelas oficiais do IBGE, valida, gera os arquivos e o CHANGELOG.

Uso: python scripts/atualizar.py
Só grava quando os dados tratados mudam. Se qualquer validação falhar,
termina com erro sem gravar nada (em nenhuma das tabelas).
"""
import csv
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOJE = datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")  # Brasília

FONTE_CNAE = "https://servicodados.ibge.gov.br/api/v2/cnae/subclasses"
FONTE_MUNICIPIOS = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"

UFS = set("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())

CABECALHO_CHANGELOG = "# Changelog\n\nUma linha por atualização de cada tabela. A mais recente fica no fim.\n\n"


class Invalido(Exception):
    pass


def baixar(url, tentativas=4):
    pedido = urllib.request.Request(url, headers={
        "User-Agent": "fontes-de-referencia",
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
    })
    for n in range(1, tentativas + 1):
        try:
            with urllib.request.urlopen(pedido, timeout=120) as resposta:
                corpo = resposta.read()
            # A API do IBGE pode responder comprimida.
            if corpo[:2] == b"\x1f\x8b":
                corpo = gzip.decompress(corpo)
            json.loads(corpo)
            return corpo
        except Exception as erro:
            if n == tentativas:
                raise Invalido(f"falha ao baixar {url}: {erro}")
            time.sleep(10 * n)


def limpar(texto):
    return " ".join(str(texto).split())


def tratar_cnae(dados):
    registros = []
    for item in dados:
        classe = item["classe"]
        grupo = classe["grupo"]
        divisao = grupo["divisao"]
        secao = divisao["secao"]
        codigo = str(item["id"])
        nivel = lambda n: {"codigo": str(n["id"]), "descricao": limpar(n["descricao"])}
        registros.append({
            "codigo": codigo,
            "codigo_formatado": f"{codigo[:4]}-{codigo[4]}/{codigo[5:]}",
            "descricao": limpar(item["descricao"]),
            "classe": nivel(classe),
            "grupo": nivel(grupo),
            "divisao": nivel(divisao),
            "secao": nivel(secao),
        })
    return sorted(registros, key=lambda r: r["codigo"])


def uf_do_municipio(item):
    # Municípios novos podem vir com "microrregiao": null.
    micro = item.get("microrregiao")
    if micro:
        return micro["mesorregiao"]["UF"]
    imediata = item.get("regiao-imediata")
    if imediata:
        return imediata["regiao-intermediaria"]["UF"]
    raise Invalido(f"município {item.get('id')} sem UF")


def tratar_municipios(dados):
    registros = []
    for item in dados:
        uf = uf_do_municipio(item)
        registros.append({
            "codigo_ibge": str(item["id"]),
            "nome": limpar(item["nome"]),
            "uf": uf["sigla"],
            "uf_nome": uf["nome"],
            "regiao": uf["regiao"]["nome"],
        })
    return sorted(registros, key=lambda r: r["codigo_ibge"])


def ordem_alfabetica(nome):
    sem_acento = unicodedata.normalize("NFKD", nome)
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).casefold(), nome


def por_uf(registros):
    grupos = {}
    for r in registros:
        grupos.setdefault(r["uf"], []).append(r["nome"])
    return {uf: sorted(grupos[uf], key=ordem_alfabetica) for uf in sorted(grupos)}


def gerar_json(objeto):
    return (json.dumps(objeto, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def achatar(registro):
    linha = {}
    for campo, valor in registro.items():
        if isinstance(valor, dict):
            for sub, v in valor.items():
                linha[f"{campo}_{sub}"] = v
        else:
            linha[campo] = valor
    return linha


def gerar_csv(registros):
    linhas = [achatar(r) for r in registros]
    saida = io.StringIO()
    escritor = csv.DictWriter(saida, fieldnames=list(linhas[0]), delimiter=";", lineterminator="\n")
    escritor.writeheader()
    escritor.writerows(linhas)
    return saida.getvalue().encode("utf-8")


def validar(tabela, registros, anteriores, chave):
    if not registros:
        raise Invalido(f"{tabela}: resposta vazia")
    codigos = [r[chave] for r in registros]
    repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
    if repetidos:
        raise Invalido(f"{tabela}: códigos repetidos: {repetidos[:10]}")
    ruins = [c for c in codigos if not re.fullmatch(r"[0-9]{7}", c)]
    if ruins:
        raise Invalido(f"{tabela}: códigos sem 7 dígitos: {ruins[:10]}")
    if chave == "codigo_ibge":
        ufs_ruins = [r["codigo_ibge"] for r in registros if r["uf"] not in UFS]
        if ufs_ruins:
            raise Invalido(f"{tabela}: UF inválida em: {ufs_ruins[:10]}")
    if anteriores and len(registros) < len(anteriores) * 0.99:
        raise Invalido(f"{tabela}: queda maior que 1% ({len(anteriores)} -> {len(registros)})")


def comparar(anteriores, registros, chave):
    antes = {r[chave]: r for r in anteriores}
    depois = {r[chave]: r for r in registros}
    return (
        sorted(depois.keys() - antes.keys()),
        sorted(antes.keys() - depois.keys()),
        sorted(c for c in antes.keys() & depois.keys() if antes[c] != depois[c]),
    )


def preparar(tabela, pasta, base, fonte, chave, tratar, extras=None):
    bruto = baixar(fonte)
    try:
        registros = tratar(json.loads(bruto))
    except (KeyError, TypeError, IndexError) as erro:
        raise Invalido(f"{tabela}: formato inesperado na API ({erro!r})")

    destino = RAIZ / pasta
    atual = destino / f"{base}.json"
    anteriores = json.loads(atual.read_text("utf-8")) if atual.exists() else []
    validar(tabela, registros, anteriores, chave)

    arquivos = {f"{base}.json": gerar_json(registros), f"{base}.csv": gerar_csv(registros)}
    for nome, funcao in (extras or {}).items():
        arquivos[nome] = gerar_json(funcao(registros))

    mudou = any(
        not (destino / nome).exists() or (destino / nome).read_bytes() != conteudo
        for nome, conteudo in arquivos.items()
    )
    return {
        "tabela": tabela, "destino": destino, "fonte": fonte, "arquivos": arquivos,
        "original": (f"original/{HOJE}_{base}.json", bruto), "mudou": mudou,
        "antes": len(anteriores), "depois": len(registros),
        "diferencas": comparar(anteriores, registros, chave),
    }


def gravar(p):
    todos = dict(p["arquivos"])
    nome_original, bruto = p["original"]
    todos[nome_original] = bruto
    for nome, conteudo in todos.items():
        caminho = p["destino"] / nome
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(conteudo)
    metadados = {
        "fonte": p["fonte"],
        "baixado_em": HOJE,
        "quantidade": p["depois"],
        "sha256": {nome: hashlib.sha256(c).hexdigest() for nome, c in todos.items()},
    }
    (p["destino"] / "metadata.json").write_bytes(gerar_json(metadados))


def linha_changelog(p):
    incluidos, removidos, alterados = p["diferencas"]
    lista = lambda codigos: f"{len(codigos)} ({', '.join(codigos)})" if codigos else "0"
    if not p["antes"]:
        detalhe = f"carga inicial, incluídos: {len(incluidos)}, removidos: 0, alterados: 0"
    else:
        detalhe = f"incluídos: {lista(incluidos)}, removidos: {lista(removidos)}, alterados: {lista(alterados)}"
    return f"- {HOJE} | {p['tabela']} | {p['fonte']} | antes: {p['antes']}, depois: {p['depois']} | {detalhe}\n"


def main():
    try:
        # Prepara e valida as duas antes de gravar qualquer uma.
        planos = [
            preparar("cnae", "cnae", "subclasses", FONTE_CNAE, "codigo", tratar_cnae),
            preparar("municipios", "municipios", "municipios", FONTE_MUNICIPIOS, "codigo_ibge",
                     tratar_municipios, {"por-uf.json": por_uf}),
        ]
    except Invalido as erro:
        print(f"ABORTADO, nada foi gravado: {erro}", file=sys.stderr)
        return 1

    mudadas = [p for p in planos if p["mudou"]]
    for p in planos:
        print(f"{p['tabela']}: {p['depois']} registros ({'atualizada' if p['mudou'] else 'sem mudança'})")
    if mudadas:
        changelog = RAIZ / "CHANGELOG.md"
        texto = changelog.read_text("utf-8") if changelog.exists() else CABECALHO_CHANGELOG
        for p in mudadas:
            gravar(p)
            texto += linha_changelog(p)
        changelog.write_bytes(texto.encode("utf-8"))

    saida = os.environ.get("GITHUB_OUTPUT")
    if saida and mudadas:
        with open(saida, "a", encoding="utf-8") as f:
            f.write(f"mensagem=Atualiza {' e '.join(p['tabela'] for p in mudadas)}: {HOJE}\n")
            f.write(f"data={HOJE}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
