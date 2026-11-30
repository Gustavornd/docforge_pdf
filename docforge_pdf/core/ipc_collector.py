"""
Módulo de comunicação inter-processos (IPC) para tratar múltiplas instâncias
disparadas pelo Windows Explorer ao selecionar múltiplos arquivos.
"""

import ctypes
import json
import logging
import os
import socket
import sys
import tempfile
import time
from typing import List, Optional, Tuple

if sys.platform == "win32":
    from ctypes import wintypes

logger = logging.getLogger(__name__)

DEFAULT_PORT = 59123
DEFAULT_DEBOUNCE = 1.0  # 1 segundo para acomodar rajadas do Explorer

_ERROR_ALREADY_EXISTS = 183


def _send_payload(sock: socket.socket, payload: dict) -> None:
    data = json.dumps(payload).encode("utf-8") + b"\n"
    sock.sendall(data)


def _read_payload(sock: socket.socket, max_bytes: int = 65536) -> Optional[dict]:
    buffer = b""
    while b"\n" not in buffer:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buffer += chunk
        if len(buffer) > max_bytes:
            break
    if not buffer:
        return None
    line = buffer.split(b"\n")[0].decode("utf-8")
    return json.loads(line)


def _write_state_atomic(state_path: str, actual_port: int) -> None:
    """Grava a porta efêmera ativa de forma atômica via arquivo temporário."""
    tmp_path = f"{state_path}.{os.getpid()}.tmp"
    payload = {"port": actual_port, "pid": os.getpid()}
    with open(tmp_path, "w", encoding="utf-8") as fp:
        json.dump(payload, fp)
    os.replace(tmp_path, state_path)


