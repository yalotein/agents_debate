"""Signal and interpreter-exit clean-up for live debates."""

import atexit
import os
import signal
import threading
import weakref
from typing import Any

#: Live orchestrators, weakly held. The signal/atexit reaper stops their
#: provider subprocesses when the host process dies (review H-31/M-05).
_LIVE_ORCHESTRATORS: "weakref.WeakSet[Any]" = weakref.WeakSet()
_REAPERS_INSTALLED = False
_SHUTDOWN_CLEANUP_TIMEOUT_SECONDS = 2.0


def register(orchestrator: Any) -> None:
    """Let the reapers find this orchestrator while it lives."""
    _LIVE_ORCHESTRATORS.add(orchestrator)


def _cleanup_all_providers() -> None:
    """Stop provider subprocesses of every live orchestrator."""
    for orchestrator in list(_LIVE_ORCHESTRATORS):
        try:
            orchestrator.stop_all_providers()
        except Exception:
            pass


def _export_all_live_checkpoints() -> None:
    """Best-effort save of committed debate messages before process exit."""
    for orchestrator in list(_LIVE_ORCHESTRATORS):
        try:
            orchestrator.export_partial_checkpoint()
        except Exception:
            # A shutdown path must remain fail-safe and never mask the signal.
            pass


def _reap_providers(signum, frame) -> None:
    """Save committed debate state, stop providers, then die by the signal."""
    _bounded_shutdown_cleanup()
    # Restore the default disposition and re-raise so exit codes and
    # downstream supervisors (docker restart policies, systemd) still see
    # the real signal, not a clean exit.
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


def install_signal_reapers() -> None:
    """Kill debater CLI subprocesses on SIGINT/SIGTERM/interpreter exit.

    Entry points (cli.main, the GUI, the webhook server) call this once.
    Signal registration is skipped off the main thread (Streamlit scripts
    run in worker threads) and in interpreters without full signal
    support; the atexit hook still covers normal interpreter shutdown.
    """
    global _REAPERS_INSTALLED
    if not _REAPERS_INSTALLED:
        atexit.register(_reap_all_on_exit)
        _REAPERS_INSTALLED = True
    # Do not use the atexit flag as proof that signal handlers are still
    # installed: tests, embedders, and hosting frameworks may restore or
    # replace process handlers after an earlier call. Reconcile actual state
    # on every main-thread invocation; off-main calls safely fall through.
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            if signal.getsignal(sig) is not _reap_providers:
                signal.signal(sig, _reap_providers)
        except (ValueError, OSError):
            # Not the main thread / unsupported platform: atexit still runs.
            pass


def _reap_all_on_exit() -> None:
    _bounded_shutdown_cleanup()


def _bounded_shutdown_cleanup() -> None:
    """Best-effort export and cleanup without letting either block shutdown.

    Filesystem operations and provider implementations can stall indefinitely.
    Run them on a daemon thread and wait for a short shared deadline. The
    interpreter can then exit even if the worker is still blocked; the OS
    reclaims the process memory and remaining handles on process termination.
    """
    finished = threading.Event()

    def cleanup() -> None:
        try:
            _export_all_live_checkpoints()
            _cleanup_all_providers()
        finally:
            finished.set()

    try:
        worker = threading.Thread(
            target=cleanup,
            name="agents-debate-shutdown-cleanup",
            daemon=True,
        )
        worker.start()
        finished.wait(_SHUTDOWN_CLEANUP_TIMEOUT_SECONDS)
    except Exception:
        # Shutdown must preserve the original signal/exit status even if the
        # runtime cannot create a worker thread.
        pass
