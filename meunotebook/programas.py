"""Programas instalados, inicialização com o Windows, processos e atualizações (winget)."""
import ctypes
import getpass
import os
import re
import struct
import time
import winreg
from ctypes import wintypes

import psutil

from . import util

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
_DESINSTALAR = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN32 = r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
_APROVADOS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"


def _valor(chave, nome, padrao=""):
    try:
        return winreg.QueryValueEx(chave, nome)[0]
    except OSError:
        return padrao


# ---------- Instalados ----------
def instalados():
    lista, vistos = [], set()
    fontes = [(HKLM, _DESINSTALAR), (HKLM, _DESINSTALAR.replace("Software", r"Software\WOW6432Node")),
              (HKCU, _DESINSTALAR)]
    for raiz, caminho in fontes:
        try:
            base = winreg.OpenKey(raiz, caminho)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(base)[0]):
            try:
                chave = winreg.OpenKey(base, winreg.EnumKey(base, i))
            except OSError:
                continue
            nome = _valor(chave, "DisplayName")
            if not nome or _valor(chave, "SystemComponent", 0) == 1 or _valor(chave, "ParentKeyName"):
                continue
            versao = str(_valor(chave, "DisplayVersion"))
            if (nome, versao) in vistos:
                continue
            vistos.add((nome, versao))
            local = " ".join(str(_valor(chave, c)) for c in ("InstallLocation", "DisplayIcon", "UninstallString"))
            letra = re.search(r"\b([A-Za-z]):\\", local)
            data = str(_valor(chave, "InstallDate"))
            kb = _valor(chave, "EstimatedSize", 0)
            lista.append({"nome": str(nome), "bytes": kb * 1024 if isinstance(kb, int) and kb > 0 else None,
                          "data": data if re.fullmatch(r"\d{8}", data) else "",
                          "disco": letra.group(1).upper() + ":" if letra else "?"})
    return sorted(lista, key=lambda p: p["nome"].lower())


# ---------- Inicialização com o Windows ----------
def _pasta_startup(variavel):
    return os.path.join(os.environ[variavel], r"Microsoft\Windows\Start Menu\Programs\Startup")


# origem -> (raiz, chave Run ou None, pasta ou None, subchave de aprovação, precisa de admin)
_ORIGENS = {
    "Usuário": (HKCU, _RUN, None, "Run", False),
    "Todos os usuários": (HKLM, _RUN, None, "Run", True),
    "Todos (32 bits)": (HKLM, _RUN32, None, "Run32", True),
    "Pasta Inicializar": (HKCU, None, "APPDATA", "StartupFolder", False),
    "Pasta Inicializar (todos)": (HKLM, None, "PROGRAMDATA", "StartupFolder", True),
}


def _entradas(origem):
    raiz, run, variavel, _sub, _admin = _ORIGENS[origem]
    if run:
        try:
            chave = winreg.OpenKey(raiz, run)
        except OSError:
            return
        for i in range(winreg.QueryInfoKey(chave)[1]):
            nome, comando, _tipo = winreg.EnumValue(chave, i)
            if nome:
                yield nome, str(comando)
    else:
        pasta = _pasta_startup(variavel)
        if os.path.isdir(pasta):
            for nome in os.listdir(pasta):
                if nome.lower() != "desktop.ini":
                    yield nome, os.path.join(pasta, nome)


def _esta_ativo(origem, nome):
    raiz, _run, _var, sub, _admin = _ORIGENS[origem]
    try:
        with winreg.OpenKey(raiz, f"{_APROVADOS}\\{sub}") as chave:
            dados = winreg.QueryValueEx(chave, nome)[0]
        return not (dados and dados[0] & 1)  # primeiro byte ímpar = desativado
    except OSError:
        return True


def inicializacao():
    return [{"origem": origem, "nome": nome, "comando": comando,
             "ativo": _esta_ativo(origem, nome), "admin": _ORIGENS[origem][4]}
            for origem in _ORIGENS for nome, comando in _entradas(origem)]


def definir_inicializacao(origem, nome, ativo):
    """Mesmo mecanismo do Gerenciador de Tarefas: não apaga nada, dá para desfazer."""
    if origem not in _ORIGENS or nome not in dict(_entradas(origem)):
        raise ValueError("Programa de inicialização não encontrado.")
    raiz, _run, _var, sub, _admin = _ORIGENS[origem]
    agora = int((time.time() + 11644473600) * 10_000_000)
    dados = bytes([2]) + bytes(11) if ativo else bytes([3, 0, 0, 0]) + struct.pack("<Q", agora)
    with winreg.CreateKeyEx(raiz, f"{_APROVADOS}\\{sub}", 0, winreg.KEY_SET_VALUE) as chave:
        winreg.SetValueEx(chave, nome, 0, winreg.REG_BINARY, dados)


