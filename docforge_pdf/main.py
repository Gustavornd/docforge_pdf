"""
Ponto de entrada principal do DocForge PDF.
Gerencia argumentos CLI, comunicação inter-processos (IPC) para seleção múltipla do Explorer,
execução silenciosa (headless) de ações de menu de contexto e lançamento sob demanda da GUI.
"""

import argparse
import ctypes
import logging
import logging.handlers
import os
from pathlib import Path
import sys
import tempfile
from typing import List, Optional

# Garantir que a raiz do projeto esteja no sys.path
pkg_parent = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if pkg_parent not in sys.path:
    sys.path.insert(0, pkg_parent)

# Imports leves (apenas stdlib) no topo para startup ultra-rápido do cliente IPC
from docforge_pdf.core import ipc_collector, sorter
from docforge_pdf.core.win_registry import (
    register_context_menu,
    reveal_in_explorer,
    unregister_context_menu,
)

# Carregados sob demanda apenas no processo Mestre ou quando a UI for aberta
DocForgeApp = None
pdf_engine = None

logger = logging.getLogger("docforge_main")


def _get_pdf_engine():
    """Carrega o motor PyMuPDF sob demanda (apenas no processo Mestre)."""
    global pdf_engine
    if pdf_engine is None:
        from docforge_pdf.core import pdf_engine as _pdf_engine
        pdf_engine = _pdf_engine
    return pdf_engine


def _get_app_class():
    """Carrega a interface gráfica CustomTkinter sob demanda."""
    global DocForgeApp
    if DocForgeApp is None:
        from docforge_pdf.ui.app_window import DocForgeApp as _DocForgeApp
        DocForgeApp = _DocForgeApp
    return DocForgeApp


