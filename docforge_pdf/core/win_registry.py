"""
Módulo de integração com o Registro do Windows (HKCU) e Shell Explorer.
Permite registrar e remover ações de menu de contexto no Windows Explorer
sem exigir permissões de Administrador, além de selecionar e ativar renomeação
inline (F2) em arquivos gerados.
"""

import ctypes
import os
import subprocess
import sys
import time
from typing import Optional, Tuple

try:
    import winreg
except ImportError:
    winreg = None


# Chaves do Registro em HKCU
PDF_SHELL_KEY = r"Software\Classes\SystemFileAssociations\.pdf\shell\DocForge"
DIR_SHELL_KEY = r"Software\Classes\Directory\shell\DocForge"
DIR_BG_SHELL_KEY = r"Software\Classes\Directory\Background\shell\DocForge"
EXPLORER_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer"
MIN_MULTI_INVOKE_THRESHOLD = 100

_OFASI_EDIT = 0x0001
_SHCNE_CREATE = 0x00000002
_SHCNF_PATHW = 0x0005


def is_windows() -> bool:
    """Verifica se o ambiente de execução é Windows com winreg disponível."""
    return sys.platform == "win32" and winreg is not None


def get_default_command_prefix() -> str:
    """
    Retorna o comando base para execução do DocForge PDF.
    Se o app estiver empacotado via PyInstaller, usa o executável (.exe).
    Caso contrário, usa o interpretador Python (preferindo pythonw.exe para suprimir console)
    apontando para main.py.
    """
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'

    python_exe = sys.executable
    if sys.platform == "win32":
        py_dir = os.path.dirname(python_exe)
        pythonw_candidate = os.path.join(py_dir, "pythonw.exe")
        if os.path.isfile(pythonw_candidate):
            python_exe = pythonw_candidate

    # Determinar caminho absoluto para o main.py
    current_dir = os.path.dirname(os.path.abspath(__file__))
    main_candidate = os.path.normpath(os.path.join(current_dir, "..", "main.py"))
    if not os.path.isfile(main_candidate):
        root_candidate = os.path.normpath(os.path.join(current_dir, "..", "..", "main.py"))
        if os.path.isfile(root_candidate):
            main_candidate = root_candidate

    return f'"{python_exe}" "{main_candidate}"'


def is_context_menu_registered() -> bool:
    """Verifica se o menu de contexto do DocForge está atualmente registrado no HKCU."""
    if not is_windows():
        return False

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY, 0, winreg.KEY_READ):
            return True
    except OSError:
        return False


def _set_reg_value(root_key, subkey_path: str, value_name: Optional[str], value_data: str) -> None:
    """Cria a chave (se não existir) e define um valor string."""
    with winreg.CreateKey(root_key, subkey_path) as key:
        winreg.SetValueEx(key, value_name, 0, winreg.REG_SZ, value_data)


def _delete_key_recursive(root_key, subkey_path: str) -> None:
    """Deleta recursivamente uma chave e todas as suas subchaves."""
    try:
        with winreg.OpenKey(root_key, subkey_path, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    sub = winreg.EnumKey(key, 0)
                    if not isinstance(sub, str):
                        break
                    _delete_key_recursive(root_key, f"{subkey_path}\\{sub}")
                except OSError:
                    break
        winreg.DeleteKey(root_key, subkey_path)
    except OSError:
        pass


def _ensure_explorer_multi_invoke_limit(min_limit: int = MIN_MULTI_INVOKE_THRESHOLD) -> None:
    """
    Garante que o limite de seleção múltipla do Explorer no HKCU (MultipleInvokePromptMinimum)
    seja de pelo menos min_limit itens, evitando ocultamento do menu acima de 15 arquivos.
    """
    current_val: Optional[int] = None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, EXPLORER_REG_KEY, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, "MultipleInvokePromptMinimum")
            if isinstance(val, int):
                current_val = val
    except (OSError, TypeError, ValueError):
        current_val = None

    if current_val is None or current_val < min_limit:
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, EXPLORER_REG_KEY) as key:
                winreg.SetValueEx(key, "MultipleInvokePromptMinimum", 0, winreg.REG_DWORD, min_limit)
        except (OSError, TypeError, ValueError):
            pass


