"""Uma aba por arquivo. Todas herdam de Aba."""
import customtkinter as ctk


class Aba(ctk.CTkFrame):
    def __init__(self, pai, app, janela):
        super().__init__(pai, fg_color="transparent")
        self.app = app
        self.janela = janela
        self.montar()

    def montar(self):
        """Cria os componentes."""

    def ao_mostrar(self):
        """Chamado sempre que a aba aparece."""
