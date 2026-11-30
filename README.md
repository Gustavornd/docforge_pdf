# 📄 DocForge PDF

<p align="center">
  <strong>Ferramenta Especializada em União (Merge) e Divisão (Split) de Documentos PDF no Windows</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white" alt="Python Version" />
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?logo=windows&logoColor=white" alt="Platform Windows" />
  <img src="https://img.shields.io/badge/GUI-CustomTkinter-blueviolet" alt="GUI Framework" />
  <img src="https://img.shields.io/badge/Engine-PyMuPDF%20(Fitz)-green" alt="PDF Engine" />
  <img src="https://img.shields.io/badge/Tests-60%20passed-success" alt="Tests status" />
  <img src="https://img.shields.io/badge/Installer-Inno%20Setup-informational" alt="Inno Setup" />
  <a href="https://github.com/Gustavornd/docforge_pdf/releases/latest">
    <img src="https://img.shields.io/badge/Release-v1.1.0-brightgreen?logo=github" alt="Latest Release" />
  </a>
</p>

<p align="center">
  <a href="https://github.com/Gustavornd/docforge_pdf/releases/latest/download/DocForge_PDF_Setup_v1.1.0.exe">
    <strong>⬇️ Baixar Instalador para Windows (DocForge_PDF_Setup_v1.1.0.exe)</strong>
  </a>
  &nbsp;•&nbsp;
  <a href="https://github.com/Gustavornd/docforge_pdf/releases/latest">Ver Notas de Lançamento</a>
  &nbsp;•&nbsp;
  <a href="./CHANGELOG.md">Changelog</a>
</p>

---

## 📌 Visão Geral

O **DocForge PDF** é uma aplicação desktop rápida, moderna e leve para manipulação de arquivos PDF no ambiente Windows. O projeto foi desenhado especificamente para resolver fluxos de trabalho comuns em escritórios e rotinas de digitalização (scanners):

* **Juntar múltiplos PDFs** com ordenação humana natural (evitando a clássica desordem `Doc 1, Doc 10, Doc 2`).
* **Separar e extrair páginas** individuais ou intervalos personalizados com alta velocidade.
* **Integração nativa ao Windows Explorer (Menu de Contexto):** ações disponíveis no clique com o botão direito diretamente sobre arquivos PDF e pastas, sem exigir privilégios de Administrador.
* **Coordenação Inteligente de Múltiplas Instâncias (IPC):** ao selecionar 20+ arquivos e clicar no botão direito, o Windows abre dezenas de processos. O DocForge elege um único Mestre via Mutex do kernel do Windows e consolida todos os arquivos selecionados via porta TCP efêmera sem abrir múltiplas janelas.

---

## ✨ Principais Funcionalidades

1. **União de PDFs (Merge):**
   * Arrastar e soltar (*Drag & Drop*) ou seleção múltipla via explorador.
   * Reorganização de páginas e documentos (subir, descer, ordenar).
   * **Merge Headless pelo Menu de Contexto:** ordena naturalmente qualquer sequência (`Documento_0001.pdf` … `Documento_XXXX.pdf`), une os arquivos sem abrir janela e destaca o PDF resultante no Explorer já em **modo de renomeação (F2)**.

2. **Divisão e Extração (Split):**
   * Visualização da quantidade de páginas e tamanho do arquivo.
   * Extração de todas as páginas em arquivos individuais seguindo o padrão **`Nome_do_Documento_0001.pdf`**, `Nome_do_Documento_0002.pdf`, etc. (via UI ou silenciosamente pelo menu de contexto).
   * Extração por intervalos customizados na UI (ex: `1-3, 5, 8-10`).

3. **Integração com o Menu do Botão Direito (Context Menu):**
   * **Arquivos PDF:** Menu cascata (*drawer*) com as opções:
     * *Juntar PDFs* (execução silenciosa + renomeação direta no Explorer)
     * *Expandir PDF (Separar Páginas)* (execução silenciosa em `_0001.pdf` … `_XXXX.pdf`)
     * *Abrir no DocForge (Interface)* (abre a UI completa com os arquivos carregados)
   * **Pastas:** Opção de juntar todos os PDFs da pasta silenciosamente com um clique:
     * *DocForge: Juntar todos os PDFs desta pasta*
   * Utiliza chaves de usuário (`HKCU`) através das especificações `ExtendedSubCommandsKey` e `MultiSelectModel=Player` do Windows.

---

## 🚀 Guia de Instalação

### Opção 1: Via Instalador Windows (.exe) — Recomendado para Usuários
*Não requer ter Python, Git ou qualquer dependência instalada no computador.*

