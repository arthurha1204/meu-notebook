"""Aba Discos: o que ocupa espaço. Só lê, não apaga nada."""
import threading
from datetime import datetime

import customtkinter as ctk

from ... import arquivos, sistema, util, varredura
from .. import comum
from . import Aba

VISOES = ["Maiores pastas", "Por tipo", "Arquivos acima de 1 GB", "Downloads antigos"]


class AbaDiscos(Aba):
    def montar(self):
        self.resultados = {}
        self.pasta = None
        self.cancelar = None

        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=8)
        self.disco = ctk.CTkSegmentedButton(topo, values=sistema.DISCOS, command=lambda _v: self._trocar_disco())
        self.disco.set("C:")
        self.disco.pack(side="left")
        self.botao = comum.botao(topo, "Analisar", self.analisar, width=100)
        self.botao.pack(side="left", padx=8)
        self.estado = comum.texto(topo, "Clique em Analisar.", 12, cor=comum.CINZA)
        self.estado.pack(side="left", fill="x", expand=True)
        self.progresso = ctk.CTkProgressBar(self, height=6)
        self.progresso.set(0)
        self.progresso.pack(fill="x", padx=8, pady=6)
        self.visao = ctk.CTkSegmentedButton(self, values=VISOES, command=lambda _v: self.desenhar())
        self.visao.set(VISOES[0])
        self.visao.pack(pady=(0, 6))
        self.corpo = ctk.CTkScrollableFrame(self)
        self.corpo.pack(fill="both", expand=True, padx=8)

    def _trocar_disco(self):
        r = self.resultados.get(self.disco.get())
        self.pasta = r["raiz"] if r else None
        self.desenhar()

    def analisar(self):
        if self.cancelar is not None:
            self.cancelar.set()
            return
        letra = self.disco.get()
        dados = sistema.disco(letra)
        if dados is None:
            comum.informar(self.janela, f"O disco {letra} não foi encontrado.")
            return
        self.cancelar = threading.Event()
        cancelar = self.cancelar
        self.botao.configure(text="Cancelar")
        self.progresso.set(0)

        def avisar(texto, fracao=None):
            self.app.na_ui(self._andamento, texto, fracao)

        self.app.em_segundo_plano(
            lambda: varredura.varrer(letra, avisar, cancelar, dados["usado"]), self._pronto, self._falhou)

    def _andamento(self, texto, fracao):
        if self.cancelar is not None:
            self.estado.configure(text=texto)
            if fracao is not None:
                self.progresso.set(fracao)

    def _terminar(self):
        self.cancelar = None
        self.botao.configure(text="Analisar")

    def _falhou(self, erro):
        self._terminar()
        self.estado.configure(text="A análise falhou.")
        self.app.mostrar_erro(erro)

    def _pronto(self, r):
        self._terminar()
        self.resultados[r["letra"]] = r
        self.progresso.set(1)
        aviso = "Análise cancelada (números parciais). " if r["cancelada"] else ""
        self.estado.configure(text=f"{aviso}{r['letra']} {util.numero(r['arquivos'])} arquivos · "
                                   f"{r['sem_acesso']} pastas sem permissão")
        self.disco.set(r["letra"])
        self._trocar_disco()

    def desenhar(self):
        for filho in self.corpo.winfo_children():
            filho.destroy()
        r = self.resultados.get(self.disco.get())
        if not r:
            comum.texto(self.corpo, "Ainda não analisado.", cor=comum.CINZA).pack(padx=8, pady=8)
            return
        {VISOES[0]: self._pastas, VISOES[1]: self._tipos,
         VISOES[2]: self._grandes, VISOES[3]: self._downloads}[self.visao.get()](r)

    def _linha_grafico(self, nome, bytes_, maximo, ao_clicar=None):
        linha = ctk.CTkFrame(self.corpo, fg_color="transparent")
        linha.pack(fill="x", pady=2)
        linha.columnconfigure(1, weight=1)
        rotulo = nome if len(nome) <= 34 else nome[:33] + "…"
        if ao_clicar:
            comum.botao(linha, rotulo + "  ›", ao_clicar, True, width=270, anchor="w").grid(row=0, column=0)
        else:
            comum.texto(linha, rotulo, width=270).grid(row=0, column=0)
        barra = ctk.CTkProgressBar(linha, height=14, progress_color=comum.AZUL)
        barra.set(bytes_ / maximo if maximo else 0)
        barra.grid(row=0, column=1, sticky="ew", padx=10)
        comum.texto(linha, util.tamanho(bytes_), width=90, anchor="e").grid(row=0, column=2)

    def _pastas(self, r):
        topo = ctk.CTkFrame(self.corpo, fg_color="transparent")
        topo.pack(fill="x", pady=(0, 6))
        if self.pasta != r["raiz"]:
            comum.botao(topo, "‹ Voltar", lambda: self._ir(self._pai(r)), True, width=80).pack(side="left", padx=(0, 8))
        comum.texto(topo, arquivos.curto(self.pasta), 12, cor=comum.CINZA).pack(side="left")
        comum.botao(topo, "Abrir no Explorador", lambda p=arquivos.curto(self.pasta): util.abrir_pasta(p),
                    True, width=140).pack(side="right")
        itens = varredura.maiores_pastas(r, self.pasta)
        maximo = itens[0][2] if itens else 0
        for nome, caminho, bytes_ in itens:
            clicar = (lambda c=caminho: self._ir(c)) if caminho else None
            self._linha_grafico(nome, bytes_, maximo, clicar)

    def _pai(self, r):
        return next((p for p, filhos in r["filhos"].items() if self.pasta in filhos), r["raiz"])

    def _ir(self, caminho):
        self.pasta = caminho
        self.desenhar()

    def _tipos(self, r):
        maximo = max(r["tipos"].values(), default=0)
        for tipo, bytes_ in sorted(r["tipos"].items(), key=lambda t: t[1], reverse=True):
            self._linha_grafico(tipo, bytes_, maximo)

    def _lista_arquivos(self, itens, vazio):
        if not itens:
            comum.texto(self.corpo, vazio, cor=comum.CINZA).pack(padx=8, pady=8)
        for caminho, descricao in itens[:200]:
            linha = ctk.CTkFrame(self.corpo, fg_color=comum.CARTAO)
            linha.pack(fill="x", pady=2)
            comum.botao(linha, "Abrir pasta", lambda c=caminho: util.abrir_pasta(c), True, width=90).pack(side="right", padx=6, pady=4)
            nome = comum.texto(linha, f"{descricao}\n{caminho}", 12, wraplength=720, cursor="hand2")
            nome.pack(side="left", padx=8, pady=2)
            for alvo in (linha, nome):  # duplo clique abre; botão direito mostra o menu
                alvo.bind("<Double-Button-1>", lambda _e, c=caminho: comum.abrir_arquivo(self.janela, c))
                alvo.bind("<Button-3>", lambda e, c=caminho: comum.menu_arquivo(self.janela, c, e))
        if len(itens) > 200:
            comum.texto(self.corpo, f"… e mais {len(itens) - 200} arquivos (veja a aba Limpeza).", cor=comum.CINZA).pack()

    def _grandes(self, r):
        self._lista_arquivos([(c, util.tamanho(b)) for c, b in r["grandes"]], "Nenhum arquivo acima de 1 GB.")

    def _downloads(self, r):
        self._lista_arquivos([(c, f"{util.tamanho(b)} · {datetime.fromtimestamp(d):%d/%m/%Y}")
                              for c, b, d in r["downloads"]],
                             "Nada em Downloads com mais de 6 meses.")
