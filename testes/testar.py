"""Testes que não mexem nos seus arquivos.

Leitura no notebook de verdade; exclusão apenas dentro de uma pasta falsa criada aqui.
Rode:  .venv\\Scripts\\python.exe testes\\testar.py
"""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
area = tempfile.mkdtemp(prefix="mn-teste-")
os.environ["MEUNOTEBOOK_DADOS"] = os.path.join(area, "dados")

from meunotebook import energia, historico, limpeza, programas, sistema, util, varredura  # noqa: E402

falhas = []


def testar(nome, funcao):
    inicio = time.time()
    try:
        resumo = funcao()
        print(f"[ok]    {nome} ({time.time() - inicio:.1f}s): {resumo}")
    except Exception as erro:
        falhas.append(nome)
        print(f"[FALHA] {nome}: {type(erro).__name__}: {erro}")


def discos():
    return " | ".join(f"{d['letra']} {util.tamanho(d['livre'])} livres ({d['pct']:.0f}%)"
                      for d in filter(None, map(sistema.disco, sistema.DISCOS)))


def medidas():
    return "; ".join(f"{k}={'precisa admin' if b is None else util.tamanho(b)}"
                     for k, (b, _n) in ((k, limpeza.medir(k)) for k in limpeza.ITENS))


def instalados():
    lista = programas.instalados()
    maiores = sorted(lista, key=lambda p: p["bytes"] or 0, reverse=True)[:3]
    return f"{len(lista)} programas; maiores: " + ", ".join(f"{p['nome']} {util.tamanho(p['bytes'])}" for p in maiores)


def inicio():
    lista = programas.inicializacao()
    return f"{len(lista)} itens ({sum(p['ativo'] for p in lista)} ativos): " + ", ".join(p["nome"] for p in lista)


def processos():
    lista = programas.processos()
    assert not [g for g in lista if g["nome"].lower() in ("explorer.exe", "svchost.exe", "msmpeng.exe")]
    return ", ".join(f"{g['nome']} {util.tamanho(g['ram'])}" for g in lista[:5])


def leitor_winget():
    tabela = ("Nome      ID          Versão  Disponível Origem\n" + "-" * 48 + "\n"
              "Git       Git.Git     2.42.0  2.51.0     winget\n1 atualização disponível.\n")
    achados = programas.interpretar_winget(tabela)
    assert achados == [{"nome": "Git", "id": "Git.Git", "atual": "2.42.0", "nova": "2.51.0"}], achados
    return "tabela de exemplo lida corretamente"


def winget():
    lista = programas.atualizacoes()
    return f"{len(lista)} atualizações: " + ", ".join(a["nome"] for a in lista[:6])


def varrer_pasta():
    r = varredura.varrer("C:", raiz=os.path.join(os.path.expanduser("~"), "Documents"))
    tipos = ", ".join(f"{t} {util.tamanho(b)}" for t, b in r["tipos"].items())
    assert r["totais"][r["raiz"]] == sum(r["tipos"].values()), "soma das pastas não bate"
    return f"{r['arquivos']} arquivos; {tipos}; maior: {varredura.maiores_pastas(r, r['raiz'], 1)[0][0]}"


def downloads():
    pastas = limpeza.pastas_downloads()
    lista = limpeza.downloads_antigos()
    for caminho, _b, _d in lista:  # em raiz de disco, nada de dentro de subpastas
        for pasta in pastas:
            if os.path.splitdrive(pasta)[1] == "\\" and caminho.lower().startswith(pasta.lower()):
                assert os.path.dirname(caminho).lower() == pasta.lower(), f"entrou em subpasta: {caminho}"
    return f"pastas {pastas}; {len(lista)} com mais de 6 meses ({util.tamanho(sum(b for _c, b, _d in lista))})"


def limpeza_segura():
    """Prova que: apaga o que é antigo, poupa o recente e NÃO atravessa junção."""
    alvo, fora = os.path.join(area, "alvo"), os.path.join(area, "fora")
    os.makedirs(os.path.join(alvo, "sub"))
    os.makedirs(fora)
    velho, novo, precioso = (os.path.join(alvo, "sub", "velho.tmp"), os.path.join(alvo, "novo.tmp"),
                             os.path.join(fora, "precioso.txt"))
    for caminho in (velho, novo, precioso):
        with open(caminho, "w") as f:
            f.write("x" * 1000)
    antigo = time.time() - 3 * 86400
    for caminho in (velho, precioso):
        os.utime(caminho, (antigo, antigo))
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(alvo, "atalho"), fora], check=True, capture_output=True)
    limpeza.ITENS["_teste"] = {"nome": "teste", "admin": False, "pasta": lambda: alvo, "idade": 86400}
    try:
        assert limpeza.medir("_teste") == (1000, 1), limpeza.medir("_teste")
        r = limpeza.limpar("_teste")
    finally:
        del limpeza.ITENS["_teste"]
    assert r["apagados"] == 1 and not os.path.exists(velho)
    assert os.path.exists(novo), "apagou arquivo recente"
    assert os.path.exists(precioso), "ATRAVESSOU A JUNÇÃO"
    os.rmdir(os.path.join(alvo, "atalho"))
    return "antigo apagado, recente poupado, junção não atravessada"


def arquivo_em_uso():
    pasta = os.path.join(area, "uso")
    os.makedirs(pasta)
    limpeza.ITENS["_uso"] = {"nome": "uso", "admin": False, "pasta": lambda: pasta, "idade": 0}
    try:
        with open(os.path.join(pasta, "aberto.tmp"), "w") as f:
            f.write("em uso")
            f.flush()
            r = limpeza.limpar("_uso")
    finally:
        del limpeza.ITENS["_uso"]
    assert r["ignorados"] == 1 and r["apagados"] == 0, r
    return "arquivo aberto foi ignorado sem erro"


def historico_ok():
    historico.registrar("teste", "1", "2", 500)
    historico.registrar("teste", "2", "3", -10)
    assert historico.total_liberado() == 500
    return "grava e soma"


testar("Discos", discos)
testar("RAM e CPU", lambda: f"{sistema.memoria()['pct']:.0f}% de RAM, CPU {sistema.cpu():.0f}%")
testar("Tempo ligado", lambda: sistema.texto_duracao(sistema.tempo_ligado()))
testar("Bateria", lambda: f"{sistema.bateria()} / saúde {sistema.saude_bateria()}")
testar("Alertas", lambda: sistema.alertas(sistema.saude_bateria()) or "nenhum")
testar("Energia", lambda: f"modo {energia.modo_atual()}; planos {[(n, a) for _g, n, a in energia.planos()]}")
testar("Medição da limpeza", medidas)
testar("Programas instalados", instalados)
testar("Inicialização", inicio)
testar("Processos", processos)
testar("Leitor do winget", leitor_winget)
testar("winget (de verdade)", winget)
testar("Downloads antigos", downloads)
testar("Varredura (Documents)", varrer_pasta)
testar("Limpeza em pasta falsa", limpeza_segura)
testar("Arquivo em uso", arquivo_em_uso)
testar("Histórico", historico_ok)

print(f"\n{len(falhas)} falha(s){': ' + ', '.join(falhas) if falhas else ''}")
sys.exit(1 if falhas else 0)
