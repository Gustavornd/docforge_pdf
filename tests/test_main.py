import os
import shutil
import socket
import subprocess
import sys
import tempfile
from unittest.mock import MagicMock, patch
import pymupdf as fitz
import pytest

from docforge_pdf import main as docforge_main


@pytest.fixture
def temp_dir():
    d = tempfile.mkdtemp()
    yield d
    shutil.rmtree(d, ignore_errors=True)


def _create_sample_pdf(filepath: str, pages: int = 1):
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((50, 50), f"Page {i + 1}")
    doc.save(filepath)
    doc.close()


def _get_free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_expand_and_normalize_inputs_empty():
    res = docforge_main.expand_and_normalize_inputs([])
    assert res == []
    res2 = docforge_main.expand_and_normalize_inputs(["", "   "])
    assert res2 == []


def test_expand_and_normalize_inputs_files(temp_dir):
    f1 = os.path.join(temp_dir, "Doc_001.pdf")
    f2 = os.path.join(temp_dir, "Doc_002.pdf")
    txt = os.path.join(temp_dir, "notes.txt")
    _create_sample_pdf(f1)
    _create_sample_pdf(f2)
    with open(txt, "w") as fp:
        fp.write("hello")

    inputs = [f1, f2, txt, os.path.join(temp_dir, "non_existent.pdf"), f1]
    expanded = docforge_main.expand_and_normalize_inputs(inputs)

    assert len(expanded) == 2
    assert expanded[0] == os.path.abspath(f1)
    assert expanded[1] == os.path.abspath(f2)


def test_expand_and_normalize_inputs_directory(temp_dir):
    f1 = os.path.join(temp_dir, "Scan_10.pdf")
    f2 = os.path.join(temp_dir, "Scan_2.pdf")
    f3 = os.path.join(temp_dir, "Scan_1.pdf")
    _create_sample_pdf(f1)
    _create_sample_pdf(f2)
    _create_sample_pdf(f3)

    expanded = docforge_main.expand_and_normalize_inputs([temp_dir])
    assert len(expanded) == 3
    names = [os.path.basename(p) for p in expanded]
    assert names == ["Scan_1.pdf", "Scan_2.pdf", "Scan_10.pdf"]


def test_execute_headless_merge_success_and_collision(temp_dir):
    f1 = os.path.join(temp_dir, "Documento_0001.pdf")
    f2 = os.path.join(temp_dir, "Documento_0002.pdf")
    _create_sample_pdf(f1, pages=2)
    _create_sample_pdf(f2, pages=3)

    with patch.object(docforge_main, "reveal_in_explorer") as mock_reveal:
        ok = docforge_main.execute_headless_merge([f2, f1])
        assert ok is True
        expected_out = os.path.join(temp_dir, "Documento_Completo.pdf")
        mock_reveal.assert_called_once_with(expected_out, edit_mode=True)

        # Segunda chamada na mesma pasta não sobrescreve o arquivo existente
        ok2 = docforge_main.execute_headless_merge([f2, f1])
        assert ok2 is True
        expected_out_2 = os.path.join(temp_dir, "Documento_Completo (1).pdf")
        mock_reveal.assert_called_with(expected_out_2, edit_mode=True)

    assert os.path.isfile(expected_out)
    assert os.path.isfile(expected_out_2)

    doc = fitz.open(expected_out)
    assert doc.page_count == 5
    doc.close()


def test_execute_headless_merge_single_file_returns_false(temp_dir):
    f1 = os.path.join(temp_dir, "Documento_0001.pdf")
    _create_sample_pdf(f1, pages=2)

    with patch.object(docforge_main, "_show_native_alert") as mock_alert:
        assert docforge_main.execute_headless_merge([]) is False
        assert docforge_main.execute_headless_merge([f1]) is False
        mock_alert.assert_called_once()


def test_main_cli_merge_is_headless_and_triggers_edit_mode(temp_dir):
    files = []
    for i in range(1, 13):
        p = os.path.join(temp_dir, f"Documento_{i:04d}.pdf")
        _create_sample_pdf(p, pages=1)
        files.append(p)

    with patch.object(docforge_main, "reveal_in_explorer") as mock_reveal, \
         patch.object(docforge_main, "DocForgeApp") as mock_app_cls:
        ret = docforge_main.main(["--action", "merge", *files, "--port", str(_get_free_port()), "--debounce", "0.01"])
        assert ret == 0
        mock_app_cls.assert_not_called()
        expected_out = os.path.join(temp_dir, "Documento_Completo.pdf")
        mock_reveal.assert_called_once_with(expected_out, edit_mode=True)

    doc = fitz.open(expected_out)
    assert doc.page_count == 12
    doc.close()


