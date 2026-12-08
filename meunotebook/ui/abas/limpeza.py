"""Aba Limpeza: mostra quanto cada item libera antes de apagar."""
from datetime import datetime

import customtkinter as ctk

from ... import admin, limpeza, util
from .. import comum
from . import Aba


class AbaLimpeza(Aba):
    def montar(self):
        self.marcas, self.valores, self.medidas = {}, {}, {}
        cartao = ctk.CTkFrame(self, fg_color=comum.CARTAO)
        cartao.pack(fill="x", padx=8)
        cartao.columnconfigure(0, weight=1)
        for linha, (chave, definicao) in enumerate(limpeza.ITENS.items()):
            self.marcas[chave] = ctk.BooleanVar(value=False)
            nome = definicao["nome"] + ("  🛡" if definicao["admin"] else "")
            ctk.CTkCheckBox(cartao, text=nome, variable=self.marcas[chave], font=comum.fonte(13)).grid(
                row=linha, column=0, sticky="w", padx=12, pady=4)
            self.valores[chave] = comum.texto(cartao, "…", 12, cor=comum.CINZA, anchor="e")
            self.valores[chave].grid(row=linha, column=1, sticky="e", padx=12)

        botoes = ctk.CTkFrame(self, fg_color="transparent")
        botoes.pack(fill="x", padx=8, pady=6)
        comum.botao(botoes, "Limpar selecionados", self.limpar).pack(side="left")
        comum.botao(botoes, "Medir de novo", self.medir, True, width=110).pack(side="left", padx=8)
        comum.texto(botoes, "🛡 pede administrador · temporários com menos de 1 dia ficam", 12,
                    cor=comum.CINZA).pack(side="left", padx=8)

        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=8, pady=(6, 4))
        comum.texto(topo, "Downloads com mais de 6 meses", 14, True).pack(side="left")
        comum.botao(topo, "Enviar selecionados para a Lixeira", self.apagar_downloads, True).pack(side="right")
        comum.botao(topo, "Abrir pasta", self.abrir_pasta_download, True, width=100).pack(side="right", padx=8)
        comum.texto(topo, "duplo clique abre o arquivo", 12, cor=comum.CINZA).pack(side="left", padx=10)
        self.downloads = comum.Tabela(self, [("nome", "Arquivo", 560, "w"), ("tam", "Tamanho", 100, "e"),
                                             ("data", "Data", 100, "center")], varios=True, altura=6)
        self.downloads.pack(fill="both", expand=True, padx=8)
        self.downloads.ligar_arquivos(self.janela, lambda item: item[0])

    def abrir_pasta_download(self):
        escolhidos = self.downloads.selecionados()
        if escolhidos:
            util.abrir_pasta(escolhidos[0][0])
        else:
            comum.informar(self.janela, "Selecione um arquivo na lista.")

    def ao_mostrar(self):
        self.medir()

    def medir(self):
        for chave in limpeza.ITENS:
            self.valores[chave].configure(text="medindo…")
            self.app.em_segundo_plano(lambda c=chave: (c, limpeza.medir(c)), self._mostrar_medida)
        self.app.em_segundo_plano(limpeza.downloads_antigos, self._mostrar_downloads)

    def _mostrar_medida(self, resultado):
        chave, (bytes_, quantidade) = resultado
        self.medidas[chave] = (bytes_, quantidade)
        self.valores[chave].configure(
            text="só dá para medir como administrador" if bytes_ is None
            else f"{util.tamanho(bytes_)} · {util.numero(quantidade)} itens")

    def _mostrar_downloads(self, itens):
        self.downloads.preencher(
            ((c, util.tamanho(b), f"{datetime.fromtimestamp(d):%d/%m/%Y}"), (c.lower(), b, d), (c, b))
            for c, b, d in itens)

    def limpar(self):
        itens = [c for c, v in self.marcas.items() if v.get()]
        if not itens:
            comum.informar(self.janela, "Marque pelo menos um item.")
            return
        if any(c not in self.medidas for c in itens):
            comum.informar(self.janela, "Aguarde a medição terminar.")
            return
        ocultos = [c for c in itens if self.medidas[c][0] is None]
        if ocultos:  # precisa medir como administrador antes de confirmar
            if comum.confirmar(self.janela, "Medir primeiro",
                               "Para saber quanto será liberado preciso de permissão de administrador. Medir agora?"):
                def recebidas(dados):
                    for chave, medida in dados.items():
                        self._mostrar_medida((chave, tuple(medida)))
                    if all(self.medidas[c][0] is not None for c in itens):
                        self.limpar()

                self.app.em_segundo_plano(lambda: admin.executar("medir", {"itens": ocultos}), recebidas)
            return

        resumo = "\n".join(f"• {limpeza.ITENS[c]['nome']}: {util.tamanho(self.medidas[c][0])}" for c in itens)
        total = sum(self.medidas[c][0] for c in itens)
        if not comum.confirmar(self.janela, "Limpar selecionados",
                               f"{resumo}\n\nTotal: {util.tamanho(total)}\n\n"
                               "A exclusão é definitiva. Continuar?"):
            return

        def trabalho(avisar):
            normais = [c for c in itens if not limpeza.ITENS[c]["admin"]]
            elevados = [c for c in itens if limpeza.ITENS[c]["admin"]]
            resultados = [limpeza.limpar(c, avisar) for c in normais]
            detalhes = []
            if elevados:
                try:
                    avisar("Aguardando a permissão de administrador…", substituir=False)
                    resultados += admin.executar("limpar", {"itens": elevados}, avisar)
                except admin.Cancelado:
                    detalhes.append("Itens de administrador não foram limpos (permissão recusada).")
            detalhes = [f"{r['item']}: {util.tamanho(r['bytes'])} "
                        f"({util.numero(r['apagados'])} apagados, {util.numero(r['ignorados'])} em uso)"
                        for r in resultados] + detalhes
            return detalhes, sum(r["bytes"] for r in resultados)

        self.app.operacao("Limpeza", trabalho, self.medir)

    def apagar_downloads(self):
        escolhidos = self.downloads.selecionados()
        if not escolhidos:
            comum.informar(self.janela, "Selecione os arquivos (Ctrl ou Shift para vários).")
            return
        total = sum(b for _c, b in escolhidos)
        if not comum.confirmar(self.janela, "Enviar para a Lixeira",
                               f"Enviar {len(escolhidos)} arquivo(s) ({util.tamanho(total)}) para a Lixeira?\n\n"
                               "O espaço só é liberado quando a Lixeira for esvaziada."):
            return

        def trabalho(avisar):
            enviados = 0
            for i, (caminho, _bytes) in enumerate(escolhidos, 1):
                enviados += limpeza.enviar_para_lixeira(caminho)
                avisar(f"Enviando para a Lixeira… {i} de {len(escolhidos)}", i / len(escolhidos))
            ignorados = len(escolhidos) - enviados
            return [f"{enviados} arquivo(s) na Lixeira; {ignorados} ignorado(s).",
                    "Dá para recuperar enquanto a Lixeira não for esvaziada."], 0

        self.app.operacao("Downloads antigos para a Lixeira", trabalho, self.medir)
