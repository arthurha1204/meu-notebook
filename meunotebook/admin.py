"""Elevação (UAC) só na hora que precisa.

O app roda como usuário comum. Para uma tarefa de administrador ele abre uma
segunda cópia de si mesmo com UAC, que executa APENAS as tarefas de TAREFAS,
escreve o andamento em um arquivo e sai.
"""
import base64
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

from . import limpeza, programas, util


class Cancelado(Exception):
    """A pessoa recusou o pedido de administrador."""


def _tarefa_limpar(args, avisar, _canal):
    return [limpeza.limpar(i, avisar) for i in args["itens"] if i in limpeza.ITENS and limpeza.ITENS[i]["admin"]]


def _tarefa_medir(args, _avisar, _canal):
    return {i: limpeza.medir(i) for i in args["itens"] if i in limpeza.ITENS}


def _tarefa_inicializacao(args, _avisar, _canal):
    programas.definir_inicializacao(args["origem"], args["nome"], bool(args["ativo"]))
    return True


def _tarefa_sleepstudy(_args, avisar, canal):
    avisar("Gerando o relatório de suspensão…")
    destino = os.path.join(canal, "sleepstudy.html")
    codigo, saida = util.rodar(["powercfg", "/sleepstudy", "/output", destino], timeout=180)
    if codigo != 0 or not os.path.exists(destino):
        raise RuntimeError(saida.strip() or "O Windows não gerou o relatório.")
    return destino


TAREFAS = {"limpar": _tarefa_limpar, "medir": _tarefa_medir,
           "inicializacao": _tarefa_inicializacao, "sleepstudy": _tarefa_sleepstudy}


def principal_admin(argv):
    """Ponto de entrada do processo elevado: --admin <tarefa> <canal> <argumentos em base64>."""
    tarefa, canal, codificado = argv[0], argv[1], argv[2]
    args = json.loads(base64.b64decode(codificado))

    def avisar(texto, fracao=None):
        with open(os.path.join(canal, "andamento.txt"), "a", encoding="utf-8") as f:
            f.write(json.dumps([texto, fracao]) + "\n")

    try:
        resposta = {"ok": True, "dados": TAREFAS[tarefa](args, avisar, canal)}
    except Exception as erro:  # a falha volta como mensagem para o app principal
        util.registrar_erro(f"tarefa admin {tarefa}", erro)
        resposta = {"ok": False, "erro": str(erro)}
    with open(os.path.join(canal, "resultado.json"), "w", encoding="utf-8") as f:
        json.dump(resposta, f)
    return 0


class _Execucao(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", wintypes.ULONG), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                ("dwHotKey", wintypes.DWORD), ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]


def comando_do_app(*extras):
    """(programa, argumentos) para abrir o app, empacotado ou pelo Python."""
    if getattr(sys, "frozen", False):
        return sys.executable, list(extras)
    principal = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pythonw, [principal, *extras]


def executar(tarefa, args, avisar=lambda texto, fracao=None: None):
    """Roda uma tarefa como administrador e devolve o resultado."""
    if tarefa not in TAREFAS:
        raise ValueError(tarefa)
    canal = tempfile.mkdtemp(prefix="admin-", dir=util.pasta_dados())
    try:
        codificado = base64.b64encode(json.dumps(args).encode()).decode()
        programa, parametros = comando_do_app("--admin", tarefa, canal, codificado)
        info = _Execucao(cbSize=ctypes.sizeof(_Execucao), fMask=0x40, lpVerb="runas", lpFile=programa,
                         lpParameters=subprocess.list2cmdline(parametros), nShow=0)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        if not shell32.ShellExecuteExW(ctypes.byref(info)):
            raise Cancelado("Pedido de administrador cancelado.")
        kernel32 = ctypes.windll.kernel32
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        lidas = 0

        def repassar():
            nonlocal lidas
            try:
                with open(os.path.join(canal, "andamento.txt"), encoding="utf-8") as f:
                    linhas = f.readlines()
            except OSError:
                return
            for linha in linhas[lidas:]:
                if linha.endswith("\n"):
                    avisar(*json.loads(linha))
                    lidas += 1

        while kernel32.WaitForSingleObject(info.hProcess, 200) == 0x102:  # ainda rodando
            repassar()
            time.sleep(0.05)
        repassar()
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle(info.hProcess)
        try:
            with open(os.path.join(canal, "resultado.json"), encoding="utf-8") as f:
                resposta = json.load(f)
        except OSError:
            raise RuntimeError("A tarefa de administrador terminou sem responder.")
        if not resposta["ok"]:
            raise RuntimeError(resposta["erro"])
        dados = resposta["dados"]
        if tarefa == "sleepstudy":  # tira o relatório do canal antes de apagá-lo
            final = os.path.join(util.pasta_dados(), "sleepstudy.html")
            shutil.copyfile(dados, final)
            return final
        return dados
    finally:
        shutil.rmtree(canal, ignore_errors=True)
