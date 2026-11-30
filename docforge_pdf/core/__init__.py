"""
Módulos centrais do DocForge PDF.
Os símbolos de pdf_engine são carregados sob demanda (PEP 562) para manter
o tempo de inicialização de clientes IPC no mínimo possível.
"""

import importlib

from .sorter import (
    natural_sort,
    natural_sort_key,
    is_scanner_sequence,
    detect_scanner_sequence,
    suggest_output_filename,
)
from .ipc_collector import collect_files_via_ipc
from .win_registry import (
    is_windows,
    is_context_menu_registered,
    register_context_menu,
    unregister_context_menu,
    get_default_command_prefix,
)

_PDF_ENGINE_EXPORTS = {
    "format_file_size",
    "parse_page_query",
    "render_page_thumbnail",
    "get_pdf_info",
    "merge_pdfs",
    "split_all_pages",
    "extract_pages",
}


def __getattr__(name: str):
    if name == "pdf_engine":
        mod = importlib.import_module(".pdf_engine", __name__)
        globals()["pdf_engine"] = mod
        return mod
    if name in _PDF_ENGINE_EXPORTS:
        mod = importlib.import_module(".pdf_engine", __name__)
        globals()["pdf_engine"] = mod
        val = getattr(mod, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
