"""Integração com o Windows: atalho global, instância única, ícone e início automático."""
import ctypes
import os
import subprocess
import threading
import winreg
from ctypes import wintypes

from PIL import Image, ImageDraw

from . import admin, util

user32 = ctypes.windll.user32
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.CreateMutexW.restype = kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.SetEvent.argtypes = [wintypes.HANDLE]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_guardados = []


def iniciar_atalho(ao_apertar, ao_falhar):
    """Ctrl + Alt + M em qualquer lugar do Windows (sem monitorar o teclado)."""
    def laco():
        if not user32.RegisterHotKey(None, 1, 0x0002 | 0x0001 | 0x4000, ord("M")):
            ao_falhar()
            return
        mensagem = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(mensagem), None, 0, 0) > 0:
            if mensagem.message == 0x0312:  # WM_HOTKEY
                ao_apertar()

    threading.Thread(target=laco, daemon=True).start()


def _evento_mostrar():
    return kernel32.CreateEventW(None, False, False, "MeuNotebook.mostrar")  # o mesmo para todas as cópias


def instancia_unica():
    """False se o app já está aberto (e pede para a cópia aberta aparecer)."""
    _guardados.append(kernel32.CreateMutexW(None, False, "MeuNotebook.instancia"))
    if ctypes.get_last_error() != 183:
        return True
    kernel32.SetEvent(_evento_mostrar())
    return False


def ouvir_segunda_abertura(ao_pedir):
    evento = _evento_mostrar()

    def laco():
        while kernel32.WaitForSingleObject(evento, 0xFFFFFFFF) == 0:
            ao_pedir()

    threading.Thread(target=laco, daemon=True).start()


def area_de_trabalho():
    """(esquerda, topo, direita, base) da tela sem a barra de tarefas."""
    r = wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def trazer_para_frente(janela):
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    janela.lift()
    user32.SetForegroundWindow(user32.GetAncestor(janela.winfo_id(), 2))
    janela.focus_force()


def desenhar_icone(lado=64):
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    u = lado / 64
    d.rounded_rectangle([8 * u, 10 * u, 56 * u, 44 * u], radius=5 * u, fill=(30, 41, 59), outline=(96, 165, 250), width=max(int(4 * u), 1))
    d.rounded_rectangle([2 * u, 47 * u, 62 * u, 55 * u], radius=4 * u, fill=(96, 165, 250))
    d.rectangle([17 * u, 30 * u, 24 * u, 37 * u], fill=(74, 222, 128))
    d.rectangle([29 * u, 24 * u, 36 * u, 37 * u], fill=(250, 204, 21))
    d.rectangle([41 * u, 18 * u, 48 * u, 37 * u], fill=(248, 113, 113))
    return img


def arquivo_icone():
    caminho = os.path.join(util.pasta_dados(), "icone.ico")
    if not os.path.exists(caminho):
        desenhar_icone(256).save(caminho, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    return caminho


def comando_inicio():
    programa, parametros = admin.comando_do_app("--bandeja")
    return subprocess.list2cmdline([programa, *parametros])


def inicia_com_windows():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as chave:
            winreg.QueryValueEx(chave, util.NOME_APP)
        return True
    except OSError:
        return False


def definir_inicio_com_windows(ligar):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as chave:
        if ligar:
            winreg.SetValueEx(chave, util.NOME_APP, 0, winreg.REG_SZ, comando_inicio())
        elif inicia_com_windows():
            winreg.DeleteValue(chave, util.NOME_APP)
