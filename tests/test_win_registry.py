from unittest.mock import MagicMock, patch
import pytest
from docforge_pdf.core import win_registry


def test_win_registry_non_windows_behavior():
    if not win_registry.is_windows():
        assert win_registry.is_context_menu_registered() is False
        ok, msg = win_registry.register_context_menu()
        assert ok is False
        assert "Windows" in msg

        ok, msg = win_registry.unregister_context_menu()
        assert ok is False
        assert "Windows" in msg


def test_get_default_command_prefix():
    prefix = win_registry.get_default_command_prefix()
    assert isinstance(prefix, str)
    assert len(prefix) > 0
    assert "main.py" in prefix or "python" in prefix.lower()


def test_win_registry_mocked_windows():
    mock_winreg = MagicMock()
    mock_winreg.HKEY_CURRENT_USER = "HKCU"
    mock_winreg.REG_SZ = 1
    mock_winreg.REG_DWORD = 4

    created_keys = {}
    set_values = []

    def mock_create_key(root, subkey):
        full = f"{root}\\{subkey}"
        created_keys[full] = {}
        mock_handle = MagicMock()
        mock_handle.__enter__ = MagicMock(return_value=full)
        mock_handle.__exit__ = MagicMock(return_value=False)
        return mock_handle

    def mock_set_value_ex(key, value_name, reserved, reg_type, value_data):
        set_values.append((key, value_name, reg_type, value_data))

    mock_winreg.CreateKey.side_effect = mock_create_key
    mock_winreg.SetValueEx.side_effect = mock_set_value_ex
    mock_winreg.OpenKey.side_effect = OSError("not found")

    with patch.object(win_registry, "winreg", mock_winreg), \
         patch.object(win_registry, "sys") as mock_sys:
        mock_sys.platform = "win32"
        mock_sys.executable = "C:\\Python\\python.exe"
        mock_sys.frozen = False

        assert win_registry.is_windows() is True

        ok, msg = win_registry.register_context_menu(app_path='"C:\\DocForge\\DocForge.exe"')
        assert ok is True
        assert "sucesso" in msg.lower()

        # Check PDF shell key, subcommands, and Directory shell key
        assert any(win_registry.PDF_SHELL_KEY in k for k in created_keys)
        assert any("01_merge" in k for k in created_keys)
        assert any("02_split" in k for k in created_keys)
        assert any("03_gui" in k for k in created_keys)
        assert any(win_registry.DIR_SHELL_KEY in k for k in created_keys)

        # Verify MultiSelectModel="Player" on anchor and subcommands
        multi_select_entries = [
            (k, v) for (k, name, _, v) in set_values if name == "MultiSelectModel"
        ]
        assert len(multi_select_entries) == 4
        assert all(v == "Player" for _, v in multi_select_entries)

        # Verify MultipleInvokePromptMinimum=100 was configured
        limit_entries = [
            (k, v)
            for (k, name, _, v) in set_values
            if name == "MultipleInvokePromptMinimum"
        ]
        assert len(limit_entries) == 1
        assert limit_entries[0][1] == 100
