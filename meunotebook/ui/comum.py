"""Peças reutilizadas na interface."""
import os
import tkinter
from tkinter import messagebox, ttk

import customtkinter as ctk

from .. import util

VERDE, AMARELO, VERMELHO, AZUL = "#4ade80", "#facc15", "#f87171", "#60a5fa"
CINZA = "#94a3b8"
CARTAO = "#1e293b"


def cor_uso(pct):
    return VERDE if pct <= 80 else AMARELO if pct <= 90 else VERMELHO


def fonte(tamanho=13, negrito=False):
    return ctk.CTkFont(family="Segoe UI", size=tamanho, weight="bold" if negrito else "normal")


def texto(pai, conteudo="", tamanho=13, negrito=False, cor=None, **extras):
    opcoes = {"text": conteudo, "font": fonte(tamanho, negrito), "anchor": "w", "justify": "left", **extras}
    if cor:
        opcoes["text_color"] = cor
    return ctk.CTkLabel(pai, **opcoes)


def botao(pai, rotulo, comando, secundario=False, **extras):
    if secundario:
        extras.setdefault("fg_color", "#334155")
        extras.setdefault("hover_color", "#475569")
    return ctk.CTkButton(pai, text=rotulo, command=comando, font=fonte(13), **extras)


class Barra(ctk.CTkFrame):
    """Título, valor à direita e barra colorida pelo percentual."""

    def __init__(self, pai, titulo, **extras):
        super().__init__(pai, fg_color="transparent", **extras)
        self.columnconfigure(1, weight=1)
        self.titulo = texto(self, titulo, negrito=True)
        self.titulo.grid(row=0, column=0, sticky="w")
        self.valor = texto(self, "", 12, cor=CINZA, anchor="e")
        self.valor.grid(row=0, column=1, sticky="e")
        self.barra = ctk.CTkProgressBar(self, height=8)
        self.barra.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.barra.set(0)

    def definir(self, pct, descricao, cor=None):
        self.barra.set(max(0, min(pct / 100, 1)))
        self.barra.configure(progress_color=cor or cor_uso(pct))
        self.valor.configure(text=descricao)


def barra_disco(componente, dados):
    if dados is None:
        componente.definir(0, "não encontrado", CINZA)
    else:
        componente.definir(dados["pct"], f"{util.tamanho(dados['usado'])} usados · "
                                         f"{util.tamanho(dados['livre'])} livres · {dados['pct']:.0f}%")


class Tabela(ctk.CTkFrame):
    """Tabela escura e ordenável. Colunas: lista de (id, título, largura, alinhamento)."""

    def __init__(self, pai, colunas, varios=False, altura=12):
        super().__init__(pai, fg_color="transparent")
        escala = self._get_widget_scaling()
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure("MN.Treeview", background="#0f172a", fieldbackground="#0f172a", foreground="#e2e8f0",
                         rowheight=int(26 * escala), borderwidth=0, font=("Segoe UI", 10))
        estilo.configure("MN.Treeview.Heading", background=CARTAO, foreground="#e2e8f0", relief="flat",
                         font=("Segoe UI", 10, "bold"))
        estilo.map("MN.Treeview", background=[("selected", "#2563eb")])
        estilo.map("MN.Treeview.Heading", background=[("active", "#334155")])
        self.arvore = ttk.Treeview(self, style="MN.Treeview", columns=[c[0] for c in colunas], show="headings",
                                   selectmode="extended" if varios else "browse", height=altura)
        for chave, titulo, largura, lado in colunas:
            self.arvore.heading(chave, text=titulo, command=lambda c=chave: self.ordenar(c))
            self.arvore.column(chave, width=int(largura * escala), anchor=lado, stretch=lado == "w")
        rolagem = ctk.CTkScrollbar(self, command=self.arvore.yview)
        self.arvore.configure(yscrollcommand=rolagem.set)
        self.arvore.pack(side="left", fill="both", expand=True)
        rolagem.pack(side="right", fill="y")
        self.linhas = []  # (valores exibidos, chaves de ordenação, objeto original)
        self._ordem = (None, False)
        self._indice = {c[0]: i for i, c in enumerate(colunas)}

    def preencher(self, linhas):
        self.linhas = list(linhas)
        if self._ordem[0]:
            self._aplicar_ordem()
        self._desenhar()

    def _desenhar(self):
        self.arvore.delete(*self.arvore.get_children())
        for i, (valores, _chaves, _objeto) in enumerate(self.linhas):
            self.arvore.insert("", "end", iid=str(i), values=valores)

    def _aplicar_ordem(self):
        coluna, inverso = self._ordem
        i = self._indice[coluna]
        self.linhas.sort(key=lambda linha: linha[1][i], reverse=inverso)

    def ordenar(self, coluna):
        self._ordem = (coluna, not self._ordem[1] if self._ordem[0] == coluna else False)
        self._aplicar_ordem()
        self._desenhar()

    def selecionados(self):
        return [self.linhas[int(i)][2] for i in self.arvore.selection()]

    def ligar_arquivos(self, janela, caminho_de):
        """Duplo clique abre o arquivo; botão direito mostra o menu. `caminho_de(objeto)` dá o caminho."""
        def duplo(evento):
            linha = self.arvore.identify_row(evento.y)  # vazio no cabeçalho
            if linha:
                abrir_arquivo(janela, caminho_de(self.linhas[int(linha)][2]))

        def direito(evento):
            linha = self.arvore.identify_row(evento.y)
            if linha:
                if linha not in self.arvore.selection():
                    self.arvore.selection_set(linha)
                menu_arquivo(janela, caminho_de(self.linhas[int(linha)][2]), evento)

        self.arvore.bind("<Double-1>", duplo)
        self.arvore.bind("<Button-3>", direito)


