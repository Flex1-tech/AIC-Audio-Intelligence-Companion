"""
utils/process_utils.py
----------------------
Réglages de charge machine : l'analyse audio doit laisser la main aux autres applications.
"""

import contextlib
import logging
import os
import sys
import threading

logger = logging.getLogger("AIC.process")

_BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def analysis_thread_count() -> int:
    """Nombre de threads de calcul : un quart des cœurs logiques, entre 1 et 4."""
    return min(4, max(1, (os.cpu_count() or 2) // 4))


@contextlib.contextmanager
def background_priority():
    """
    Abaisse la priorité processeur pendant un calcul long, puis la rétablit.

    Windows : la classe de priorité du processus, seule à couvrir aussi les threads d'ONNX et FFmpeg.
    Linux : le thread courant, dont héritent les threads et processus qu'il crée.
    macOS : sans effet (un processus ne peut pas y remonter sa priorité ensuite).
    """
    restore = []
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            kernel32.GetPriorityClass.argtypes = [wintypes.HANDLE]
            kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            process = kernel32.GetCurrentProcess()
            previous = kernel32.GetPriorityClass(process)
            if previous and kernel32.SetPriorityClass(process, _BELOW_NORMAL_PRIORITY_CLASS):
                restore.append(lambda: kernel32.SetPriorityClass(process, previous))

        elif sys.platform.startswith("linux"):
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
    except Exception as e:
        logger.warning(f"Priorité processeur inchangée : {e}")
    try:
        yield
    finally:
        for undo in restore:
            undo()
