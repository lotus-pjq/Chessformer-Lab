"""Opt-in tests. Only child processes created by this test are stopped."""

import os
import threading
import unittest

import chess
import psutil

from backend.common import LOGS
from backend.engine_manager import EngineManager


@unittest.skipUnless(os.environ.get("CF_ENGINE_TEST") == "1", "opt-in engines")
class Engines(unittest.TestCase):
    def test_unexpected_exit(self):
        with EngineManager("sf", log=LOGS / "test.log") as e:
            pid = e.p.pid
            e.p.kill()
            e.p.wait(5)
            with self.assertRaises(RuntimeError):
                e.search(chess.Board(), "nodes", 100)
        self.assertFalse(psutil.pid_exists(pid))

    def test_search_timeout(self):
        with EngineManager("sf", log=LOGS / "test.log") as e:
            pid = e.p.pid
            with self.assertRaises(TimeoutError):
                e.search(chess.Board(), "movetime", 5000, timeout=0.02)
        self.assertFalse(psutil.pid_exists(pid))

    def test_cuda_cancel_restart(self):
        with EngineManager("t1", {"preset": "controlled"}, log=LOGS / "test.log") as e:
            pid = e.p.pid
            stop = threading.Event()
            threading.Timer(0.25, stop.set).start()
            with self.assertRaises(InterruptedError):
                e.search(chess.Board(), "movetime", 4000, stop=stop)
            b = chess.Board()
            r = e.search(b, "nodes", 100, pv=3)
            self.assertEqual(r["actual"]["backend"], "cuda-fp16")
            self.assertIn(chess.Move.from_uci(r["best"]), b.legal_moves)
        self.assertFalse(psutil.pid_exists(pid))