def confirmar(janela, titulo, mensagem):
    return messagebox.askyesno(titulo, mensagem, parent=janela, icon="warning", default="no")


def informar(janela, mensagem, titulo="Meu Notebook"):
    messagebox.showinfo(titulo, mensagem, parent=janela)


def erro_amigavel(janela, mensagem):
    messagebox.showerror("Algo não deu certo", str(mensagem), parent=janela)


_EXECUTAVEIS = {".exe", ".msi", ".msix", ".msixbundle", ".appx", ".bat", ".cmd", ".ps1", ".vbs", ".js",
                ".jar", ".scr", ".com", ".reg", ".lnk", ".hta", ".wsf", ".pif", ".cpl"}


def abrir_arquivo(janela, caminho):
    """Abre o arquivo no programa padrão. Programas e scripts só com confirmação."""
    if not os.path.exists(caminho):
        informar(janela, "Esse arquivo não existe mais.")
        return
    if os.path.splitext(caminho)[1].lower() in _EXECUTAVEIS and not confirmar(
            janela, "Executar programa?", f"{os.path.basename(caminho)}\n\n"
            "Abrir este arquivo vai EXECUTAR um programa. Continuar?"):
        return
    try:
        os.startfile(caminho)
    except OSError:  # sem programa associado: mostra onde o arquivo está
        util.abrir_pasta(caminho)


def menu_arquivo(janela, caminho, evento):
    """Menu do botão direito."""
    menu = tkinter.Menu(janela, tearoff=False, font=("Segoe UI", 10))
    menu.add_command(label="Abrir arquivo", command=lambda: abrir_arquivo(janela, caminho))
    menu.add_command(label="Abrir pasta onde está", command=lambda: util.abrir_pasta(caminho))
    menu.tk_popup(evento.x_root, evento.y_root)


class JanelaOperacao(ctk.CTkToplevel):
    """Progresso, log ao vivo e cartão de resultado."""

    def __init__(self, pai, titulo):
        super().__init__(pai)
        self.title(titulo)
        self.geometry("520x380")
        self.attributes("-topmost", True)
        self.rodando = True
        texto(self, titulo, 16, True).pack(fill="x", padx=16, pady=(14, 6))
        self.barra = ctk.CTkProgressBar(self, mode="indeterminate")
        self.barra.pack(fill="x", padx=16)
        self.barra.start()
        self.log = ctk.CTkTextbox(self, font=("Consolas", 12), height=150)
        self.log.pack(fill="both", expand=True, padx=16, pady=10)
        self.log.configure(state="disabled")
        self.cartao = ctk.CTkFrame(self, fg_color=CARTAO, corner_radius=10)
        self.fechar = botao(self, "Aguarde…", self._tentar_fechar, state="disabled")
        self.fechar.pack(side="bottom", pady=(0, 14))
        self.protocol("WM_DELETE_WINDOW", self._tentar_fechar)
        self.bind("<Escape>", lambda _e: self._tentar_fechar())
        self._ultima_viva = False

    def _tentar_fechar(self):
        if not self.rodando:
            self.destroy()

    def escrever(self, linha, fracao=None, substituir=False):
        if not self.winfo_exists():
            return
        self.log.configure(state="normal")
        if substituir and self._ultima_viva:
            self.log.delete("end-2l linestart", "end-1l linestart")
        self.log.insert("end", linha + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")
        self._ultima_viva = substituir
        if fracao is not None:
            self.barra.stop()
            self.barra.configure(mode="determinate")
            self.barra.set(fracao)

    def concluir(self, linhas, sucesso=True):
        if not self.winfo_exists():
            return
        self.rodando = False
        self.barra.stop()
        self.barra.configure(mode="determinate", progress_color=VERDE if sucesso else VERMELHO)
        self.barra.set(1)
        for i, linha in enumerate(linhas):
            texto(self.cartao, linha, 15 if i == 0 else 12, i == 0,
                  (VERDE if sucesso else VERMELHO) if i == 0 else CINZA, wraplength=460).pack(
                fill="x", padx=14, pady=(8 if i == 0 else 0, 8 if i == len(linhas) - 1 else 0))
        self.cartao.pack(fill="x", padx=16, pady=(0, 10), before=self.log)
        self.fechar.configure(text="Fechar", state="normal")
