"""Transforma o resultado da busca de mapas do Firecrawl em lista de prospecção.

Uso: python gerar_lista.py dados/busca-AAAA-MM-DD.json

contatos.csv    -> comércios sem site próprio e com celular (só acrescenta; nunca
                   apaga nem altera linhas que já existem, para preservar o status)
descartados.csv -> os outros desta busca, com o motivo
"""
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

PASTA = Path(__file__).resolve().parent
CAMPOS = ["status", "whatsapp", "cidade", "tipo", "nome", "celular", "link_atual",
          "url", "nota", "avaliacoes", "endereco", "mapa", "id"]

# Domínios que NÃO contam como site próprio.
SEM_SITE = {
    "rede social": ["instagram.com", "facebook.com", "fb.com", "tiktok.com"],
    "pagina de links": ["linktr.ee", "campsite.bio", "beacons.ai", "bio.link",
                        "bio.site", "keepo.io", "keepo.bio"],
    "whatsapp": ["wa.me", "whatsapp.com", "contate.me"],
    "agendamento": ["trinks.com", "cashbarber.com.br", "frizzar.com.br", "booksy.com",
                    "appbarber.com.br", "inbarberapp.com", "sheerme.com",
                    "salao99.com.br", "fresha.com"],
}
# O link esconde o destino: alguém precisa abrir para saber.
ENCURTADORES = ["bit.ly", "tinyurl.com", "jim.com", "goo.su", "fidelizacard.com.br"]
# Redes que têm site, mesmo quando a unidade não mostra.
REDES = ["gassi", "diniz", "zeiss", "qualiótica", "mercadão dos óculos", "opticalia", "espaço facial",
         "apaixonados por quatro patas", "hv clínica veterinária", "visão solidária", "face doctor"]


def do_dominio(host, dominios):
    return any(host == d or host.endswith("." + d) for d in dominios)


def classificar(url):
    """Devolve o tipo do link: nenhum, um dos SEM_SITE, conferir ou site."""
    if not url:
        return "nenhum"
    host = (urlparse(url if "://" in url else "//" + url).hostname or "").lower()
    for tipo, dominios in SEM_SITE.items():
        if do_dominio(host, dominios):
            return tipo
    return "conferir" if do_dominio(host, ENCURTADORES) else "site"


def celular_br(fone):
    return bool(re.fullmatch(r"\+55\d{2}9\d{8}", fone or ""))


def motivo_descarte(lugar):
    link = classificar(lugar["website"])
    if any(rede in lugar["name"].lower() for rede in REDES):
        return "rede com site"
    if link == "site":
        return "tem site"
    if link == "conferir":
        return "conferir link"
    if not celular_br(lugar["phone_e164"]):
        return "sem celular"
    if lugar["business_status"] in ("permanently_closed", "temporarily_closed"):
        return "fechado"
    return None


def linha(lugar, tag):
    cidade, _, tipo = tag.partition("-")
    return {
        "status": "novo", "whatsapp": "a confirmar", "cidade": cidade, "tipo": tipo,
        "nome": lugar["name"], "celular": lugar["phone"] or "",
        "link_atual": classificar(lugar["website"]), "url": lugar["website"] or "",
        "nota": lugar["rating"], "avaliacoes": lugar["review_count"],
        "endereco": lugar["address"], "mapa": lugar["maps_url"], "id": lugar["feature_id"],
    }


def ler(caminho):
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def gravar(caminho, campos, linhas):
    with caminho.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, campos, delimiter=";")
        w.writeheader()
        w.writerows(linhas)


def main(arquivo):
    sys.stdout.reconfigure(encoding="utf-8")
    busca = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    contatos = ler(PASTA / "contatos.csv")
    ids = {c["id"] for c in contatos}
    fones = {re.sub(r"\D", "", c["celular"]) for c in contatos}
    novos, descartados, repetidos, vistos = [], [], 0, set()

    # Redes: se uma unidade tem site, as outras com o mesmo telefone também têm.
    com_site = {lugar["phone_e164"] for op in busca["ops"] if op["status"] == "completed"
                for r in op["data"]["results"] if not r.get("error")
                for lugar in r["data"]["results"]
                if lugar["phone_e164"] and classificar(lugar["website"]) == "site"}

    for op in busca["ops"]:
        if op["status"] != "completed":
            print(f"AVISO: busca {op['tag']} falhou: {op['error']}")
            continue
        for resultado in op["data"]["results"]:
            if resultado.get("error"):
                print(f"AVISO: busca {op['tag']} falhou: {resultado['error']}")
                continue
            for lugar in resultado["data"]["results"]:
                fone = re.sub(r"\D", "", lugar["phone"] or "")
                if lugar["feature_id"] in ids | vistos or (fone and fone in fones):
                    repetidos += 1
                    continue
                vistos.add(lugar["feature_id"])
                motivo = motivo_descarte(lugar)
                if not motivo and lugar["phone_e164"] in com_site:
                    motivo = "tem site (outra unidade)"
                if motivo:
                    descartados.append({"motivo": motivo, **linha(lugar, op["tag"])})
                else:
                    fones.add(fone)
                    novos.append(linha(lugar, op["tag"]))

    gravar(PASTA / "contatos.csv", CAMPOS, contatos + novos)
    gravar(PASTA / "descartados.csv", ["motivo"] + CAMPOS, descartados)
    print(f"{len(novos)} novos, {len(descartados)} descartados, {repetidos} repetidos, "
          f"{len(contatos) + len(novos)} contatos no total")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
