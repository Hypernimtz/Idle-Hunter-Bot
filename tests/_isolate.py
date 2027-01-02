"""
Import this before `app`: it moves the test process into its own empty folder.

The bot reads and writes config.json, lottery.json, runtime_state.json, admin_actions.log and token.env
relative to the current folder, so without this a test run overwrites the files in the checkout, leaks
state into the next test file and picks up real secrets. The database moves into the folder too, so two
runs at once (two checkouts, or parallel files) can't delete each other's. No test may use the network.
"""
import atexit
import os
import shutil
import socket
import sys
import tempfile
import time

_home = os.getcwd()
_dir = tempfile.mkdtemp(prefix="ih_test_")
os.chdir(_dir)
os.environ["SQLITE_PATH"] = os.path.join(_dir, "test.db")
os.environ["BACKUP_DIR"] = os.path.join(_dir, "backups")


@atexit.register
def _cleanup():
    os.chdir(_home)
    shutil.rmtree(_dir, ignore_errors=True)


_real_getaddrinfo = socket.getaddrinfo


def _local_only(host, *args, **kwargs):
    if host in (None, "", "localhost", "127.0.0.1", "::1"):
        return _real_getaddrinfo(host, *args, **kwargs)
    print(f"  network blocked: {host}", flush=True)
    raise socket.gaierror(socket.EAI_NONAME, f"tests may not use the network ({host})")


socket.getaddrinfo = _local_only


# A letter that is in the mailboxes on the day the tests run (the New Year mail) must not change what they see. A test of a
# letter asks with its own clock.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import event_data as _ED  # noqa: E402
_real_letter_now = _ED.letter_now
_ED.letter_now = lambda ts: None if abs(ts - time.time()) < 60 else _real_letter_now(ts)
