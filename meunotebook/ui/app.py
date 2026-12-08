"""Controle geral: bandeja, atalho, janelas e execução de operações em segundo plano."""
import queue
import threading

import customtkinter as ctk
import pystray

from .. import admin, historico, janelas, sistema, util
from . import comum
from .compacto import Compacto
from .expandido import Expandido


class Aplicativo(ctk.CTk):
    """A janela raiz fica sempre escondida; o que aparece são as janelas filhas."""

    _deactivate_windows_window_header_manipulation = True

    def __init__(self, mostrar_ao_abrir=False, com_bandeja=True):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__()
        self.withdraw()
        self.title("Meu Notebook")
        self._fila = queue.Queue()
        self._operando = False
        self.compacto = Compacto(self)
        self.expandido = None
        self.bandeja = None
        self.after(50, self._esvaziar_fila)
        if com_bandeja:
            self._criar_bandeja()
            janelas.iniciar_atalho(lambda: self.na_ui(self.alternar), lambda: self.na_ui(self._atalho_ocupado))
            janelas.ouvir_segunda_abertura(lambda: self.na_ui(self.mostrar))
        if mostrar_ao_abrir:
            self.after(200, self.mostrar)

    # ----- ponte entre as threads e a interface -----
    def na_ui(self, funcao, *args):
        """Pode ser chamado de qualquer thread."""
        self._fila.put((funcao, args))

    def _esvaziar_fila(self):
        while True:
            try:
                funcao, args = self._fila.get_nowait()
            except queue.Empty:
                break
            try:
                funcao(*args)
            except Exception as erro:
                self.report_callback_exception(type(erro), erro, erro.__traceback__)
        self.after(50, self._esvaziar_fila)

    def em_segundo_plano(self, trabalho, ao_terminar=None, ao_falhar=None):
        def rodar():
            try:
                resultado = trabalho()
            except admin.Cancelado:
                if ao_falhar:
                    self.na_ui(ao_falhar, None)
                return
            except Exception as erro:
                util.registrar_erro("tarefa em segundo plano", erro)
                self.na_ui(ao_falhar or self.mostrar_erro, erro)
                return
            if ao_terminar:
                self.na_ui(ao_terminar, resultado)

        threading.Thread(target=rodar, daemon=True).start()

    def report_callback_exception(self, tipo, erro, rastro):
        util.registrar_erro("erro na interface", erro)
        self.mostrar_erro(erro)

    def mostrar_erro(self, erro):
        if erro is not None:
            comum.erro_amigavel(self.janela_ativa(), erro)

    def janela_ativa(self):
        if self.expandido is not None and self.expandido.winfo_viewable():
            return self.expandido
        return self.compacto if self.compacto.winfo_viewable() else self

    # ----- operações com antes/depois, log ao vivo e histórico -----
    def operacao(self, titulo, trabalho, ao_final=None):
        """`trabalho(avisar)` roda em segundo plano e devolve linhas de detalhe e bytes apagados."""
        if self._operando:
            comum.informar(self.janela_ativa(), "Espere a operação atual terminar.")
            return
        self._operando = True
        janela = comum.JanelaOperacao(self, titulo)

        def avisar(linha, fracao=None, substituir=True):
            self.na_ui(janela.escrever, linha, fracao, substituir)

        def fazer():
            antes = sistema.livres()
            avisar("Medindo o espaço livre antes…", substituir=False)
            detalhes, apagado = trabalho(avisar)
            return antes, sistema.livres(), detalhes, apagado

        def pronto(resultado):
            antes, depois, detalhes, apagado = resultado
            self._operando = False
            cartao = [self._comparar(letra, antes[letra], depois.get(letra, antes[letra])) for letra in antes
                      if letra == "C:" or abs(depois.get(letra, 0) - antes[letra]) > 1024 ** 2]
            historico.registrar(titulo, f"{util.tamanho(antes.get('C:'))} livres",
                                f"{util.tamanho(depois.get('C:'))} livres", apagado)
            janela.concluir(cartao + detalhes)
            self._atualizar_depois(ao_final)

        def falhou(erro):
            self._operando = False
            janela.concluir(["Operação cancelada." if erro is None else "Não foi possível concluir.",
                             "" if erro is None else str(erro)], sucesso=False)
            self._atualizar_depois(ao_final)

        self.em_segundo_plano(fazer, pronto, falhou)

    @staticmethod
    def _comparar(letra, antes, depois):
        diferenca = depois - antes
        sinal = "+" if diferenca >= 0 else ""
        return f"{letra} {util.tamanho(antes)} → {util.tamanho(depois)} livres ({sinal}{util.tamanho(diferenca)})"

    def _atualizar_depois(self, ao_final):
        self.compacto.atualizar()
        if ao_final:
            ao_final()

    # ----- mostrar / esconder -----
    def visivel(self):
        return bool(self.compacto.winfo_viewable() or (self.expandido is not None and self.expandido.winfo_viewable()))

    def alternar(self):
        self.esconder() if self.visivel() else self.mostrar()

    def mostrar(self):
        if self.expandido is not None:
            self.expandido.withdraw()
        self.compacto.mostrar()

    def esconder(self):
        self.compacto.withdraw()
        if self.expandido is not None:
            self.expandido.withdraw()

    def expandir(self):
        if self.expandido is None:
            self.expandido = Expandido(self)
        self.compacto.withdraw()
        self.expandido.mostrar()

    def recolher(self):
        self.mostrar()

    # ----- bandeja -----
    def _criar_bandeja(self):
        menu = pystray.Menu(
            pystray.MenuItem("Abrir  (Ctrl+Alt+M)", lambda: self.na_ui(self.mostrar), default=True),
            pystray.MenuItem("Iniciar com o Windows",
                             lambda: self.na_ui(janelas.definir_inicio_com_windows, not janelas.inicia_com_windows()),
                             checked=lambda _item: janelas.inicia_com_windows()),
            pystray.MenuItem("Sair", lambda: self.na_ui(self.sair)))
        self.bandeja = pystray.Icon(util.NOME_APP, janelas.desenhar_icone(), "Meu Notebook (Ctrl+Alt+M)", menu)
        self.bandeja.run_detached()

    def _atalho_ocupado(self):
        comum.informar(self, "O atalho Ctrl+Alt+M já está em uso por outro programa.\n"
                             "Abra pelo ícone perto do relógio.")

    def sair(self):
        if self._operando and not comum.confirmar(self.janela_ativa(), "Sair",
                                                  "Há uma operação em andamento. Sair mesmo assim?"):
            return
        if self.bandeja:
            self.bandeja.stop()
        self.destroy()