def _configure_runtime_logging() -> None:
    """
    Protege stdout/stderr em builds --noconsole e ativa log rotativo em %LOCALAPPDATA%
    para diagnóstico de execuções disparadas pelo Windows Explorer.
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    root_logger = logging.getLogger()
    if not root_logger.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
        )

    has_file_handler = any(
        isinstance(h, logging.handlers.RotatingFileHandler) for h in root_logger.handlers
    )
    if not has_file_handler:
        try:
            base_dir = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
            log_dir = os.path.join(base_dir, "DocForge PDF", "logs")
            os.makedirs(log_dir, exist_ok=True)
            log_path = os.path.join(log_dir, "docforge.log")
            file_handler = logging.handlers.RotatingFileHandler(
                log_path,
                maxBytes=1_000_000,
                backupCount=2,
                encoding="utf-8",
            )
            file_handler.setFormatter(
                logging.Formatter("[%(asctime)s] [%(levelname)s] %(name)s: %(message)s")
            )
            root_logger.addHandler(file_handler)
        except OSError:
            pass


def _unique_output_path(directory: str, filename: str) -> str:
    """
    Retorna um caminho de arquivo único em directory para evitar sobrescrever arquivos existentes.
    Ex: Documento_Completo.pdf -> Documento_Completo (1).pdf -> Documento_Completo (2).pdf
    """
    candidate = os.path.join(directory, filename)
    if not os.path.exists(candidate):
        return candidate

    stem = Path(filename).stem
    suffix = Path(filename).suffix or ".pdf"
    counter = 1
    while True:
        alt_name = f"{stem} ({counter}){suffix}"
        alt_path = os.path.join(directory, alt_name)
        if not os.path.exists(alt_path):
            return alt_path
        counter += 1


def _show_native_alert(title: str, message: str, is_error: bool = True) -> None:
    """Exibe alerta nativo do Windows em falhas headless sem carregar Tkinter."""
    if (
        sys.platform == "win32"
        and os.environ.get("DOCFORGE_NO_EXPLORER") != "1"
        and "PYTEST_CURRENT_TEST" not in os.environ
    ):
        try:
            flags = 0x00000010 if is_error else 0x00000030  # MB_ICONERROR / MB_ICONWARNING
            ctypes.windll.user32.MessageBoxW(0, message, title, flags)
        except Exception:
            pass


def expand_and_normalize_inputs(inputs: List[str]) -> List[str]:
    """
    Expande caminhos de entrada:
    - Se for um arquivo .pdf existente: inclui o caminho absoluto.
    - Se for um diretório existente: busca todos os arquivos .pdf dentro dele.
    - Remove duplicatas preservando a ordem natural de detecção.
    """
    result: List[str] = []
    seen = set()

    for item in inputs:
        if not item:
            continue
        abs_p = os.path.abspath(item.strip('"'))
        if os.path.isdir(abs_p):
            dir_pdfs: List[str] = []
            try:
                for entry in os.listdir(abs_p):
                    if entry.lower().endswith(".pdf"):
                        full_path = os.path.join(abs_p, entry)
                        if os.path.isfile(full_path):
                            dir_pdfs.append(full_path)
            except OSError as e:
                logger.warning(f"Erro ao ler diretório '{abs_p}': {e}")

            sorted_dir = sorter.natural_sort(dir_pdfs)
            for f in sorted_dir:
                if f not in seen:
                    seen.add(f)
                    result.append(f)
        elif os.path.isfile(abs_p):
            if abs_p.lower().endswith(".pdf") and abs_p not in seen:
                seen.add(abs_p)
                result.append(abs_p)
        else:
            logger.debug(f"Caminho ignorado (inexistente ou não-PDF): {abs_p}")

    return result


def execute_headless_merge(file_list: List[str]) -> bool:
    """
    Executa a união silenciosa (sem UI) dos PDFs fornecidos.
    Ordena alfanumericamente, gera nome único na pasta de origem e ativa
    a renomeação direta no Windows Explorer (OFASI_EDIT / F2).
    """
    if not file_list or len(file_list) < 2:
        logger.warning("Merge headless requer pelo menos 2 arquivos PDF.")
        if file_list and len(file_list) == 1:
            _show_native_alert(
                "DocForge PDF",
                "Selecione 2 ou mais arquivos PDF para juntar.",
                is_error=False,
            )
        return False

    try:
        sorted_files = sorter.natural_sort(file_list)
        output_name = sorter.suggest_output_filename(sorted_files)
        first_dir = os.path.dirname(sorted_files[0])
        dest_path = _unique_output_path(first_dir, output_name)

        logger.info(f"Executando Merge headless para {len(sorted_files)} arquivos -> '{dest_path}'")
        _get_pdf_engine().merge_pdfs(sorted_files, dest_path)
        reveal_in_explorer(dest_path, edit_mode=True)
        return True
    except Exception as e:
        logger.error(f"Falha ao executar Merge headless: {e}")
        _show_native_alert(
            "DocForge PDF - Erro ao Juntar",
            f"Não foi possível juntar os PDFs selecionados:\n\n{e}",
            is_error=True,
        )
        return False


def execute_fast_merge(file_list: List[str]) -> bool:
    """Compatibilidade com chamadas legadas de Fast-Merge: delega para merge headless."""
    return execute_headless_merge(file_list)


def execute_headless_split(file_list: List[str]) -> bool:
    """
    Executa a expansão silenciosa (sem UI) de todas as páginas de cada PDF selecionado.
    Salva na mesma pasta de origem seguindo o padrão Nome_do_Documento_XXXX.pdf.
    """
    if not file_list:
        return False

    sorted_files = sorter.natural_sort(file_list)
    engine = _get_pdf_engine()
    all_generated: List[str] = []
    errors: List[str] = []

    for pdf_path in sorted_files:
        try:
            out_dir = os.path.dirname(pdf_path)
            prefix = Path(pdf_path).stem
            logger.info(f"Executando Expandir (Split) headless para '{pdf_path}' -> prefixo '{prefix}'")
            generated = engine.split_all_pages(
                file_path=pdf_path,
                output_dir=out_dir,
                prefix=prefix,
                min_pad=4,
            )
            all_generated.extend(generated)
        except Exception as e:
            logger.error(f"Falha ao expandir '{pdf_path}': {e}")
            errors.append(f"{os.path.basename(pdf_path)}: {e}")

    if all_generated:
        reveal_in_explorer(all_generated[0], edit_mode=False)

    if errors:
        _show_native_alert(
            "DocForge PDF - Erro ao Expandir",
            "Ocorreram erros ao separar páginas:\n\n" + "\n".join(errors),
            is_error=True,
        )

    return len(all_generated) > 0 and not errors


def build_arg_parser() -> argparse.ArgumentParser:
    """Configura o analisador de argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        description="DocForge PDF - Ferramenta Especializada de União e Divisão de PDFs."
    )
    parser.add_argument(
        "--action",
        choices=["merge", "fast-merge", "split", "merge-folder", "gui"],
        default="merge",
        help="Ação a ser executada com os arquivos fornecidos.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=ipc_collector.DEFAULT_PORT,
        help="Porta TCP local para coordenação IPC entre instâncias do Explorer.",
    )
    parser.add_argument(
        "--debounce",
        type=float,
        default=ipc_collector.DEFAULT_DEBOUNCE,
        help="Tempo de espera de debounce em segundos para acumulação de instâncias.",
    )
    parser.add_argument(
        "--register-menu",
        action="store_true",
        help="Registra as ações do DocForge no Menu de Contexto do Windows Explorer.",
    )
    parser.add_argument(
        "--unregister-menu",
        action="store_true",
        help="Remove as ações do DocForge do Menu de Contexto do Windows Explorer.",
    )
    parser.add_argument(
        "files",
        nargs="*",
        default=[],
        help="Caminhos de arquivos PDF ou pastas para processamento.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """
    Ponto de entrada principal da aplicação.
    """
    _configure_runtime_logging()
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.register_menu:
        ok, msg = register_context_menu()
        logger.info(msg)
        return 0 if ok else 1

    if args.unregister_menu:
        ok, msg = unregister_context_menu()
        logger.info(msg)
        return 0 if ok else 1

    raw_files = list(args.files)
    effective_action = args.action

    if effective_action == "merge-folder":
        effective_action = "merge"

    # Expandir caminhos (diretórios viram lista de PDFs)
    input_files = expand_and_normalize_inputs(raw_files)

    # Coordenação Inter-Processos (IPC) para múltiplas instâncias disparadas pelo Explorer
    is_master, resolved_action, collected_files = ipc_collector.collect_files_via_ipc(
        action=effective_action,
        incoming_files=input_files,
        port=args.port,
        debounce_seconds=args.debounce,
        exit_on_client=True,
    )

    if not is_master:
        return 0

    final_files = expand_and_normalize_inputs(collected_files)
    logger.info(
        f"[PID={os.getpid()}] Master coletou {len(final_files)} arquivo(s) para action='{resolved_action}'"
    )

    # 1. Abertura explícita da interface gráfica (ou abertura sem arquivos)
    if not final_files or resolved_action == "gui":
        app_cls = _get_app_class()
        app = app_cls(
            initial_files=final_files,
            initial_action="merge",
        )
        app.mainloop()
        return 0

    # 2. Execução Headless de União (Merge / Fast-Merge / Merge-Folder)
    if resolved_action in ("merge", "fast-merge"):
        return 0 if execute_headless_merge(final_files) else 1

    # 3. Execução Headless de Expansão (Split todas as páginas)
    if resolved_action == "split":
        return 0 if execute_headless_split(final_files) else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
