"""Aba Energia: modo, plano, bateria e relatório de suspensão."""
import os

import customtkinter as ctk

from ... import admin, energia, historico, sistema, util
from .. import comum
from ..compacto import trocar_modo
from . import Aba


class AbaEnergia(Aba):
    def montar(self):
        comum.texto(self, "Modo de energia", 15, True).pack(fill="x", padx=14, pady=(4, 4))
        self.modo = ctk.CTkSegmentedButton(self, values=list(energia.MODOS), font=comum.fonte(13),
                                           command=lambda m: trocar_modo(self.app, m, self.ao_mostrar))
        self.modo.pack(anchor="w", padx=14)
        self.aviso = comum.texto(self, "", 12, cor=comum.AMARELO)
        self.aviso.pack(fill="x", padx=14)
        comum.texto(self, "Plano do Windows", 15, True).pack(fill="x", padx=14, pady=(16, 4))
        self.plano = ctk.CTkOptionMenu(self, values=["…"], command=self.trocar_plano, width=260)
        self.plano.pack(anchor="w", padx=14)
        comum.texto(self, "Bateria", 15, True).pack(fill="x", padx=14, pady=(16, 4))
        self.bateria = comum.texto(self, "Lendo…")
        self.bateria.pack(fill="x", padx=14)
        comum.texto(self, "Suspensão moderna", 15, True).pack(fill="x", padx=14, pady=(16, 4))
        comum.botao(self, "Gerar relatório de suspensão (sleepstudy) 🛡", self.sleepstudy).pack(anchor="w", padx=14)
        self.planos = {}

    def ao_mostrar(self):
        escolhido, vigor = energia.modo_atual(), energia.modo_em_vigor()
        self.modo.set(escolhido)
        self.aviso.configure(text="" if escolhido == vigor else
                             f"Agora o Windows está em “{vigor}” por conta própria (economia automática de bateria).")
        self.app.em_segundo_plano(energia.planos, self._mostrar_planos)
        self.app.em_segundo_plano(sistema.saude_bateria, self._mostrar_bateria)

    def _mostrar_planos(self, lista):
        self.planos = {nome: guid for guid, nome, _ativo in lista}
        self.plano.configure(values=list(self.planos))
        self.plano.set(next((nome for _g, nome, ativo in lista if ativo), "?"))

    def _mostrar_bateria(self, d):
        if not d:
            self.bateria.configure(text="O Windows não informou os dados da bateria.")
            return
        ciclos = util.numero(d["ciclos"]) if d["ciclos"] else "não informado"
        self.bateria.configure(text=f"Saúde: {d['saude']:.0f}%\nCiclos de carga: {ciclos}\n"
                                    f"Capacidade atual: {util.numero(d['atual'])} mWh de "
                                    f"{util.numero(d['projeto'])} mWh de projeto")

    def trocar_plano(self, nome):
        anterior = next((n for _g, n, ativo in energia.planos() if ativo), "?")

        def pronto(_):
            historico.registrar("Plano de energia", anterior, nome)
            self.ao_mostrar()

        self.app.em_segundo_plano(lambda: energia.definir_plano(self.planos[nome]), pronto)

    def sleepstudy(self):
        def trabalho(avisar):
            avisar("Aguardando a permissão de administrador…", substituir=False)
            relatorio = admin.executar("sleepstudy", {}, avisar)
            os.startfile(relatorio)
            return [f"Relatório aberto no navegador: {relatorio}"], 0

        self.app.operacao("Relatório de suspensão", trabalho)
