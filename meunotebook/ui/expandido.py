"""Modo expandido: janela grande com abas.

PARA ADICIONAR UMA ABA: crie uma classe parecida com as de abas/ e inclua em ABAS.
"""
import customtkinter as ctk

from .. import janelas
from . import comum
from .abas.discos import AbaDiscos
from .abas.energia import AbaEnergia
from .abas.historico import AbaHistorico
from .abas.limpeza import AbaLimpeza
from .abas.programas import AbaProgramas
from .abas.visao import AbaVisao

ABAS = {"Visão geral": AbaVisao, "Discos": AbaDiscos, "Programas": AbaProgramas,
        "Limpeza": AbaLimpeza, "Energia": AbaEnergia, "Histórico": AbaHistorico}


class Expandido(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.withdraw()
        self.app = app
        self.title("Meu Notebook")
        self.geometry("980x650")
        self.minsize(820, 560)
        self.iconbitmap(janelas.arquivo_icone())
        self.protocol("WM_DELETE_WINDOW", app.esconder)
        self.bind("<Escape>", lambda _e: app.esconder())

        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=16, pady=(10, 0))
        comum.texto(topo, "Meu Notebook", 18, True).pack(side="left")
        comum.botao(topo, "Recolher ⤡", app.recolher, True, width=110).pack(side="right")

        self.abas = ctk.CTkTabview(self, command=self._ao_trocar)
        self.abas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.paginas = {}
        for nome, classe in ABAS.items():
            pagina = classe(self.abas.add(nome), app, self)
            pagina.pack(fill="both", expand=True)
            self.paginas[nome] = pagina

    def _ao_trocar(self):
        self.paginas[self.abas.get()].ao_mostrar()

    def mostrar(self):
        self.deiconify()
        janelas.trazer_para_frente(self)
        self._ao_trocar()
