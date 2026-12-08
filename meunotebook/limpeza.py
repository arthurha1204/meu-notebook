"""Itens de limpeza: medir (nunca apaga) e limpar.

PARA ADICIONAR UMA NOVA OPÇÃO DE LIMPEZA: crie uma entrada em ITENS.
Se for só "apagar o conteúdo de uma pasta", informe `pasta` e pronto.
"""
import ctypes
import glob
import os
import sys
import time
from ctypes import wintypes

from . import arquivos, util

DIA = 86400


def _windows():
    return os.environ.get("SystemRoot", r"C:\Windows")


def _temp_usuario():
    pasta = os.path.join(os.environ["LOCALAPPDATA"], "Temp")
    return os.environ.get("TEMP", pasta) if os.path.basename(os.environ.get("TEMP", "")).lower() in ("temp", "tmp") else pasta


ITENS = {
    "temp_usuario": {"nome": "Temporários do usuário (%TEMP%)", "admin": False,
                     "pasta": _temp_usuario, "idade": DIA},
    "temp_windows": {"nome": "Temporários do Windows (C:\\Windows\\Temp)", "admin": True,
                     "pasta": lambda: os.path.join(_windows(), "Temp"), "idade": DIA},
    "lixeira": {"nome": "Lixeira", "admin": False, "especial": "lixeira"},
    "update": {"nome": "Cache do Windows Update", "admin": True,
               "pasta": lambda: os.path.join(_windows(), "SoftwareDistribution", "Download"),
               "idade": 0, "servicos": ["wuauserv", "bits"]},
    "miniaturas": {"nome": "Cache de miniaturas", "admin": False,
                   "padrao": lambda: os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows",
                                                  "Explorer", "thumbcache_*.db")},
}


# ---------- Lixeira ----------
class _InfoLixeira(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


def medir_lixeira():
    info = _InfoLixeira(cbSize=ctypes.sizeof(_InfoLixeira))
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return 0, 0
    return info.i64Size, info.i64NumItems


def _esvaziar_lixeira():
    # sem janela de confirmação do Windows (o app já confirmou), sem som e sem barra
    ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x1 | 0x2 | 0x4)


# ---------- Medição ----------
def _protegidas():
    """Pastas que nunca são tocadas (os arquivos do próprio app quando empacotado)."""
    return [os.path.normcase(p) for p in (getattr(sys, "_MEIPASS", None),) if p]


def _alvos(item, ao_negar=None):
    """Lista (caminho, bytes) dos arquivos que seriam apagados."""
    definicao = ITENS[item]
    if "padrao" in definicao:
        for caminho in glob.glob(definicao["padrao"]()):
            try:
                yield caminho, os.path.getsize(caminho)
            except OSError:
                pass
        return
    limite = time.time() - definicao["idade"]
    protegidas = _protegidas()
    for _pai, entrada, st, eh_pasta in arquivos.percorrer(definicao["pasta"](), ao_negar):
        if eh_pasta or (definicao["idade"] and st.st_mtime > limite):
            continue
        normal = os.path.normcase(arquivos.curto(entrada.path))
        if any(normal.startswith(p) for p in protegidas):
            continue
        yield entrada.path, arquivos.ocupado(st)


def medir(item):
    """Devolve (bytes, quantidade). (None, None) significa que precisa de administrador."""
    if ITENS[item].get("especial") == "lixeira":
        return medir_lixeira()
    negadas = []
    total = quantidade = 0
    for _caminho, bytes_ in _alvos(item, negadas.append):
        total += bytes_
        quantidade += 1
    if "pasta" in ITENS[item] and quantidade == 0 and negadas:
        raiz = os.path.normcase(arquivos.longo(ITENS[item]["pasta"]()))
        if any(os.path.normcase(n) == raiz for n in negadas):
            return None, None
    return total, quantidade


# ---------- Limpeza ----------
def _servicos(nomes, acao):
    """Para/inicia serviços; devolve os que realmente mudaram de estado."""
    mudados = []
    for nome in nomes:
        codigo, _ = util.rodar(["net", acao, nome], timeout=60)
        if codigo == 0:
            mudados.append(nome)
    return mudados


