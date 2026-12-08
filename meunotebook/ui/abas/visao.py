"""Aba Visão geral."""
from ... import sistema, util
from .. import comum
from . import Aba


class AbaVisao(Aba):
    def montar(self):
        self.barras = {}
        for chave, titulo in [*((d, f"Disco {d}") for d in sistema.DISCOS),
                              ("ram", "Memória RAM"), ("cpu", "Processador"), ("bat", "Bateria")]:
            self.barras[chave] = comum.Barra(self, titulo)
            self.barras[chave].pack(fill="x", padx=14, pady=6)
        self.ligado = comum.texto(self, "", 13)
        self.ligado.pack(fill="x", padx=14, pady=(8, 4))
        comum.texto(self, "Alertas", 15, True).pack(fill="x", padx=14, pady=(8, 2))
        self.alertas = comum.texto(self, "", 13, wraplength=850)
        self.alertas.pack(fill="x", padx=14)
        self.saude = None
        self._agendado = None

    def ao_mostrar(self):
        self.app.em_segundo_plano(sistema.saude_bateria, self._receber_saude, lambda _e: None)
        self._atualizar()

    def _receber_saude(self, dados):
        self.saude = dados

    def _atualizar(self):
        if self._agendado:
            self.after_cancel(self._agendado)
            self._agendado = None
        for letra in sistema.DISCOS:
            comum.barra_disco(self.barras[letra], sistema.disco(letra))
        m = sistema.memoria()
        self.barras["ram"].definir(m["pct"], f"{util.tamanho(m['usado'])} de {util.tamanho(m['total'])} · {m['pct']:.0f}%")
        cpu = sistema.cpu()
        self.barras["cpu"].definir(cpu, f"{cpu:.0f}%")
        b = sistema.bateria()
        if b is None:
            self.barras["bat"].definir(0, "não detectada", comum.CINZA)
        else:
            saude = f" · saúde {self.saude['saude']:.0f}%" if self.saude else ""
            cor = comum.VERDE if b["pct"] > 40 else comum.AMARELO if b["pct"] > 20 else comum.VERMELHO
            self.barras["bat"].definir(b["pct"], f"{b['pct']:.0f}%{' · na tomada' if b['tomada'] else ''}{saude}", cor)
        self.ligado.configure(text=f"Ligado desde o último reinício: {sistema.texto_duracao(sistema.tempo_ligado())}")
        lista = sistema.alertas(self.saude)
        self.alertas.configure(text="\n".join("⚠  " + a for a in lista) or "✔  Nenhum alerta.",
                               text_color=comum.AMARELO if lista else comum.VERDE)
        self._agendado = self.after(2000, self._repetir)

    def _repetir(self):
        self._agendado = None
        if self.janela.winfo_viewable() and self.janela.abas.get() == "Visão geral":
            self._atualizar()
