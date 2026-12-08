"""Modo compacto: janelinha sem barra de título no canto inferior direito."""
import tkinter

import customtkinter as ctk

from .. import energia, historico, janelas, limpeza, sistema, util
from . import comum

LARGURA = 320


class Compacto(ctk.CTkToplevel):
    _deactivate_windows_window_header_manipulation = True

    def __init__(self, app):
        super().__init__(app)
        self.withdraw()
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.bind("<Escape>", lambda _e: app.esconder())
        self.saude = None
        self._agendado = None

        quadro = ctk.CTkFrame(self, corner_radius=0, border_width=1, border_color="#475569", fg_color="#0f172a")
        quadro.pack(fill="both", expand=True)
        topo = ctk.CTkFrame(quadro, fg_color="transparent")
        topo.pack(fill="x", padx=12, pady=(8, 4))
        titulo = comum.texto(topo, "Meu Notebook", 15, True)
        titulo.pack(side="left")
        comum.botao(topo, "✕", app.esconder, True, width=30, height=24).pack(side="right")
        for alvo in (topo, titulo):  # arrastar pela barra de cima
            alvo.bind("<ButtonPress-1>", self._pegar)
            alvo.bind("<B1-Motion>", self._arrastar)

        self.barras = {}
        for letra in sistema.DISCOS:
            self.barras[letra] = comum.Barra(quadro, letra)
            self.barras[letra].pack(fill="x", padx=14, pady=4)
        self.ram = comum.texto(quadro, "RAM …", 12)
        self.ram.pack(fill="x", padx=14, pady=(6, 0))
        self.bateria = comum.texto(quadro, "Bateria …", 12)
        self.bateria.pack(fill="x", padx=14)

        botoes = ctk.CTkFrame(quadro, fg_color="transparent")
        botoes.pack(fill="x", padx=12, pady=(10, 4))
        botoes.columnconfigure((0, 1), weight=1, uniform="b")
        comum.botao(botoes, "Limpeza rápida", self.limpeza_rapida, width=100).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.economia = comum.botao(botoes, "Modo economia", self.alternar_economia, True, width=100)
        self.economia.grid(row=0, column=1, sticky="ew", padx=(3, 0))
        comum.botao(quadro, "Expandir ⤢", app.expandir, True).pack(fill="x", padx=12, pady=(0, 12))

    def _pegar(self, evento):
        self._origem = (evento.x_root - self.winfo_x(), evento.y_root - self.winfo_y())

    def _arrastar(self, evento):
        tkinter.Wm.wm_geometry(self, f"+{evento.x_root - self._origem[0]}+{evento.y_root - self._origem[1]}")

    def mostrar(self):
        self.atualizar()
        self.update_idletasks()
        escala = self._get_window_scaling()
        largura, altura = int(LARGURA * escala), self.winfo_reqheight()
        _e, _t, direita, base = janelas.area_de_trabalho()
        # wm_geometry direto: valores em pixels reais, sem a escala do CustomTkinter
        tkinter.Wm.wm_geometry(self, f"{largura}x{altura}+{direita - largura - 12}+{base - altura - 12}")
        self.deiconify()
        self.overrideredirect(True)
        janelas.trazer_para_frente(self)
        self.app.em_segundo_plano(sistema.saude_bateria, self._receber_saude, lambda _e: None)
        self._repetir()

    def _repetir(self):
        """Atualiza os números a cada 3 s enquanto a janela está aberta."""
        if self._agendado:
            self.after_cancel(self._agendado)
        self._agendado = self.after(3000, lambda: self.winfo_viewable() and (self.atualizar(), self._repetir()))

    def _receber_saude(self, dados):
        self.saude = dados
        self.atualizar()

    def atualizar(self):
        for letra, barra in self.barras.items():
            comum.barra_disco(barra, sistema.disco(letra))
        m = sistema.memoria()
        self.ram.configure(text=f"RAM: {util.tamanho(m['usado'])} de {util.tamanho(m['total'])} ({m['pct']:.0f}%)")
        b = sistema.bateria()
        linha = "Bateria: não detectada" if b is None else \
            f"Bateria: {b['pct']:.0f}%{' (na tomada)' if b['tomada'] else ''}"
        if self.saude:
            linha += f" · saúde {self.saude['saude']:.0f}%"
        self.bateria.configure(text=linha)
        ligado = energia.modo_atual() == "Economia"
        self.economia.configure(text="Economia: ligada" if ligado else "Modo economia",
                                fg_color="#15803d" if ligado else "#334155")

    def limpeza_rapida(self):
        def perguntar(medida):
            bytes_, quantidade = medida
            if not quantidade:
                comum.informar(self, "Não há temporários antigos para apagar.")
            elif comum.confirmar(self, "Limpeza rápida",
                                 f"Apagar {util.numero(quantidade)} arquivos temporários ({util.tamanho(bytes_)}) "
                                 "com mais de 1 dia?\n\nIsso não passa pela Lixeira."):
                self.app.operacao("Limpeza rápida", self._executar_limpeza)

        self.app.em_segundo_plano(lambda: limpeza.medir("temp_usuario"), perguntar)

    @staticmethod
    def _executar_limpeza(avisar):
        r = limpeza.limpar("temp_usuario", avisar)
        return [f"{util.numero(r['apagados'])} arquivos apagados ({util.tamanho(r['bytes'])}); "
                f"{util.numero(r['ignorados'])} em uso foram ignorados."], r["bytes"]

    def alternar_economia(self):
        novo = "Equilibrado" if energia.modo_atual() == "Economia" else "Economia"
        trocar_modo(self.app, novo, self.atualizar)


def trocar_modo(app, novo, depois):
    """Troca o modo de energia e anota no histórico."""
    anterior = energia.modo_atual()

    def pronto(_):
        historico.registrar("Modo de energia", anterior, novo)
        depois()

    app.em_segundo_plano(lambda: energia.definir_modo(novo), pronto)
