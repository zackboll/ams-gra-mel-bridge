"""The final native fence changes global admission; run in a fresh process."""

import os
from pathlib import Path
import subprocess
import sys
import unittest


class ShutdownTests(unittest.TestCase):
    def test_shutdown(self):
        provider_dir = Path(os.environ["AMS_MEL_TEST_PROVIDER_DIR"])
        code = """
import sys
from ams_mel import ErrorKind, MelError, Session, shutdown
from ams_mel.common import shutdown as common_shutdown

def expect(kind, call):
    try:
        call()
    except MelError as reason:
        assert reason.kind is kind, reason
    else:
        raise AssertionError(f'expected {kind}')

assert common_shutdown is shutdown
expect(ErrorKind.INVALID_ARGUMENT, lambda: shutdown(-1))
with Session.open(sys.argv[1], 'shutdown', ''):
    expect(ErrorKind.TIMEOUT, lambda: shutdown(0))
    expect(ErrorKind.LIBRARY_LOAD_FAILED, lambda: Session.open(sys.argv[1], 'shutdown', ''))
shutdown(10_000)
shutdown(0)
"""
        result = subprocess.run(
            [sys.executable, "-W", "error", "-c", code, str(provider_dir / "libmock_ir_provider.so")],
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