def test_main_cli_fast_merge_scanner_sequence(temp_dir):
    f1 = os.path.join(temp_dir, "Scan_001.pdf")
    f2 = os.path.join(temp_dir, "Scan_002.pdf")
    _create_sample_pdf(f1)
    _create_sample_pdf(f2)

    with patch.object(docforge_main, "reveal_in_explorer") as mock_reveal, \
         patch.object(docforge_main, "DocForgeApp") as mock_app_cls:
        ret = docforge_main.main(["--action", "fast-merge", f1, f2, "--port", str(_get_free_port()), "--debounce", "0.01"])
        assert ret == 0
        mock_app_cls.assert_not_called()
        expected_out = os.path.join(temp_dir, "Scan_Completo.pdf")
        mock_reveal.assert_called_once_with(expected_out, edit_mode=True)

    assert os.path.isfile(expected_out)


def test_main_cli_split_is_headless_and_expands_all_selected(temp_dir):
    f1 = os.path.join(temp_dir, "Contrato.pdf")
    f2 = os.path.join(temp_dir, "Anexo.pdf")
    _create_sample_pdf(f1, pages=7)
    _create_sample_pdf(f2, pages=3)

    with patch.object(docforge_main, "reveal_in_explorer") as mock_reveal, \
         patch.object(docforge_main, "DocForgeApp") as mock_app_cls:
        ret = docforge_main.main(["--action", "split", f1, f2, "--port", str(_get_free_port()), "--debounce", "0.01"])
        assert ret == 0
        mock_app_cls.assert_not_called()
        mock_reveal.assert_called_once_with(
            os.path.join(temp_dir, "Anexo_0001.pdf"),
            edit_mode=False,
        )

    for i in range(1, 8):
        assert os.path.isfile(os.path.join(temp_dir, f"Contrato_{i:04d}.pdf"))
    for i in range(1, 4):
        assert os.path.isfile(os.path.join(temp_dir, f"Anexo_{i:04d}.pdf"))


def test_main_cli_merge_folder_is_headless(temp_dir):
    f1 = os.path.join(temp_dir, "Doc_1.pdf")
    f2 = os.path.join(temp_dir, "Doc_2.pdf")
    _create_sample_pdf(f1)
    _create_sample_pdf(f2)

    with patch.object(docforge_main, "reveal_in_explorer") as mock_reveal, \
         patch.object(docforge_main, "DocForgeApp") as mock_app_cls:
        ret = docforge_main.main(["--action", "merge-folder", temp_dir, "--port", str(_get_free_port()), "--debounce", "0.01"])
        assert ret == 0
        mock_app_cls.assert_not_called()
        expected_out = os.path.join(temp_dir, "Doc_Completo.pdf")
        mock_reveal.assert_called_once_with(expected_out, edit_mode=True)


def test_main_cli_gui_and_empty_launches_ui(temp_dir):
    f1 = os.path.join(temp_dir, "Doc_1.pdf")
    _create_sample_pdf(f1)

    mock_app = MagicMock()
    with patch("docforge_pdf.main.DocForgeApp", return_value=mock_app) as mock_app_cls:
        ret_empty = docforge_main.main([])
        assert ret_empty == 0
        mock_app_cls.assert_called_with(initial_files=[], initial_action="merge")

        ret_gui = docforge_main.main(["--action", "gui", f1, "--port", str(_get_free_port()), "--debounce", "0.01"])
        assert ret_gui == 0
        mock_app_cls.assert_called_with(initial_files=[os.path.abspath(f1)], initial_action="merge")
        assert mock_app.mainloop.call_count == 2


def test_main_cli_register_and_unregister_menu():
    with patch("docforge_pdf.main.register_context_menu", return_value=(True, "OK")) as mock_reg, \
         patch("docforge_pdf.main.unregister_context_menu", return_value=(True, "OK")) as mock_unreg:
        ret_reg = docforge_main.main(["--register-menu"])
        assert ret_reg == 0
        mock_reg.assert_called_once()

        ret_unreg = docforge_main.main(["--unregister-menu"])
        assert ret_unreg == 0
        mock_unreg.assert_called_once()


def test_real_multi_subprocess_explorer_simulation(temp_dir):
    """
    Lança 10 processos OS reais em paralelo simulando a invocação simultânea do Windows Explorer.
    Garante que apenas 1 arquivo mesclado com 10 páginas é produzido.
    """
    files = []
    for i in range(1, 11):
        p = os.path.join(temp_dir, f"Documento_{i:04d}.pdf")
        _create_sample_pdf(p, pages=1)
        files.append(p)

    port = _get_free_port()
    env = os.environ.copy()
    env["DOCFORGE_NO_EXPLORER"] = "1"
    main_script = os.path.abspath(docforge_main.__file__)

    procs = [
        subprocess.Popen(
            [sys.executable, main_script, "--action", "merge", "--port", str(port), "--debounce", "0.8", f],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for f in files
    ]

    for proc in procs:
        ret = proc.wait(timeout=15)
        assert ret == 0

    merged_files = [
        name for name in os.listdir(temp_dir)
        if name.endswith(".pdf") and "Completo" in name
    ]
    assert merged_files == ["Documento_Completo.pdf"]

    doc = fitz.open(os.path.join(temp_dir, "Documento_Completo.pdf"))
    assert doc.page_count == 10
    doc.close()
