"""Entry point — launch the SNMP Network Supervisor GUI."""

import os
import sys


def _bootstrap():
    """
    Set Tcl/Tk environment variables and re-exec if LD_LIBRARY_PATH needs updating.
    Must run before any tkinter import.
    """
    home      = os.path.expanduser("~")
    local_lib = os.path.join(home, ".local", "lib")
    tcl_dir   = os.path.join(home, ".local", "share", "tcltk", "tcl8.6")
    tk_dir    = os.path.join(home, ".local", "share", "tcltk", "tk8.6")

    changed = False

    if os.path.isdir(tcl_dir) and not os.environ.get("TCL_LIBRARY"):
        os.environ["TCL_LIBRARY"] = tcl_dir
        changed = True

    if os.path.isdir(tk_dir) and not os.environ.get("TK_LIBRARY"):
        os.environ["TK_LIBRARY"] = tk_dir
        changed = True

    # LD_LIBRARY_PATH must be set before the process starts (dynamic linker),
    # so we re-exec the process when it is missing.
    ld = os.environ.get("LD_LIBRARY_PATH", "")
    if os.path.isdir(local_lib) and local_lib not in ld:
        os.environ["LD_LIBRARY_PATH"] = f"{local_lib}:{ld}"
        os.execv(sys.executable, [sys.executable] + sys.argv)

    # If LD_LIBRARY_PATH was already correct but Tcl/Tk vars were just added,
    # a re-exec is still needed so _tkinter picks up TK_LIBRARY.
    if changed and os.environ.get("_SNMP_BOOTSTRAPPED") != "1":
        os.environ["_SNMP_BOOTSTRAPPED"] = "1"
        os.execv(sys.executable, [sys.executable] + sys.argv)


_bootstrap()

try:
    from gui.app import App
except ModuleNotFoundError as exc:
    if "tkinter" in str(exc):
        sys.exit(
            "tkinter is not installed.\n"
            "On Ubuntu/Debian:  sudo apt install python3-tk\n"
            f"Detail: {exc}"
        )
    raise


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
