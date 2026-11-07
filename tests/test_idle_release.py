"""The MIDI ports are let go after a quiet spell, never in the middle of a tool call. No pedal needed."""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import server  # noqa: E402


class FakePort:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def plug():
    server.dev.inp, server.dev.out = FakePort(), FakePort()
    return server.dev.inp, server.dev.out


@server.friendly
def quick():
    return {"ok": True}


@server.friendly
def slow(seconds):
    time.sleep(seconds)
    return {"ok": server.dev.inp is not None}


# a finished call lets the ports go once the idle time passes
inp, out = plug()
assert quick() == {"ok": True}
server.dev.release_later(0.1)
time.sleep(0.3)
assert inp.closed and out.closed and server.dev.inp is None

# a new call before the idle time resets the countdown
inp, out = plug()
server.dev.release_later(0.2)
time.sleep(0.1)
server.dev.release_later(0.2)
time.sleep(0.15)
assert not inp.closed, "released before the new countdown ended"
time.sleep(0.2)
assert inp.closed

# a release that fires while a call is running waits for the call, which schedules its own
inp, out = plug()
server.dev.release_later(0.05)
result = {}
t = threading.Thread(target=lambda: result.update(slow(0.3)))
t.start()
time.sleep(0.02)
t.join()
assert result == {"ok": True}, "ports were closed in the middle of a call"
if server.dev._idle:
    server.dev._idle.cancel()
print("idle release: all checks passed")
