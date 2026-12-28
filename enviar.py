"""Apoio ao envio diário. Não envia nada: abre a conversa com o texto e anota o resultado.

São duas mensagens: o cumprimento e, só depois que uma pessoa responder, a proposta.

python enviar.py lote                      -> contatos deste horário e quem está em andamento
python enviar.py ver ID                    -> abre a conversa sem texto, para ler a resposta
python enviar.py abrir ID                  -> abre com o texto certo (cumprimento ou proposta)
python enviar.py marcar ID enviado         -> anota depois de ver a mensagem na conversa
python enviar.py marcar ID respondeu       -> uma pessoa respondeu; libera a proposta
python enviar.py marcar ID usuario         -> recusou, perguntou algo ou é dúvida: fica com o usuário
python enviar.py marcar ID sem_whatsapp    -> número que não está no WhatsApp
"""
import os
import re
import sys
from datetime import date, datetime
from urllib.parse import quote

from gerar_lista import CAMPOS, PASTA, gravar, ler

LIMITE_DIA = 28      # cumprimentos por dia; propostas a quem respondeu não contam
LIMITE_HORARIO = 14  # metade de manhã (até 12h59), metade à tarde
RETORNO = date(2026, 12, 26)  # nada sai antes disso
FOLGAS = {date(2027, 1, 1)}  # dias em que o usuário pediu para não enviar
HORARIOS = [(10, 13), (15, 18)]  # se o computador ligar fora disso, espera o próximo
FORA = {"barbearia", "salao"}  # o foco agora são clínicas, óticas e lojas
CIDADES = ["marica", "niteroi", "rio"]
PROPOSTA = ("Sabe quando o cliente chama no WhatsApp perguntando se vocês fazem tal coisa, quanto custa, "
            "que horas abre? Eu uso inteligência artificial pra montar um sistema com o portfólio de vocês "
            "e chamada rápida pro WhatsApp, onde o cliente já vê tudo e chega decidido. "
            "Posso te mostrar um exemplo, sem compromisso?")
CONTATOS, ENVIOS = PASTA / "contatos.csv", PASTA / "dados" / "envios.csv"
CAMPOS_ENVIO = ["data", "id", "nome", "hora", "mensagem"]


def motivo_parado(agora):
    """Por que não pode enviar agora, ou None se pode."""
    dia = agora.date()
    if dia < RETORNO:
        return f"envios parados até {RETORNO:%d/%m/%Y}"
    if dia in FOLGAS:
        return "dia de folga"
    if dia.weekday() == 6:
        return "domingo"
    if not any(ini <= agora.hour < fim for ini, fim in HORARIOS):
        return "fora dos horários de envio (10h às 13h e 15h às 18h)"
    return None


def periodo(hora):
    return "manha" if hora < 13 else "tarde"


def cumprimento(agora):
    return ("Bom dia" if agora.hour < 12 else "Boa tarde" if agora.hour < 18 else "Boa noite") + ", eu me chamo Nicholas Garcia, tudo bem?"


def restantes(agora):
    """Cumprimentos que ainda cabem neste horário, sem passar do limite do dia."""
    if motivo_parado(agora):
        return 0
    hoje = [e for e in ler(ENVIOS)
            if e["data"] == agora.date().isoformat() and e.get("mensagem") != "proposta"]
    neste = [e for e in hoje if e.get("hora") and periodo(int(e["hora"][:2])) == periodo(agora.hour)]
    return max(0, min(LIMITE_DIA - len(hoje), LIMITE_HORARIO - len(neste)))


def na_fila(c):
    return c["status"] == "novo" and c["whatsapp"] != "nao" and c["tipo"] not in FORA


def mostrar(titulo, lista):
    print(f"\n{titulo}: {len(lista)}")
    for i, c in enumerate(lista, 1):
        print(i, c["id"], c["cidade"], c["tipo"], c["nome"], c["celular"], sep=" | ")


def main(args, agora=None):
    sys.stdout.reconfigure(encoding="utf-8")
    agora = agora or datetime.now()
    contatos = ler(CONTATOS)
    if args == ["lote"]:
        if motivo_parado(agora):
            print("PARADO:", motivo_parado(agora))
            return
        fila = sorted(filter(na_fila, contatos), key=lambda c: CIDADES.index(c["cidade"]))
        lote = fila[:restantes(agora)]
        mostrar("CONFERIR RESPOSTA", [c for c in contatos if c["status"] == "aguardando"])
        mostrar("PROPOSTA LIBERADA", [c for c in contatos if c["status"] == "respondeu"])
        mostrar("CUMPRIMENTAR AGORA", lote)
        print(f"\n{len(fila) - len(lote)} ficam na fila\n1a mensagem: {cumprimento(agora)}\n2a mensagem: {PROPOSTA}")
        return
    if len(args) < 2 or args[0] not in ("ver", "abrir", "marcar"):
        sys.exit(__doc__)
    c = next((c for c in contatos if c["id"] == args[1]), None)
    if not c or not (na_fila(c) or c["status"] in ("aguardando", "respondeu")):
        sys.exit("RECUSADO: contato não existe, já foi tratado ou está fora do foco")
    status, acao = c["status"], args[2:]
    if args[0] in ("ver", "abrir"):
        texto = ""
        if args[0] == "abrir":
            if motivo_parado(agora):
                sys.exit(f"RECUSADO: {motivo_parado(agora)}")
            if status == "aguardando":
                sys.exit("RECUSADO: ainda não há resposta de uma pessoa")
            if status == "novo" and restantes(agora) <= 0:
                sys.exit("RECUSADO: limite deste horário atingido")
            texto = "&text=" + quote(cumprimento(agora) if status == "novo" else PROPOSTA)
        fone = "55" + re.sub(r"\D", "", c["celular"])
        os.startfile(f"whatsapp://send?phone={fone}{texto}")
        print("aberto:", c["nome"], c["celular"])
        return
    if acao == ["enviado"] and status in ("novo", "respondeu"):
        mensagem = "cumprimento" if status == "novo" else "proposta"
        c["status"], c["whatsapp"] = ("aguardando" if status == "novo" else "enviado"), "sim"
        gravar(ENVIOS, CAMPOS_ENVIO, ler(ENVIOS) + [
            {"data": agora.date().isoformat(), "id": c["id"], "nome": c["nome"],
             "hora": agora.strftime("%H:%M"), "mensagem": mensagem}])
    elif acao == ["respondeu"] and status == "aguardando":
        c["status"] = "respondeu"
    elif acao == ["usuario"]:
        c["status"] = "com o usuario"
    elif acao == ["sem_whatsapp"] and status == "novo":
        c["status"], c["whatsapp"] = "sem whatsapp", "nao"
    else:
        sys.exit(f"RECUSADO: não dá para marcar {' '.join(acao)} com o contato em '{status}'")
    gravar(CONTATOS, CAMPOS, contatos)
    print(f"{c['status']}: {c['nome']} | restam neste horário: {restantes(agora)}")


if __name__ == "__main__":
    main(sys.argv[1:])