# ---------- Processos ----------
_CRITICOS = {"system", "registry", "memory compression", "explorer.exe", "dwm.exe", "csrss.exe", "winlogon.exe",
             "services.exe", "lsass.exe", "svchost.exe", "wininit.exe", "smss.exe", "fontdrvhost.exe",
             "sihost.exe", "taskhostw.exe", "ctfmon.exe", "runtimebroker.exe", "searchhost.exe",
             "startmenuexperiencehost.exe", "shellexperiencehost.exe", "textinputhost.exe", "conhost.exe"}


def _eh_do_usuario(proc, eu, windows):
    """Só programas seus: nada de sistema, de serviços ou da pasta do Windows."""
    try:
        if proc.pid <= 4 or proc.name().lower() in _CRITICOS:
            return False
        if proc.username().split("\\")[-1].lower() != eu:
            return False
        return not os.path.normcase(proc.exe()).startswith(windows)
    except (psutil.Error, OSError):
        return False


def processos(quantos=15, intervalo=0.8):
    eu = getpass.getuser().lower()
    windows = os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows")) + "\\"
    meus = {os.getpid()} | {p.pid for p in psutil.Process().parents()[:1]}
    candidatos = [p for p in psutil.process_iter() if p.pid not in meus and _eh_do_usuario(p, eu, windows)]
    for p in candidatos:
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    time.sleep(intervalo)
    grupos = {}
    for p in candidatos:
        try:
            grupo = grupos.setdefault(p.name(), {"nome": p.name(), "ram": 0, "cpu": 0.0, "procs": []})
            grupo["ram"] += p.memory_info().rss
            grupo["cpu"] += p.cpu_percent(None) / psutil.cpu_count()
            grupo["procs"].append(p)
        except psutil.Error:
            pass
    # mostra os maiores em RAM e também os maiores em CPU
    por_ram = sorted(grupos.values(), key=lambda g: g["ram"], reverse=True)[:quantos]
    por_cpu = [g for g in sorted(grupos.values(), key=lambda g: g["cpu"], reverse=True)[:5]
               if g["cpu"] >= 1 and g not in por_ram]
    return por_ram + por_cpu


def pedir_para_fechar(procs, espera=5):
    """Fecha como se você clicasse no X. Devolve os processos que continuaram abertos."""
    pids = {p.pid for p in procs if p.is_running()}
    user32 = ctypes.windll.user32

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visitar(janela, _extra):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(janela, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(janela):
            user32.PostMessageW(janela, 0x0010, 0, 0)  # WM_CLOSE
        return True

    user32.EnumWindows(visitar, 0)
    _fechados, vivos = psutil.wait_procs(procs, timeout=espera)
    return vivos


def forcar_fechamento(procs):
    for p in procs:
        try:
            p.terminate()
        except psutil.Error:
            pass
    _fechados, vivos = psutil.wait_procs(procs, timeout=5)
    return vivos


# ---------- Atualizações (winget) ----------
def interpretar_winget(saida):
    """Lê a tabela de texto do `winget upgrade` pelas posições das colunas do cabeçalho."""
    linhas = [linha.split("\r")[-1].rstrip() for linha in saida.replace("\r\n", "\n").split("\n")]
    achados, colunas = [], None
    for i, linha in enumerate(linhas):
        if re.fullmatch(r"-{10,}", linha) and i:
            colunas = [m.start() for m in re.finditer(r"\S+", linhas[i - 1])]
            continue
        if not colunas or len(colunas) < 4 or (i + 1 < len(linhas) and linhas[i + 1].startswith("-----")):
            continue
        if len(linha) <= colunas[3]:
            colunas = None
            continue
        partes = [linha[a:b].strip() for a, b in zip(colunas, colunas[1:] + [None])]
        if partes[1] and " " not in partes[1] and partes[3]:
            achados.append({"nome": partes[0], "id": partes[1], "atual": partes[2], "nova": partes[3]})
    return achados


def atualizacoes():
    try:
        codigo, saida = util.rodar(["winget", "upgrade", "--include-unknown", "--disable-interactivity"],
                                   timeout=180, codificacao="utf-8")
    except FileNotFoundError:
        raise RuntimeError("O winget não está instalado (instale o 'Instalador de Aplicativo' pela Microsoft Store).")
    achados = interpretar_winget(saida)
    # 0x8A150014 / 0x8A15002B = "nenhum programa para atualizar"
    if not achados and codigo not in (0, 0x8A150014, 0x8A15002B):
        raise RuntimeError("O winget não conseguiu listar. Rode 'winget upgrade' uma vez no PowerShell "
                           "para responder às perguntas dele e tente de novo.")
    return achados