def register_context_menu(app_path: Optional[str] = None) -> Tuple[bool, str]:
    """
    Registra as opções do DocForge no Menu de Contexto do Windows:
    1. Para arquivos .pdf (menu cascata ordenado com 3 ações via ExtendedSubCommandsKey e MultiSelectModel=Player).
    2. Para pastas e plano de fundo de pastas (ação de unir todos os PDFs da pasta).
    3. Eleva MultipleInvokePromptMinimum no HKCU para suportar lotes maiores no Explorer.
    """
    if not is_windows():
        return False, "A integração com o Registro está disponível apenas no ambiente Windows."

    try:
        cmd_prefix = app_path if app_path else get_default_command_prefix()
        clean_app = app_path.strip('"') if app_path else ""
        if clean_app and clean_app.lower().endswith(".exe"):
            exe_icon = clean_app
        else:
            exe_icon = sys.executable

        # Limpar registros anteriores do PDF para evitar chaves obsoletas
        _delete_key_recursive(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY)

        # 1. Configurar entrada âncora para arquivos .pdf (Menu Cascata)
        # O padrão do Windows para menus cascata sem elevação (HKCU) exige ExtendedSubCommandsKey
        # e que o valor Default (padrão) da âncora permaneça vazio.
        extended_sub_path = r"SystemFileAssociations\.pdf\shell\DocForge\SubCommands"
        _set_reg_value(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY, "MUIVerb", "DocForge PDF")
        _set_reg_value(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY, "ExtendedSubCommandsKey", extended_sub_path)
        _set_reg_value(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY, "Icon", exe_icon)
        _set_reg_value(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY, "MultiSelectModel", "Player")

        subcommands_base = f"{PDF_SHELL_KEY}\\SubCommands\\shell"

        # Subcomando 1: Juntar PDFs (Execução Headless + Renomeação no Explorer)
        sub1 = f"{subcommands_base}\\01_merge"
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub1, None, "Juntar PDFs")
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub1, "MUIVerb", "Juntar PDFs")
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub1, "Icon", exe_icon)
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub1, "MultiSelectModel", "Player")
        _set_reg_value(winreg.HKEY_CURRENT_USER, f"{sub1}\\command", None, f'{cmd_prefix} --action merge "%1"')

        # Subcomando 2: Expandir PDF (Separar Páginas em Nome_do_Documento_XXXX.pdf)
        sub2 = f"{subcommands_base}\\02_split"
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub2, None, "Expandir PDF (Separar Páginas)")
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub2, "MUIVerb", "Expandir PDF (Separar Páginas)")
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub2, "Icon", exe_icon)
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub2, "MultiSelectModel", "Player")
        _set_reg_value(winreg.HKEY_CURRENT_USER, f"{sub2}\\command", None, f'{cmd_prefix} --action split "%1"')

        # Subcomando 3: Abrir no DocForge (Interface Completa)
        sub3 = f"{subcommands_base}\\03_gui"
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub3, None, "Abrir no DocForge (Interface)")
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub3, "MUIVerb", "Abrir no DocForge (Interface)")
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub3, "Icon", exe_icon)
        _set_reg_value(winreg.HKEY_CURRENT_USER, sub3, "MultiSelectModel", "Player")
        _set_reg_value(winreg.HKEY_CURRENT_USER, f"{sub3}\\command", None, f'{cmd_prefix} --action gui "%1"')

        # 2. Configurar entrada para Pastas (Directory)
        _set_reg_value(winreg.HKEY_CURRENT_USER, DIR_SHELL_KEY, None, "DocForge: Juntar todos os PDFs desta pasta")
        _set_reg_value(winreg.HKEY_CURRENT_USER, DIR_SHELL_KEY, "MUIVerb", "DocForge: Juntar todos os PDFs desta pasta")
        _set_reg_value(winreg.HKEY_CURRENT_USER, DIR_SHELL_KEY, "Icon", exe_icon)
        _set_reg_value(winreg.HKEY_CURRENT_USER, f"{DIR_SHELL_KEY}\\command", None, f'{cmd_prefix} --action merge-folder "%1"')

        # 3. Configurar entrada para Plano de Fundo de Pastas (Directory Background)
        _set_reg_value(winreg.HKEY_CURRENT_USER, DIR_BG_SHELL_KEY, None, "DocForge: Juntar todos os PDFs desta pasta")
        _set_reg_value(winreg.HKEY_CURRENT_USER, DIR_BG_SHELL_KEY, "MUIVerb", "DocForge: Juntar todos os PDFs desta pasta")
        _set_reg_value(winreg.HKEY_CURRENT_USER, DIR_BG_SHELL_KEY, "Icon", exe_icon)
        _set_reg_value(winreg.HKEY_CURRENT_USER, f"{DIR_BG_SHELL_KEY}\\command", None, f'{cmd_prefix} --action merge-folder "%V"')

        # 4. Ajustar limite de seleção múltipla do Explorer para suportar lotes grandes
        _ensure_explorer_multi_invoke_limit()

        return True, "Menu de contexto do Windows registrado com sucesso!"
    except Exception as e:
        return False, f"Falha ao registrar menu de contexto: {e}"


