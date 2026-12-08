"""Modos e planos de energia.

Este notebook usa suspensão moderna (S0): Economia/Equilibrado/Desempenho são o
"modo de energia" do Windows 11, aplicado por cima do plano ativo.
"""
import ctypes
import re

from . import util

MODOS = {
    "Economia": "961cc777-2547-4f9d-8174-7d86181b8a7a",
    "Equilibrado": "00000000-0000-0000-0000-000000000000",
    "Desempenho": "ded574b5-45a0-4f42-8737-46345c09c238",
}
PLANO_EQUILIBRADO = "381b4222-f694-41f0-9685-ff5bb260df2e"


def _ler_overlay(funcao):
    guid = util.GUID()
    if getattr(ctypes.windll.powrprof, funcao)(ctypes.byref(guid)) != 0:
        return "Desconhecido"
    return next((nome for nome, g in MODOS.items() if g == str(guid)), "Outro")


def modo_atual():
    """O modo que VOCÊ escolheu."""
    return _ler_overlay("PowerGetActualOverlayScheme")


def modo_em_vigor():
    """O modo valendo agora: com bateria baixa o Windows força a economia."""
    return _ler_overlay("PowerGetEffectiveOverlayScheme")


def _aplicar_overlay(nome):
    funcao = ctypes.windll.powrprof.PowerSetActiveOverlayScheme
    funcao.argtypes = [util.GUID]
    return funcao(util.GUID.de(MODOS[nome])) == 0 and modo_atual() == nome


def definir_modo(nome):
    """Aplica o modo; se o plano atual não aceitar, muda para o Equilibrado e tenta de novo."""
    if _aplicar_overlay(nome):
        return
    definir_plano(PLANO_EQUILIBRADO)
    if not _aplicar_overlay(nome):
        raise RuntimeError("O Windows não aceitou este modo de energia.")


def planos():
    """Lista de (guid, nome, ativo)."""
    _codigo, saida = util.rodar(["powercfg", "/list"])
    achados = re.findall(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\s+\((.*?)\)[ \t]*(\*?)", saida, re.I)
    return [(g, nome, bool(estrela)) for g, nome, estrela in achados]


def definir_plano(guid):
    codigo, saida = util.rodar(["powercfg", "/setactive", guid])
    if codigo != 0:
        raise RuntimeError(saida.strip() or "Não foi possível trocar o plano de energia.")