1. Acesse a página [**Releases do GitHub**](https://github.com/Gustavornd/docforge_pdf/releases/latest) e baixe o arquivo **`DocForge_PDF_Setup_v1.1.0.exe`** (ou clique no [link direto de download](https://github.com/Gustavornd/docforge_pdf/releases/latest/download/DocForge_PDF_Setup_v1.1.0.exe)).
2. Execute o instalador baixado.
   > **Nota sobre o Windows SmartScreen:** Como o instalador ainda não possui assinatura digital comercial, o Windows Defender pode exibir *"O Windows protegeu o computador"*. Basta clicar em **Mais informações** → **Executar assim mesmo**.
3. O assistente de instalação permitirá:
   * Escolher se deseja instalar apenas para o usuário atual (sem necessidade de privilégios de Administrador) ou para todos os usuários da máquina.
   * Criar atalho na Área de Trabalho e no Menu Iniciar.
   * Ativar a integração automática com o menu do botão direito do Windows.
4. **Uso rápido após instalar:** selecione um ou mais arquivos `.pdf` no Windows Explorer, clique com o botão direito (no Windows 11, pressione `Shift + F10` ou clique em **Mostrar mais opções**) → **DocForge PDF** e escolha entre **Juntar PDFs**, **Expandir PDF** ou **Abrir no DocForge**.
5. Para desinstalar futuramente, utilize o desinstalador padrão do Windows em **Configurações > Aplicativos > Aplicativos Instalados**.

---

### Opção 2: Execução para Desenvolvedores (Ambiente Python)

#### Pré-requisitos
* **Sistema Operacional:** Windows 10 ou 11 (64-bit)
* **Python:** 3.10 ou superior
* **Git**

#### Passo a Passo

1. **Clonar o repositório:**
   ```bash
   git clone https://github.com/Gustavornd/docforge_pdf.git
   cd docforge_pdf
   ```

2. **Criar e ativar o ambiente virtual:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
   *(No CMD clássico, use `venv\Scripts\activate.bat`)*

3. **Instalar as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Executar a aplicação:**
   ```bash
   python main.py
   ```

5. **Executar os testes automatizados:**
   ```bash
   python -m pytest tests
   ```

---

## 🛠️ Uso via Linha de Comando (CLI)

O DocForge PDF pode ser acionado diretamente pelo terminal ou scripts automatizados:

```powershell
# Abrir a interface gráfica normalmente
python main.py

# Unir arquivos silenciosamente (headless + modo renomeação no Explorer)
python main.py --action merge "doc1.pdf" "doc2.pdf"

# Expandir todas as páginas silenciosamente em Nome_do_Documento_0001.pdf...
python main.py --action split "documento.pdf"

# Abrir a interface gráfica com os arquivos pré-carregados
python main.py --action gui "doc1.pdf" "doc2.pdf"

# Juntar todos os PDFs dentro de uma pasta silenciosamente
python main.py --action merge-folder "C:\Caminho\Da\Pasta"

# Registrar o menu de contexto no Windows via linha de comando
python main.py --register-menu

# Remover o menu de contexto do Windows
python main.py --unregister-menu
```

> **Dica no Windows 11:** O menu de contexto simplificado padrão do Windows 11 agrupa comandos estáticos do Registro sob a opção **"Mostrar mais opções"** (atalho `Shift + F10`). Ao clicar com o botão direito em um PDF e pressionar `Shift + F10`, o menu em cascata com as opções do DocForge será exibido.

---

## 📦 Como Compilar o Executável e o Instalador

O projeto conta com scripts batch automatizados na raiz:

### 1. Gerar a pasta standalone do Executável (`dist\DocForge PDF\`)
Compila com PyInstaller incluindo todas as dependências e o interpretador embutido:
```cmd
.\build.bat
```

### 2. Gerar o Instalador Único Setup (`dist_installer\DocForge_PDF_Setup_v1.1.0.exe`)
Compila o executável via PyInstaller e em seguida empacota no instalador oficial do Windows via **Inno Setup**:
```cmd
.\build_setup.bat
```
*(Requer o [Inno Setup 6](https://jrsoftware.org/isinfo.php) instalado no sistema, instalável via `winget install JRSoftware.InnoSetup`)*.

### 3. Publicar Release Automático no GitHub
O workflow [`.github/workflows/release.yml`](./.github/workflows/release.yml) executa os testes, compila o executável + instalador Inno Setup em ambiente limpo (`windows-latest`), gera o checksum `.sha256` e publica automaticamente na aba **Releases** sempre que uma tag `v*` é enviada:
```bash
git tag -a v1.1.0 -m "Release v1.1.0"
git push origin v1.1.0
```

---

## 🏗️ Estrutura do Projeto

```text
docforge_pdf/
├── docforge_pdf/
│   ├── core/
│   │   ├── ipc_collector.py   # Coordenação inter-processos (socket TCP local)
│   │   ├── pdf_engine.py      # Motor PyMuPDF (merge, split, thumbnails, metadados)
│   │   ├── sorter.py          # Ordenação alfanumérica natural e detecção de scanner
│   │   └── win_registry.py    # Integração com o Registro do Windows (HKCU)
│   ├── ui/
│   │   └── app_window.py      # Interface gráfica moderna em CustomTkinter
│   └── main.py                # Ponto de entrada interno do pacote
├── installer/
│   └── setup.iss              # Script de compilação do Inno Setup
├── tests/                     # Suíte de 60 testes automatizados com Pytest
├── build.bat                  # Script de build rápido com PyInstaller
├── build_setup.bat            # Script de compilação completa do instalador Setup
├── main.py                    # Ponto de entrada raiz
├── requirements.txt           # Dependências do projeto
└── README.md                  # Documentação do projeto
```

---

## 🧪 Qualidade e Testes

O projeto conta com cobertura extensiva de testes automatizados unitários e de integração:

* `test_pdf_engine.py`: manipulação de PDFs, quebras de páginas, senhas e extrações.
* `test_sorter.py`: ordenação natural alfanumérica e heurísticas de sequenciamento de scanner.
* `test_ipc_collector.py`: debounce TCP loopback e transferência de arquivos entre instâncias.
* `test_win_registry.py`: testes de escrita e remoção de chaves no Registro do Windows.
* `test_app_window.py`: validação de fluxos de interface gráfica e eventos.

Para executar toda a suíte:
```bash
pytest tests
```

---

## ⚖️ Licença

Distribuído sob a licença MIT. Consulte o arquivo `LICENSE` para mais informações.
