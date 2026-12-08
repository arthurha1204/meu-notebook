"""Aba Histórico."""
from ... import historico, util
from .. import comum
from . import Aba


class AbaHistorico(Aba):
    def montar(self):
        self.total = comum.texto(self, "", 18, True, comum.VERDE)
        self.total.pack(fill="x", padx=12, pady=(4, 8))
        self.tabela = comum.Tabela(self, [("data", "Data", 140, "center"), ("acao", "Ação", 330, "w"),
                                          ("antes", "Antes", 150, "center"), ("depois", "Depois", 150, "center"),
                                          ("lib", "Liberado", 100, "e")])
        self.tabela.pack(fill="both", expand=True, padx=8)

    def ao_mostrar(self):
        registros = historico.carregar()
        self.total.configure(text=f"Total liberado desde sempre: {util.tamanho(historico.total_liberado())}")
        self.tabela.preencher(
            ((r["data"], r["acao"], r["antes"], r["depois"], util.tamanho(r["liberado"]) if r["liberado"] else "—"),
             (r["data"][6:10] + r["data"][3:5] + r["data"][:2] + r["data"][11:], r["acao"], r["antes"],
              r["depois"], r["liberado"]), r)
            for r in reversed(registros))
