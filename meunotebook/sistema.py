"""Informações do notebook: discos, memória, CPU, bateria e tempo ligado."""
import os
import shutil
import tempfile
import time
import xml.etree.ElementTree as ET

import psutil

from . import util

DISCOS = ["C:", "D:"]
_cache_bateria = {"quando": 0, "dados": None}


def disco(letra):
    try:
        uso = shutil.disk_usage(letra + "\\")
    except OSError:
        return None
    return {"letra": letra, "total": uso.total, "usado": uso.used, "livre": uso.free,
            "pct": uso.used * 100 / uso.total}


def livres():
    """Espaço livre de cada disco, para comparar antes e depois."""
    return {d["letra"]: d["livre"] for d in map(disco, DISCOS) if d}


def memoria():
    m = psutil.virtual_memory()
    return {"total": m.total, "usado": m.total - m.available, "pct": m.percent}


def cpu():
    return psutil.cpu_percent(interval=None)


def tempo_ligado():
    """Segundos desde o último reinício de verdade."""
    return time.time() - psutil.boot_time()


def saude_bateria(forcar=False):
    """Capacidade atual ÷ de projeto e ciclos, lidos do relatório do próprio Windows."""
    if not forcar and _cache_bateria["dados"] is not None and time.time() - _cache_bateria["quando"] < 600:
        return _cache_bateria["dados"]
    dados = {}
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = os.path.join(pasta, "bateria.xml")
        util.rodar(["powercfg", "/batteryreport", "/xml", "/output", arquivo], timeout=60)
        if os.path.exists(arquivo):
            raiz = ET.parse(arquivo).getroot()
            ns = {"b": raiz.tag.split("}")[0].strip("{")}
            bat = raiz.find("b:Batteries/b:Battery", ns)
            if bat is not None:
                def inteiro(campo):
                    texto = (bat.findtext(f"b:{campo}", default="", namespaces=ns) or "").strip()
                    return int(texto) if texto.isdigit() else 0
                projeto, atual = inteiro("DesignCapacity"), inteiro("FullChargeCapacity")
                if projeto and atual:
                    dados = {"saude": atual * 100 / projeto, "projeto": projeto,
                             "atual": atual, "ciclos": inteiro("CycleCount")}
    _cache_bateria.update(quando=time.time(), dados=dados)
    return dados


def bateria():
    b = psutil.sensors_battery()
    return None if b is None else {"pct": b.percent, "tomada": b.power_plugged}


def texto_duracao(segundos):
    dias, resto = divmod(int(segundos), 86400)
    horas, resto = divmod(resto, 3600)
    return f"{dias} d {horas} h {resto // 60} min" if dias else f"{horas} h {resto // 60} min"


def alertas(saude=None):
    lista = []
    for d in filter(None, map(disco, DISCOS)):
        if d["pct"] > 90:
            lista.append(f"Disco {d['letra']} acima de 90% ({util.tamanho(d['livre'])} livres).")
    if tempo_ligado() > 7 * 86400:
        lista.append(f"Faz {int(tempo_ligado() // 86400)} dias que o notebook não é reiniciado.")
    if saude and saude.get("saude", 100) < 70:
        lista.append(f"Bateria com {saude['saude']:.0f}% de saúde (abaixo de 70%).")
    return lista
