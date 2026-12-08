"""Funções de apoio: formatação, comandos do Windows, pastas e registro de erros."""
import ctypes
import os
import subprocess
import traceback
import uuid
from datetime import datetime

NOME_APP = "MeuNotebook"
SEM_JANELA = 0x08000000  # CREATE_NO_WINDOW: comandos não piscam uma tela preta


def pasta_dados():
    """%APPDATA%\\MeuNotebook (a variável MEUNOTEBOOK_DADOS serve para os testes)."""
    base = os.environ.get("MEUNOTEBOOK_DADOS") or os.path.join(os.environ["APPDATA"], NOME_APP)
    os.makedirs(base, exist_ok=True)
    return base


def registrar_erro(contexto, erro):
    try:
        with open(os.path.join(pasta_dados(), "erros.log"), "a", encoding="utf-8") as f:
            detalhe = "".join(traceback.format_exception(type(erro), erro, erro.__traceback__))
            f.write(f"\n[{datetime.now():%d/%m/%Y %H:%M:%S}] {contexto}\n{detalhe}")
    except OSError:
        pass


def numero(valor, casas=0):
    """Número no padrão brasileiro: 1.240 ou 38,6."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def tamanho(bytes_):
    if bytes_ is None:
        return "—"
    sinal, valor = ("-" if bytes_ < 0 else ""), abs(bytes_)
    for unidade, divisor, casas in (("GB", 1024 ** 3, 1), ("MB", 1024 ** 2, 1), ("KB", 1024, 0)):
        if valor >= divisor:
            return f"{sinal}{numero(valor / divisor, casas)} {unidade}"
    return f"{sinal}{valor} B"


def rodar(comando, timeout=120, codificacao=None):
    """Executa um programa sem janela e devolve (código, saída em texto)."""
    codificacao = codificacao or f"cp{ctypes.windll.kernel32.GetOEMCP()}"
    r = subprocess.run(comando, capture_output=True, timeout=timeout,
                       creationflags=SEM_JANELA, stdin=subprocess.DEVNULL)
    saida = (r.stdout or b"") + (r.stderr or b"")
    return r.returncode, saida.decode(codificacao, errors="replace")


class GUID(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]

    @classmethod
    def de(cls, texto):
        return cls((ctypes.c_ubyte * 16)(*uuid.UUID(texto).bytes_le))

    def __str__(self):
        return str(uuid.UUID(bytes_le=bytes(self.bytes)))


def pasta_downloads():
    """Pasta Downloads verdadeira, mesmo que o Windows a tenha movido."""
    caminho = ctypes.c_wchar_p()
    guid = GUID.de("374DE290-123F-4565-9164-39C4925E467B")
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(caminho)) == 0:
        valor = caminho.value
        ctypes.windll.ole32.CoTaskMemFree(caminho)
        return valor
    return os.path.join(os.path.expanduser("~"), "Downloads")


def abrir_pasta(caminho):
    """Abre o Explorador com o arquivo selecionado."""
    if os.path.isdir(caminho):
        os.startfile(caminho)
    else:
        subprocess.Popen(f'explorer /select,"{os.path.normpath(caminho)}"')
