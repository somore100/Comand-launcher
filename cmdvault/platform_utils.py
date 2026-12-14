"""platform_utils -- Small checks for which operating system we are on."""
import platform


# Platform helpers
# ---------------------------------------------------------------------------
def is_windows():
    return platform.system() == "Windows"


def is_linux():
    return platform.system() == "Linux"


def is_mac():
    return platform.system() == "Darwin"


# ---------------------------------------------------------------------------
