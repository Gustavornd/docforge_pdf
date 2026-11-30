import pytest
from docforge_pdf.core.sorter import (
    natural_sort,
    natural_sort_key,
    is_scanner_sequence,
    detect_scanner_sequence,
    suggest_output_filename,
)


def test_natural_sort_numeric():
    files = [
        "Arquivo_10.pdf",
        "Arquivo_1.pdf",
        "Arquivo_2.pdf",
        "Arquivo_20.pdf",
        "Arquivo_3.pdf"
    ]
    sorted_files = natural_sort(files)
    assert sorted_files == [
        "Arquivo_1.pdf",
        "Arquivo_2.pdf",
        "Arquivo_3.pdf",
        "Arquivo_10.pdf",
        "Arquivo_20.pdf"
    ]


def test_natural_sort_mixed_case_and_paths():
    files = [
        "/docs/Scan_b.pdf",
        "/docs/scan_a.pdf",
        "/docs/Scan_10.pdf",
        "/docs/scan_2.pdf"
    ]
    sorted_files = natural_sort(files)
    assert sorted_files == [
        "/docs/scan_2.pdf",
        "/docs/Scan_10.pdf",
        "/docs/scan_a.pdf",
        "/docs/Scan_b.pdf"
    ]


def test_natural_sort_empty_and_none():
    assert natural_sort([]) == []
    assert natural_sort_key("") == []


def test_detect_scanner_sequence_standard():
    files = ["Doc_001.pdf", "Doc_002.pdf", "Doc_003.pdf"]
    is_seq, prefix = detect_scanner_sequence(files)
    assert is_seq is True
    assert prefix == "Doc"
    assert is_scanner_sequence(files) is True


def test_detect_scanner_sequence_hyphen():
    files = ["Contrato-1.pdf", "Contrato-2.pdf"]
    is_seq, prefix = detect_scanner_sequence(files)
    assert is_seq is True
    assert prefix == "Contrato"


def test_detect_scanner_sequence_spaces():
    files = ["Página 01.pdf", "Página 02.pdf"]
    is_seq, prefix = detect_scanner_sequence(files)
    assert is_seq is True
    assert prefix == "Página"


def test_detect_scanner_sequence_pure_numbers():
    files = ["001.pdf", "002.pdf", "003.pdf"]
    is_seq, prefix = detect_scanner_sequence(files)
    assert is_seq is True
    assert prefix == ""


def test_detect_scanner_sequence_different_prefixes():
    files = ["RG_01.pdf", "CPF_02.pdf"]
    is_seq, prefix = detect_scanner_sequence(files)
    assert is_seq is False
    assert prefix == ""
    assert is_scanner_sequence(files) is False


def test_detect_scanner_sequence_without_numbers():
    files = ["RG.pdf", "CPF.pdf", "Comprovante.pdf"]
    assert is_scanner_sequence(files) is False


def test_detect_scanner_sequence_single_file():
    assert is_scanner_sequence(["Doc_001.pdf"]) is False


def test_detect_scanner_sequence_duplicates():
    files = ["Doc_001.pdf", "Doc_001.pdf"]
    assert is_scanner_sequence(files) is False


def test_detect_scanner_sequence_cross_folder():
    files = ["/dirA/Doc_001.pdf", "/dirB/Doc_002.pdf"]
    assert is_scanner_sequence(files) is False


def test_suggest_output_filename():
    # Sequence with prefix
    assert suggest_output_filename(["Doc_001.pdf", "Doc_002.pdf"]) == "Doc_Completo.pdf"

    # Sequence with pure numbers
    assert suggest_output_filename(["001.pdf", "002.pdf"]) == "Documentos_Completo.pdf"

    # Common prefix but not scanner sequence
    assert suggest_output_filename(["Contrato_ClienteA.pdf", "Contrato_ClienteB.pdf"]) == "Contrato_Cliente_Completo.pdf"
    assert suggest_output_filename(["Contrato_A.pdf", "Contrato_B.pdf"]) == "Contrato_Completo.pdf"

    # Disparate names
    assert suggest_output_filename(["RG.pdf", "CPF.pdf"]) == "Documentos_Unificados.pdf"

    # Empty list
    assert suggest_output_filename([]) == "Documentos_Unificados.pdf"


def test_detect_scanner_sequence_documento_xxxx_any_count():
    # 30 partes no padrão Documento_XXXX.pdf fora de ordem
    files_30 = [f"C:/scans/Documento_{i:04d}.pdf" for i in range(30, 0, -1)]
    sorted_30 = natural_sort(files_30)
    assert sorted_30[0].endswith("Documento_0001.pdf")
    assert sorted_30[-1].endswith("Documento_0030.pdf")

    is_seq, prefix = detect_scanner_sequence(files_30)
    assert is_seq is True
    assert prefix == "Documento"
    assert suggest_output_filename(files_30) == "Documento_Completo.pdf"

    # 120 partes
    files_120 = [f"C:/scans/Documento_{i:04d}.pdf" for i in range(1, 121)]
    assert detect_scanner_sequence(files_120) == (True, "Documento")


def test_detect_scanner_sequence_digit_transitions_mixed_sep_and_parens():
    # Transição 0999 -> 1000 -> 10000
    trans = [
        "C:/scans/Documento_10000.pdf",
        "C:/scans/Documento_0999.pdf",
        "C:/scans/Documento_1000.pdf",
    ]
    assert [p.split("/")[-1] for p in natural_sort(trans)] == [
        "Documento_0999.pdf",
        "Documento_1000.pdf",
        "Documento_10000.pdf",
    ]
    assert detect_scanner_sequence(trans) == (True, "Documento")

    # Separadores mistos (_ e -)
    mixed = ["C:/scans/Documento_0001.pdf", "C:/scans/Documento-0002.pdf"]
    assert detect_scanner_sequence(mixed) == (True, "Documento")

    # Sufixo numérico entre parênteses
    parens = ["C:/scans/Documento (1).pdf", "C:/scans/Documento (2).pdf", "C:/scans/Documento (10).pdf"]
    assert detect_scanner_sequence(parens) == (True, "Documento")
    assert suggest_output_filename(parens) == "Documento_Completo.pdf"
