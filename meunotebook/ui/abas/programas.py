"""Aba Programas: instalados, inicialização, processos e atualizações."""
import customtkinter as ctk

from ... import admin, historico, programas, util
from .. import comum
from . import Aba

VISOES = ["Instalados", "Inicialização", "Processos", "Atualizações"]


class AbaProgramas(Aba):
    def montar(self):
        self.visao = ctk.CTkSegmentedButton(self, values=VISOES, command=lambda _v: self.ao_mostrar())
        self.visao.set(VISOES[0])
        self.visao.pack(pady=(0, 6))
        self.paineis = {nome: ctk.CTkFrame(self, fg_color="transparent") for nome in VISOES}
        self.estados = {}
        self.carregados = set()

        self.tab_instalados = self._painel("Instalados", self._carregar_instalados, [
            ("nome", "Nome", 420, "w"), ("tam", "Tamanho", 110, "e"),
            ("data", "Instalado em", 120, "center"), ("disco", "Disco", 70, "center")])
        self.tab_inicio = self._painel("Inicialização", self._carregar_inicio, [
            ("nome", "Nome", 230, "w"), ("estado", "Estado", 100, "center"),
            ("origem", "Origem", 180, "w"), ("comando", "Comando", 320, "w")],
            ("Ativar / Desativar", self.alternar_inicio))
        self.tab_proc = self._painel("Processos", self._carregar_processos, [
            ("nome", "Programa", 380, "w"), ("ram", "RAM", 120, "e"),
            ("cpu", "CPU", 90, "e"), ("qtd", "Processos", 100, "center")],
            ("Fechar", self.fechar))
        self.tab_atu = self._painel("Atualizações", self._carregar_atualizacoes, [
            ("nome", "Programa", 300, "w"), ("id", "ID", 250, "w"),
            ("atual", "Versão", 130, "center"), ("nova", "Disponível", 130, "center")])

    def _painel(self, nome, carregar, colunas, acao=None):
        painel = self.paineis[nome]
        barra = ctk.CTkFrame(painel, fg_color="transparent")
        barra.pack(fill="x", padx=8, pady=(0, 6))
        comum.botao(barra, "Atualizar lista", carregar, True, width=110).pack(side="left")
        if acao:
            comum.botao(barra, acao[0], acao[1], width=140).pack(side="left", padx=8)
        estado = comum.texto(barra, "", 12, cor=comum.CINZA)
        estado.pack(side="left", padx=8)
        self.estados[nome] = (estado, carregar)
        tabela = comum.Tabela(painel, colunas)
        tabela.pack(fill="both", expand=True, padx=8)
        return tabela

    def ao_mostrar(self):
        escolhido = self.visao.get()
        for nome, painel in self.paineis.items():
            painel.pack_forget()
        self.paineis[escolhido].pack(fill="both", expand=True)
        if escolhido not in self.carregados or escolhido == "Processos":
            self.estados[escolhido][1]()

    def _carregar(self, nome, trabalho, tabela, converter):
        estado = self.estados[nome][0]
        estado.configure(text="Carregando…")
        self.carregados.add(nome)

        def pronto(itens):
            tabela.preencher(converter(i) for i in itens)
            estado.configure(text=f"{len(itens)} itens · clique no título da coluna para ordenar")

        def falhou(erro):
            estado.configure(text="Não foi possível carregar.")
            self.carregados.discard(nome)
            self.app.mostrar_erro(erro)

        self.app.em_segundo_plano(trabalho, pronto, falhou)

    def _carregar_instalados(self):
        def converter(p):
            data = f"{p['data'][6:]}/{p['data'][4:6]}/{p['data'][:4]}" if p["data"] else "—"
            return ((p["nome"], util.tamanho(p["bytes"]), data, p["disco"]),
                    (p["nome"].lower(), p["bytes"] or 0, p["data"], p["disco"]), p)

        self._carregar("Instalados", programas.instalados, self.tab_instalados, converter)

    def _carregar_inicio(self):
        def converter(p):
            estado = "Ativado" if p["ativo"] else "Desativado"
            valores = (p["nome"], estado, p["origem"] + (" 🛡" if p["admin"] else ""), p["comando"])
            return valores, tuple(str(v).lower() for v in valores), p

        self._carregar("Inicialização", programas.inicializacao, self.tab_inicio, converter)

    def alternar_inicio(self):
        escolhidos = self.tab_inicio.selecionados()
        if not escolhidos:
            comum.informar(self.janela, "Selecione um programa na lista.")
            return
        item = escolhidos[0]
        ativar = not item["ativo"]
        verbo = "Ativar" if ativar else "Desativar"
        aviso = "\n\nO Windows vai pedir permissão de administrador." if item["admin"] else ""
        if not comum.confirmar(self.janela, verbo, f"{verbo} a inicialização de “{item['nome']}”?{aviso}"):
            return

        def trabalho():
            if item["admin"]:
                admin.executar("inicializacao", {"origem": item["origem"], "nome": item["nome"], "ativo": ativar})
            else:
                programas.definir_inicializacao(item["origem"], item["nome"], ativar)

        def pronto(_):
            historico.registrar(f"Inicialização: {item['nome']}", "Ativado" if item["ativo"] else "Desativado",
                                "Ativado" if ativar else "Desativado")
            self._carregar_inicio()

        self.app.em_segundo_plano(trabalho, pronto)

    def _carregar_processos(self):
        def converter(g):
            return ((g["nome"], util.tamanho(g["ram"]), f"{util.numero(g['cpu'], 1)}%", len(g["procs"])),
                    (g["nome"].lower(), g["ram"], g["cpu"], len(g["procs"])), g)

        self._carregar("Processos", programas.processos, self.tab_proc, converter)

    def fechar(self):
        escolhidos = self.tab_proc.selecionados()
        if not escolhidos:
            comum.informar(self.janela, "Selecione um programa na lista.")
            return
        grupo = escolhidos[0]
        if not comum.confirmar(self.janela, "Fechar programa",
                               f"Fechar “{grupo['nome']}” ({len(grupo['procs'])} processo(s))?\n"
                               "Salve seu trabalho antes."):
            return
        ram = util.tamanho(grupo["ram"])

        def registrar(resultado):
            historico.registrar(f"Fechar {grupo['nome']}", f"usando {ram} de RAM", resultado)
            self._carregar_processos()

        def depois_do_pedido(vivos):
            if not vivos:
                registrar("fechado")
            elif comum.confirmar(self.janela, "Ainda aberto",
                                 f"“{grupo['nome']}” não fechou. Forçar o encerramento?\n"
                                 "O que não foi salvo será perdido."):
                self.app.em_segundo_plano(lambda: programas.forcar_fechamento(vivos),
                                          lambda r: registrar("forçado" if not r else "continuou aberto"))

        self.app.em_segundo_plano(lambda: programas.pedir_para_fechar(grupo["procs"]), depois_do_pedido)

    def _carregar_atualizacoes(self):
        def converter(a):
            valores = (a["nome"], a["id"], a["atual"], a["nova"])
            return valores, tuple(v.lower() for v in valores), a

        self._carregar("Atualizações", programas.atualizacoes, self.tab_atu, converter)