def _read_state_port(state_path: str, wait_seconds: float = 0.3) -> Optional[int]:
    """Lê a porta TCP ativa do Mestre a partir do arquivo de estado."""
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() <= deadline:
        try:
            if os.path.isfile(state_path):
                with open(state_path, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                port_val = data.get("port")
                if isinstance(port_val, int) and port_val > 0:
                    return port_val
        except (OSError, ValueError, TypeError):
            pass
        time.sleep(0.01)
    return None


def _remove_file_silent(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _get_win32_kernel32():
    """Retorna handle configurado para kernel32 com use_last_error=True."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE

    kernel32.CreateEventW.argtypes = [
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.BOOL,
        wintypes.LPCWSTR,
    ]
    kernel32.CreateEventW.restype = wintypes.HANDLE

    kernel32.SetEvent.argtypes = [wintypes.HANDLE]
    kernel32.SetEvent.restype = wintypes.BOOL

    kernel32.ResetEvent.argtypes = [wintypes.HANDLE]
    kernel32.ResetEvent.restype = wintypes.BOOL

    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    return kernel32


def _send_to_master(actual_port: int, payload: dict) -> bool:
    """Conecta ao socket do Mestre, envia o payload e aguarda ACK."""
    client_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_sock.settimeout(2.0)
    try:
        client_sock.connect(("127.0.0.1", actual_port))
        _send_payload(client_sock, payload)
        ack = _read_payload(client_sock)
        return bool(ack and ack.get("status") == "ok")
    except (ConnectionRefusedError, socket.timeout, OSError, ValueError):
        return False
    finally:
        try:
            client_sock.close()
        except Exception:
            pass


def _collect_win32(
    action: str,
    normalized_files: List[str],
    port: int,
    debounce_seconds: float,
    exit_on_client: bool,
) -> Tuple[bool, str, List[str]]:
    kernel32 = _get_win32_kernel32()
    mutex_name = f"Local\\DocForgePDF_IPC_Mutex_{port}"
    event_name = f"Local\\DocForgePDF_IPC_Ready_{port}"
    state_path = os.path.join(tempfile.gettempdir(), f"docforge_ipc_{port}.json")
    payload = {"action": action, "files": normalized_files}

    max_attempts = 20
    for _ in range(max_attempts):
        h_mutex = kernel32.CreateMutexW(None, False, mutex_name)
        last_err = ctypes.get_last_error()

        if not h_mutex:
            time.sleep(0.05)
            continue

        if last_err != _ERROR_ALREADY_EXISTS:
            # Este processo/thread é o MESTRE exclusivo desta rodada
            h_event = kernel32.CreateEventW(None, True, False, event_name)
            server_sock: Optional[socket.socket] = None
            try:
                if h_event:
                    kernel32.ResetEvent(h_event)
                _remove_file_silent(state_path)

                server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server_sock.bind(("127.0.0.1", 0))
                server_sock.listen(1024)
                actual_port = server_sock.getsockname()[1]

                _write_state_atomic(state_path, actual_port)
                if h_event:
                    kernel32.SetEvent(h_event)

                return _run_master_loop(
                    server_sock=server_sock,
                    initial_action=action,
                    initial_files=normalized_files,
                    debounce_seconds=debounce_seconds,
                )
            finally:
                if h_event:
                    kernel32.ResetEvent(h_event)
                _remove_file_silent(state_path)
                if server_sock is not None:
                    try:
                        server_sock.close()
                    except Exception:
                        pass
                if h_event:
                    kernel32.CloseHandle(h_event)
                kernel32.CloseHandle(h_mutex)
        else:
            # Já existe um Mestre ativo: fechar handle do mutex imediatamente para não retê-lo
            kernel32.CloseHandle(h_mutex)

            h_event = kernel32.CreateEventW(None, True, False, event_name)
            if h_event:
                kernel32.WaitForSingleObject(h_event, 2000)
                kernel32.CloseHandle(h_event)

            actual_port = _read_state_port(state_path, wait_seconds=0.3)
            if actual_port is not None and _send_to_master(actual_port, payload):
                if exit_on_client:
                    sys.exit(0)
                return False, action, []

            # Mestre pode ter encerrado o ciclo exatamente durante a transição
            time.sleep(0.05)

    return True, action, normalized_files


def _collect_posix(
    action: str,
    normalized_files: List[str],
    port: int,
    debounce_seconds: float,
    exit_on_client: bool,
) -> Tuple[bool, str, List[str]]:
    import fcntl

    state_path = os.path.join(tempfile.gettempdir(), f"docforge_ipc_{port}.json")
    lock_path = f"{state_path}.lock"
    payload = {"action": action, "files": normalized_files}

    max_attempts = 20
    for _ in range(max_attempts):
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        acquired = False
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except BlockingIOError:
            acquired = False

        if acquired:
            server_sock: Optional[socket.socket] = None
            try:
                _remove_file_silent(state_path)
                server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server_sock.bind(("127.0.0.1", 0))
                server_sock.listen(1024)
                actual_port = server_sock.getsockname()[1]
                _write_state_atomic(state_path, actual_port)

                return _run_master_loop(
                    server_sock=server_sock,
                    initial_action=action,
                    initial_files=normalized_files,
                    debounce_seconds=debounce_seconds,
                )
            finally:
                _remove_file_silent(state_path)
                if server_sock is not None:
                    try:
                        server_sock.close()
                    except Exception:
                        pass
                try:
                    fcntl.flock(lock_fd, fcntl.LOCK_UN)
                finally:
                    os.close(lock_fd)
        else:
            os.close(lock_fd)
            actual_port = _read_state_port(state_path, wait_seconds=0.5)
            if actual_port is not None and _send_to_master(actual_port, payload):
                if exit_on_client:
                    sys.exit(0)
                return False, action, []
            time.sleep(0.05)

    return True, action, normalized_files


def collect_files_via_ipc(
    action: str,
    incoming_files: List[str],
    port: int = DEFAULT_PORT,
    debounce_seconds: float = DEFAULT_DEBOUNCE,
    exit_on_client: bool = True,
) -> Tuple[bool, str, List[str]]:
    """
    Coordena múltiplas instâncias via eleição atômica de Mestre (Mutex/Lock) + socket TCP efêmero:
    1. Se incoming_files for vazio (abertura direta da GUI), retorna imediatamente como Mestre.
    2. Caso contrário, tenta adquirir o lock exclusivo da rodada IPC:
       - Mestre: abre socket em porta efêmera livre, anuncia a porta em %TEMP%, sinaliza o evento
         de prontidão e coleta conexões de clientes até expirar debounce_seconds sem novas chegadas.
       - Cliente: aguarda o evento do Mestre, lê a porta efêmera, envia {action, files}, aguarda ACK
         e encerra (sys.exit(0) se exit_on_client=True).

    Retorna:
      (is_master: bool, resolved_action: str, collected_files: List[str])
    """
    normalized_files: List[str] = [os.path.abspath(f) for f in incoming_files if f]

    if not normalized_files:
        return True, action, []

    if sys.platform == "win32":
        return _collect_win32(
            action=action,
            normalized_files=normalized_files,
            port=port,
            debounce_seconds=debounce_seconds,
            exit_on_client=exit_on_client,
        )
    return _collect_posix(
        action=action,
        normalized_files=normalized_files,
        port=port,
        debounce_seconds=debounce_seconds,
        exit_on_client=exit_on_client,
    )


def _run_master_loop(
    server_sock: socket.socket,
    initial_action: str,
    initial_files: List[str],
    debounce_seconds: float,
) -> Tuple[bool, str, List[str]]:
    """
    Executa o loop de escuta do Mestre até que transcorra o período de debounce
    sem nenhuma nova conexão.
    """
    collected: List[str] = list(initial_files)
    seen: set = set(initial_files)
    effective_action = initial_action

    server_sock.settimeout(debounce_seconds)
    while True:
        try:
            conn, _ = server_sock.accept()
        except socket.timeout:
            # O debounce expirou sem novas conexões: encerra a coleta!
            break
        except OSError:
            break

        try:
            conn.settimeout(1.0)
            data = _read_payload(conn)
            if data and isinstance(data, dict):
                client_files = data.get("files", [])
                client_action = data.get("action")
                if client_action and effective_action in (None, "", "merge"):
                    effective_action = client_action

                for f in client_files:
                    if f not in seen:
                        seen.add(f)
                        collected.append(f)

                _send_payload(conn, {"status": "ok", "count": len(collected)})
        except Exception as e:
            logger.warning(f"Erro ao processar cliente IPC: {e}")
        finally:
            try:
                conn.close()
            except Exception:
                pass

    return True, effective_action, collected
