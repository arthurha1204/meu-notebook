# Gera dist\MeuNotebook\MeuNotebook.exe. Feche o app (bandeja > Sair) antes de rodar.
Set-Location $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { python -m venv .venv; & $python -m pip install -r requirements.txt }
& $python -c "from meunotebook import janelas; janelas.desenhar_icone(256).save('icone.ico', sizes=[(16,16),(32,32),(48,48),(256,256)])"
& $python -m PyInstaller --noconfirm --windowed --onedir --name MeuNotebook --icon icone.ico `
    --collect-data customtkinter --hidden-import pystray._win32 main.py
