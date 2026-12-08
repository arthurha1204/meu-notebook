"""Meu Notebook. Uso: python main.py   (fica na bandeja; Ctrl+Alt+M abre)."""
import sys

from meunotebook import util


def principal():
    argumentos = sys.argv[1:]
    if argumentos[:1] == ["--admin"]:  # cópia elevada que executa uma única tarefa
        from meunotebook import admin
        return admin.principal_admin(argumentos[1:])
    if argumentos[:1] == ["--configurar-inicio"]:
        from meunotebook import janelas
        janelas.definir_inicio_com_windows(True)
        return 0

    from meunotebook import janelas
    if not janelas.instancia_unica():
        return 0
    from meunotebook.ui.app import Aplicativo
    Aplicativo(mostrar_ao_abrir="--mostrar" in argumentos).mainloop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(principal())
    except Exception as erro:
        util.registrar_erro("falha ao iniciar", erro)
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, f"O Meu Notebook não conseguiu abrir:\n{erro}", "Meu Notebook", 0x10)
        import os
        os._exit(1)  # encerra mesmo que o ícone da bandeja já tenha sido criado
