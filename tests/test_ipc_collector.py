import random
import socket
import threading
import time
import pytest
from docforge_pdf.core.ipc_collector import collect_files_via_ipc


def _get_free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_ipc_empty_files_returns_immediately():
    start = time.time()
    is_master, action, files = collect_files_via_ipc(
        action="merge",
        incoming_files=[],
        port=_get_free_port(),
        debounce_seconds=0.4,
    )
    elapsed = time.time() - start
    assert is_master is True
    assert action == "merge"
    assert files == []
    assert elapsed < 0.1  # Fast return without waiting debounce


def test_ipc_single_instance_master():
    port = _get_free_port()
    start = time.time()
    is_master, action, files = collect_files_via_ipc(
        action="merge",
        incoming_files=["/test/file1.pdf"],
        port=port,
        debounce_seconds=0.2,
    )
    elapsed = time.time() - start
    assert is_master is True
    assert action == "merge"
    assert len(files) == 1
    assert files[0].endswith("file1.pdf")
    assert elapsed >= 0.18  # Waited for debounce


def test_ipc_multi_instance_coordination():
    port = _get_free_port()
    master_result = {}

    def run_master():
        is_master, action, files = collect_files_via_ipc(
            action="merge",
            incoming_files=["/test/master_doc.pdf"],
            port=port,
            debounce_seconds=0.5,
        )
        master_result["is_master"] = is_master
        master_result["action"] = action
        master_result["files"] = files

    t = threading.Thread(target=run_master)
    t.start()

    # Give master a brief moment to acquire lock and signal ready
    time.sleep(0.1)

    # Client 1 connects and sends file2
    c1_is_master, _, c1_files = collect_files_via_ipc(
        action="merge",
        incoming_files=["/test/client1_doc.pdf"],
        port=port,
        exit_on_client=False,
    )
    assert c1_is_master is False
    assert c1_files == []

    # Client 2 connects and sends file3
    time.sleep(0.05)
    c2_is_master, _, c2_files = collect_files_via_ipc(
        action="fast-merge",
        incoming_files=["/test/client2_doc.pdf"],
        port=port,
        exit_on_client=False,
    )
    assert c2_is_master is False
    assert c2_files == []

    t.join(timeout=3.0)

    assert master_result["is_master"] is True
    collected = master_result["files"]
    assert len(collected) == 3
    assert any("master_doc.pdf" in f for f in collected)
    assert any("client1_doc.pdf" in f for f in collected)
    assert any("client2_doc.pdf" in f for f in collected)


def test_ipc_stress_25_concurrent_instances():
    port = _get_free_port()
    results = []
    lock = threading.Lock()

    def worker(idx: int):
        # Simula janelas de arranque escalonadas do Explorer (0 a ~250ms)
        time.sleep((idx % 10) * 0.02 + random.uniform(0.0, 0.05))
        is_master, action, files = collect_files_via_ipc(
            action="merge",
            incoming_files=[f"/stress/Documento_{idx + 1:04d}.pdf"],
            port=port,
            debounce_seconds=0.6,
            exit_on_client=False,
        )
        with lock:
            results.append((idx, is_master, action, files))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(25)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10.0)

    assert len(results) == 25
    masters = [r for r in results if r[1] is True]
    clients = [r for r in results if r[1] is False]

    assert len(masters) == 1
    assert len(clients) == 24

    collected_files = masters[0][3]
    assert len(collected_files) == 25
    for i in range(1, 26):
        expected = f"Documento_{i:04d}.pdf"
        assert any(expected in path for path in collected_files)


def test_ipc_consecutive_batches_no_time_wait():
    port = _get_free_port()

    for batch_idx in range(1, 3):
        results = []
        lock = threading.Lock()

        def worker(idx: int, b_idx: int = batch_idx):
            time.sleep(idx * 0.02)
            is_master, action, files = collect_files_via_ipc(
                action="merge",
                incoming_files=[f"/batch{b_idx}/Doc_{idx + 1:04d}.pdf"],
                port=port,
                debounce_seconds=0.3,
                exit_on_client=False,
            )
            with lock:
                results.append((is_master, action, files))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5.0)

        masters = [r for r in results if r[0] is True]
        assert len(masters) == 1
        assert len(masters[0][2]) == 5