def unregister_context_menu() -> Tuple[bool, str]:
    """Remove todas as entradas do DocForge do Menu de Contexto do Windows no HKCU."""
    if not is_windows():
        return False, "A integração com o Registro está disponível apenas no ambiente Windows."

    try:
        _delete_key_recursive(winreg.HKEY_CURRENT_USER, PDF_SHELL_KEY)
        _delete_key_recursive(winreg.HKEY_CURRENT_USER, DIR_SHELL_KEY)
        _delete_key_recursive(winreg.HKEY_CURRENT_USER, DIR_BG_SHELL_KEY)
        return True, "Menu de contexto removido com sucesso!"
    except Exception as e:
        return False, f"Falha ao remover menu de contexto: {e}"


def _select_in_explorer_win32(norm_path: str, edit_mode: bool) -> bool:
    """
    Usa SHOpenFolderAndSelectItems via ctypes para destacar o arquivo no Explorer
    e opcionalmente entrar em modo de renomeação inline (OFASI_EDIT / F2).
    """
    from ctypes import wintypes

    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32

    shell32.SHChangeNotify.argtypes = [
        wintypes.LONG,
        wintypes.UINT,
        wintypes.LPCVOID,
        wintypes.LPCVOID,
    ]
    shell32.SHChangeNotify.restype = None

    shell32.ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p

    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.ILFree.restype = None

    shell32.SHOpenFolderAndSelectItems.argtypes = [
        ctypes.c_void_p,
        wintypes.UINT,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    shell32.SHOpenFolderAndSelectItems.restype = wintypes.HRESULT

    ole32.CoInitialize.argtypes = [wintypes.LPVOID]
    ole32.CoInitialize.restype = wintypes.HRESULT
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None

    # Notifica o Shell sobre o novo arquivo antes de tentar destacá-lo/renomeá-lo
    shell32.SHChangeNotify(_SHCNE_CREATE, _SHCNF_PATHW, norm_path, None)
    if edit_mode:
        time.sleep(0.15)

    hr_co = ole32.CoInitialize(None)
    should_uninit = hr_co in (0, 1)  # S_OK ou S_FALSE

    pidl = shell32.ILCreateFromPathW(norm_path)
    if not pidl:
        if should_uninit:
            ole32.CoUninitialize()
        return False

    try:
        flags = _OFASI_EDIT if edit_mode else 0
        hr = shell32.SHOpenFolderAndSelectItems(pidl, 0, None, flags)
        return hr == 0
    finally:
        shell32.ILFree(pidl)
        if should_uninit:
            ole32.CoUninitialize()


def reveal_in_explorer(target_path: str, edit_mode: bool = False) -> bool:
    """
    Abre o explorador de arquivos destacando o arquivo gerado ou abrindo a pasta de destino.
    Se edit_mode=True no Windows para um arquivo, inicia a renomeação inline (F2) via OFASI_EDIT.
    """
    if not target_path or not os.path.exists(target_path):
        return False

    if os.environ.get("DOCFORGE_NO_EXPLORER") == "1":
        return True

    abs_path = os.path.abspath(target_path)
    try:
        if sys.platform == "win32":
            norm_path = os.path.normpath(abs_path)
            if os.path.isfile(norm_path):
                try:
                    if _select_in_explorer_win32(norm_path, edit_mode=edit_mode):
                        return True
                except Exception:
                    pass
                subprocess.Popen(f'explorer /select,"{norm_path}"')
            else:
                os.startfile(norm_path)
            return True
        elif sys.platform == "darwin":
            if os.path.isfile(abs_path):
                subprocess.Popen(["open", "-R", abs_path])
            else:
                subprocess.Popen(["open", abs_path])
            return True
        else:
            folder = os.path.dirname(abs_path) if os.path.isfile(abs_path) else abs_path
            subprocess.Popen(["xdg-open", folder])
            return True
    except Exception:
        return False
