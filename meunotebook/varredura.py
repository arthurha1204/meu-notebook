"""Análise de um disco (somente leitura)."""
import os
import time

from . import arquivos, limpeza

UM_GB = 1024 ** 3
TIPOS = {
    "Vídeos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".m4v", ".flv", ".mpg", ".mpeg"},
    "Imagens": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".tif", ".tiff", ".raw", ".psd", ".svg"},
    "Instaladores": {".msi",".msix", ".msixbundle", ".appx", ".iso", ".apk"},
    "Compactados": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".cab"},
}


def tipo_de(nome):
    nome = nome.lower()
    ext = os.path.splitext(nome)[1]
    if ext == ".exe":  # .exe só conta como instalador se o nome indicar
        return "Instaladores" if any(p in nome for p in ("setup", "install", "-win", "_win", "x64", "x86")) else "Outros"
    return next((tipo for tipo, exts in TIPOS.items() if ext in exts), "Outros")


def varrer(letra, avisar=lambda texto, fracao=None: None, cancelar=None, usado=0, raiz=None):
    """Percorre o disco inteiro e devolve os números usados na aba Discos."""
    raiz = arquivos.longo(raiz or letra + "\\")
    proprios, pais, ordem = {raiz: 0}, {}, [raiz]
    tipos = dict.fromkeys([*TIPOS, "Outros"], 0)
    grandes, negadas = [], []
    total = quantidade = 0
    ultimo = time.time()
    for pai, entrada, st, eh_pasta in arquivos.percorrer(raiz, negadas.append, cancelar):
        if eh_pasta:
            proprios[entrada.path] = 0
            pais[entrada.path] = pai
            ordem.append(entrada.path)
            continue
        bytes_ = arquivos.ocupado(st)
        proprios[pai] += bytes_
        tipos[tipo_de(entrada.name)] += bytes_
        total += bytes_
        quantidade += 1
        if bytes_ >= UM_GB:
            grandes.append((arquivos.curto(entrada.path), bytes_))
        if time.time() - ultimo > 0.3:
            ultimo = time.time()
            avisar(f"{quantidade:,} arquivos lidos".replace(",", "."), min(total / usado, 0.99) if usado else None)

    # soma de baixo para cima: o filho sempre aparece depois do pai na lista
    totais = dict(proprios)
    filhos = {}
    for pasta in reversed(ordem[1:]):
        totais[pais[pasta]] += totais[pasta]
        filhos.setdefault(pais[pasta], []).append(pasta)
    return {"letra": letra, "raiz": raiz, "totais": totais, "proprios": proprios, "filhos": filhos,
            "tipos": tipos, "grandes": sorted(grandes, key=lambda g: g[1], reverse=True),
            "sem_acesso": len(negadas), "arquivos": quantidade,
            "cancelada": bool(cancelar and cancelar.is_set()),
            "downloads": limpeza.downloads_antigos()}


def maiores_pastas(resultado, pasta, quantas=10):
    """Lista de (nome, caminho ou None, bytes) do que há dentro de `pasta`."""
    itens = [(os.path.basename(f), f, resultado["totais"][f]) for f in resultado["filhos"].get(pasta, [])]
    if resultado["proprios"].get(pasta):
        itens.append(("(arquivos soltos nesta pasta)", None, resultado["proprios"][pasta]))
    return sorted(itens, key=lambda i: i[2], reverse=True)[:quantas]
