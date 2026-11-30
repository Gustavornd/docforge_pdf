# Changelog

Todas as alterações notáveis deste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

---

## [1.1.0] - 2026-11-30

### Corrigido
- **IPC Multi-Instância no Windows:** Substituído o uso de `SO_REUSEADDR` (que no Windows permitia múltiplos processos ocuparem a porta `59123` e elegerem múltiplos Mestres) por eleição atômica usando **Named Mutex + Named Event** do kernel Windows e porta TCP efêmera livre. Elimina abertura de múltiplas janelas e corte de arquivos/páginas ao selecionar vários PDFs pelo menu de contexto.
- **Startup e Desempenho:** Adotado *lazy loading* de `PyMuPDF` e `CustomTkinter` (`docforge_pdf/core/__init__.py` e `docforge_pdf/main.py`), reduzindo o tempo de arranque dos clientes IPC para ~60ms e evitando consumo excessivo de memória em rajadas do Windows Explorer.
- **Reconhecimento de Partes (`Documento_XXXX.pdf`):** Garantido suporte irrestrito a qualquer quantidade de partes e dígitos, com normalização de separadores mistos (`_` e `-`) e suporte a numeração entre parênteses (`Documento (1).pdf`).

### Alterado
- **Execução Headless no Menu de Contexto:** As ações *Juntar PDFs*, *Expandir PDF (Separar Páginas)* e *Juntar todos os PDFs desta pasta* passaram a executar 100% silenciosamente em segundo plano, sem abrir janelas da interface gráfica.
- **Padrão de Expansão em 4 Dígitos:** `split_all_pages` agora usa preenchimento mínimo de 4 dígitos (`Nome_do_Documento_0001.pdf`, `_0002.pdf`, ...), escalando automaticamente acima de 9.999 páginas.

### Adicionado
- **Renomeação Direta no Explorer (F2):** Ao concluir um Merge pelo menu de contexto, o arquivo gerado é destacado no Windows Explorer já em modo de edição inline (`SHOpenFolderAndSelectItems` com `OFASI_EDIT`), com proteção contra sobrescrita (`Nome (1).pdf`).
- **Nova Ação no Submenu:** Adicionada a opção *Abrir no DocForge (Interface)* no menu de contexto de arquivos `.pdf`.
- **Suporte a Lotes Grandes no Explorer:** Configurado `MultiSelectModel = "Player"` nas entradas de menu e elevado `MultipleInvokePromptMinimum = 100` em `HKCU`.
- **Telemetria Local de Diagnóstico:** Adicionado log rotativo em `%LOCALAPPDATA%\DocForge PDF\logs\docforge.log` e proteção de `stdout`/`stderr` para builds `--noconsole`.

---

## [1.0.0] - 2026-11-17

### Adicionado
- Lançamento inicial do **DocForge PDF** com interface gráfica em CustomTkinter e motor PyMuPDF.
- Abas de **União (Merge)** com ordenação natural e **Divisão/Extração (Split)** com visualizador de miniaturas.
- Integração com o Menu de Contexto do Windows Explorer (`HKCU` via `ExtendedSubCommandsKey`).
- Empacotamento standalone com PyInstaller e instalador Windows via Inno Setup.
