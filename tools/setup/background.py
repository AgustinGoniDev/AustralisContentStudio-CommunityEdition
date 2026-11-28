"""
Procesos en segundo plano que sobreviven al comando que los lanzó: el login de
GitHub (`github.py login`) y el servidor del panel (`panel.py`).

Claude corre cada comando y espera a que termine. Un proceso que tiene que
seguir vivo después (gh esperando que la persona confirme en el navegador, el
panel atendiendo) se lanza desprendido: en macOS y Linux en una sesión propia,
que se termina entera; en Windows como proceso independiente, que se termina
por su número. Sin shell, sin taskkill.
"""

from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path
from typing import Any


def spawn_detached(command: list[str], log: Path, cwd: Path, env: dict[str, str] | None = None) -> int:
    """Lanza `command` desprendido, con la salida en `log`. Devuelve el pid."""
    log.parent.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, Any] = {'stdin': subprocess.DEVNULL, 'cwd': str(cwd), 'env': env}
    if os.name == 'nt':
        kwargs['creationflags'] = (getattr(subprocess, 'DETACHED_PROCESS', 0)
                                   | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
                                   | getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    else:
        kwargs['start_new_session'] = True
    with log.open('w', encoding='utf-8') as handle:
        process = subprocess.Popen(command, stdout=handle, stderr=subprocess.STDOUT, **kwargs)
    return process.pid


def alive(pid: int) -> bool:
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            exit_code = wintypes.DWORD()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            return bool(ok) and exit_code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        # Si es un hijo de este proceso que ya terminó, waitpid lo recoge (si no, seguiría
        # contando como vivo hasta que este proceso termine).
        finished, _ = os.waitpid(pid, os.WNOHANG)
        if finished == pid:
            return False
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def terminate(pid: int) -> None:
    """Termina el proceso; en macOS y Linux, su sesión entera (lo que haya lanzado)."""
    if os.name == 'nt':
        import ctypes

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        handle = kernel32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
        if handle:
            kernel32.TerminateProcess(handle, 1)
            kernel32.CloseHandle(handle)
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def read_pid(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding='utf-8').strip())
    except (OSError, ValueError):
        return None