def _remover_pastas_vazias(raiz, idade):
    pastas = [e.path for _p, e, st, eh in arquivos.percorrer(raiz)
              if eh and st.st_mtime < time.time() - idade]
    for pasta in sorted(pastas, key=len, reverse=True):
        try:
            os.rmdir(pasta)  # só apaga se estiver vazia
        except OSError:
            pass


def limpar(item, avisar=lambda texto, fracao=None: None):
    """Apaga o item. Arquivos em uso são ignorados. Devolve dict com o resumo."""
    definicao = ITENS[item]
    nome = definicao["nome"]
    if definicao.get("especial") == "lixeira":
        bytes_, quantidade = medir_lixeira()
        avisar(f"Esvaziando a Lixeira… {util.numero(quantidade)} itens")
        if quantidade:
            _esvaziar_lixeira()
        sobrou, _ = medir_lixeira()
        return {"item": nome, "apagados": quantidade, "bytes": max(bytes_ - sobrou, 0), "ignorados": 0}

    parados = _servicos(definicao.get("servicos", []), "stop")
    apagados = ignorados = liberado = 0
    try:
        alvos = list(_alvos(item))
        for indice, (caminho, bytes_) in enumerate(alvos, 1):
            try:
                os.remove(caminho)
                apagados += 1
                liberado += bytes_
            except OSError:
                ignorados += 1
            if indice % 50 == 0 or indice == len(alvos):
                avisar(f"{nome}: {util.numero(apagados)} arquivos apagados", indice / len(alvos))
        if "pasta" in definicao:
            _remover_pastas_vazias(definicao["pasta"](), definicao["idade"])
    finally:
        _servicos(parados, "start")
    return {"item": nome, "apagados": apagados, "bytes": liberado, "ignorados": ignorados}


# ---------- Downloads antigos (só vão para a Lixeira, e só os que você escolher) ----------
def pastas_downloads():
    """A pasta Downloads configurada no Windows e a padrão do usuário."""
    candidatas = [util.pasta_downloads(), os.path.join(os.path.expanduser("~"), "Downloads")]
    unicas = {os.path.normcase(os.path.abspath(p)): os.path.abspath(p) for p in candidatas if os.path.isdir(p)}
    return list(unicas.values())


def _raiz_de_disco(pasta):
    return os.path.splitdrive(os.path.abspath(pasta))[1] in ("\\", "")


def _candidatos_download(pasta):
    # SEGURANÇA: se "Downloads" for um disco inteiro (ex.: D:\), olha só os arquivos
    # soltos na raiz. Nunca entra nas pastas, que podem ser projetos e documentos.
    if not _raiz_de_disco(pasta):
        for _pai, entrada, st, eh_pasta in arquivos.percorrer(pasta):
            if not eh_pasta:
                yield arquivos.curto(entrada.path), st
        return
    with os.scandir(pasta) as itens:
        for entrada in itens:
            st = entrada.stat(follow_symlinks=False)
            oculto_ou_sistema = st.st_file_attributes & (0x2 | 0x4)
            if entrada.is_file(follow_symlinks=False) and not oculto_ou_sistema:
                yield entrada.path, st


def downloads_antigos(dias=183, pastas=None):
    limite = time.time() - dias * DIA
    achados = []
    for pasta in pastas or pastas_downloads():
        for caminho, st in _candidatos_download(pasta):
            chegada = max(st.st_mtime, getattr(st, "st_birthtime", st.st_mtime))
            if chegada < limite:
                achados.append((caminho, arquivos.ocupado(st), chegada))
    return sorted(achados, key=lambda a: a[1], reverse=True)


class _OperacaoArquivo(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p),
                ("pTo", ctypes.c_void_p), ("fFlags", ctypes.c_ushort), ("fAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]


def enviar_para_lixeira(caminho):
    """True se o arquivo foi para a Lixeira. Se não couber nela, o Windows pergunta antes."""
    if len(caminho) >= 260 or not os.path.exists(caminho):
        return False
    origem = ctypes.create_unicode_buffer(os.path.abspath(caminho) + "\0")
    op = _OperacaoArquivo(wFunc=3, pFrom=ctypes.cast(origem, ctypes.c_void_p),
                          fFlags=0x40 | 0x10 | 0x4 | 0x400 | 0x4000)
    codigo = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return codigo == 0 and not op.fAborted and not os.path.exists(caminho)
