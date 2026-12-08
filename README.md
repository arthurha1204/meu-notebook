# 💻 Meu Notebook

Um painel discreto para Windows 11 que mora na bandeja: mostra o que está ocupando o computador e ajuda a limpar **sem susto**.

Aperte **Ctrl + Alt + M** e ele aparece. Aperte de novo (ou **Esc**) e ele some.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Windows 11](https://img.shields.io/badge/Windows-11-0078D4)
![Interface](https://img.shields.io/badge/interface-CustomTkinter-1F6AA5)

## ✨ O que ele faz

**Janelinha compacta** no canto da tela, com uso dos discos C: e D:, memória, bateria (carga e saúde), limpeza rápida e modo economia.

**Janela expandida**, com abas:

| Aba | O que tem |
|---|---|
| 📊 Visão geral | Discos, RAM, CPU, bateria, tempo ligado e alertas |
| 💽 Discos | Maiores pastas, espaço por tipo de arquivo, arquivos acima de 1 GB e downloads antigos |
| 📦 Programas | Instalados, inicialização com o Windows, processos pesados e atualizações via winget |
| 🧹 Limpeza | Temporários, Lixeira, cache do Windows Update e miniaturas, mostrando **antes** quanto cada um libera |
| 🔋 Energia | Modo de energia, saúde e ciclos da bateria, relatório `sleepstudy` |
| 🕓 Histórico | Cada operação feita e o total de espaço liberado |

## 🛡️ Cuidados

- Tudo que apaga, fecha ou desativa **pede confirmação**.
- A limpeza não segue junções nem links, e poupa temporários com menos de 1 dia.
- Downloads antigos vão para a Lixeira, e só os que você selecionar.
- Se a pasta Downloads for um disco inteiro, só os arquivos soltos na raiz entram.
- Administrador (UAC) é pedido apenas na hora da tarefa, nunca para o app inteiro.
- Sem limpador de registro, sem mexer no antivírus, sem "otimizações" milagrosas.

## 🚀 Como rodar

Precisa de Windows 11 e Python (testado no 3.14).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --mostrar
```

Para gerar o `.exe` (fica em `dist\MeuNotebook`):

```powershell
.\gerar_exe.ps1
```

Para iniciar junto com o Windows, marque a opção no ícone da bandeja (botão direito).

## 🖱️ No dia a dia

- **Expandir** abre as abas; **Recolher** volta à janelinha.
- Nas listas de arquivos, **duplo clique** abre o arquivo e o **botão direito** mostra a pasta onde ele está.
- Histórico e erros ficam em `%APPDATA%\MeuNotebook` (`historico.json`, `erros.log`).

## 🧩 Como adicionar opções

- **Nova limpeza:** uma entrada em `ITENS`, em `meunotebook/limpeza.py`:

  ```python
  "meu_item": {"nome": "Cache do npm", "admin": False, "pasta": lambda: r"C:\caminho", "idade": 0},
  ```

  O checkbox, a medição e a confirmação aparecem sozinhos.
- **Nova aba:** crie `meunotebook/ui/abas/minha.py` (classe que herda de `Aba`) e inclua em `ABAS`, em `meunotebook/ui/expandido.py`.
- **Nova tarefa de administrador:** função em `meunotebook/admin.py` e entrada em `TAREFAS`.

## 🧪 Testes

Não mexem nos seus arquivos: só leem o sistema e apagam dentro de uma pasta falsa criada por eles mesmos.

```powershell
.\.venv\Scripts\python.exe testes\testar.py
```
