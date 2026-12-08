"""Histórico das operações, salvo em %APPDATA%\\MeuNotebook\\historico.json."""
import json
import os
import threading
from datetime import datetime

from . import util

_trava = threading.Lock()


def _arquivo():
    return os.path.join(util.pasta_dados(), "historico.json")


def carregar():
    try:
        with open(_arquivo(), encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, list) else []
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as erro:
        # arquivo estragado: guarda uma cópia e começa outro, sem derrubar o app
        util.registrar_erro("historico.json ilegível", erro)
        try:
            os.replace(_arquivo(), _arquivo() + f".estragado-{datetime.now():%Y%m%d%H%M%S}")
        except OSError:
            pass
        return []


def registrar(acao, antes, depois, liberado=0):
    with _trava:
        dados = carregar()
        dados.append({"data": datetime.now().strftime("%d/%m/%Y %H:%M"), "acao": acao,
                      "antes": antes, "depois": depois, "liberado": int(max(liberado, 0))})
        temporario = _arquivo() + ".tmp"
        with open(temporario, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        os.replace(temporario, _arquivo())


def total_liberado():
    return sum(r.get("liberado", 0) for r in carregar())
