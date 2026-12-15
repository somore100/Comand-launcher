"""The built-in self-test runs from source without windows and leaves the real home folder alone."""
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cmdvault import selftest


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("crontab"), reason="needs Linux with crontab")
def test_selftest_passes_without_windows():
    code, text = selftest.run_in_sandbox(["--no-windows"])
    assert code == 0 and "0 failed" in text, text
