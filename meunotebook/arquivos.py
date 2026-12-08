"""Leitura segura do disco.

Duas regras valem para o app inteiro:
1. Nunca seguir junções nem links simbólicos (senão uma limpeza poderia sair da pasta alvo).
2. Arquivo do OneDrive que está só na nuvem não ocupa espaço no disco.
"""
import os

_ATALHO = 0x20000000               # bit "name surrogate": junção ou link simbólico
_SO_NA_NUVEM = 0x1000 | 0x40000 | 0x400000


def longo(caminho):
    """Prefixo \\\\?\\ para o Windows aceitar caminhos com mais de 260 caracteres."""
    if caminho.startswith("\\\\"):
        return caminho
    return "\\\\?\\" + os.path.abspath(caminho)


def curto(caminho):
    return caminho[4:] if caminho.startswith("\\\\?\\") else caminho


def eh_atalho(st):
    return bool(getattr(st, "st_reparse_tag", 0) & _ATALHO)


def ocupado(st):
    return 0 if st.st_file_attributes & _SO_NA_NUVEM else st.st_size


def percorrer(raiz, ao_negar=None, cancelar=None):
    """Gera (pasta_pai, entrada, stat, eh_pasta) para tudo abaixo de `raiz`."""
    pilha = [longo(raiz)]
    while pilha:
        if cancelar is not None and cancelar.is_set():
            return
        pasta = pilha.pop()
        try:
            with os.scandir(pasta) as itens:
                for entrada in itens:
                    try:
                        st = entrada.stat(follow_symlinks=False)
                        if eh_atalho(st):
                            continue
                        eh_pasta = entrada.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    if eh_pasta:
                        pilha.append(entrada.path)
                    yield pasta, entrada, st, eh_pasta
        except OSError:
            if ao_negar:
                ao_negar(pasta)
