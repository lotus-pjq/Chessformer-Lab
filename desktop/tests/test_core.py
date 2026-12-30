import math
import unittest

import chess

from backend.benchmark import config as bench
from backend.elo import ci, elo, rank
from backend.engine_manager import info_line, parameters
from backend.game_manager import START, parse_pgn, position, view
from backend.tournament import config, openings


class Rules(unittest.TestCase):
    def test_promote(self):
        f = "7k/2P5/8/8/8/8/8/K7 w - - 0 1"
        self.assertEqual(
            sum(u.startswith("c7c8") for u in view({"fen": f})["legal"]), 4
        )
        self.assertTrue(view(dict(fen=f, moves=["c7c8n"]))["reason"])

    def test_en_passant(self):
        moves = "e2e4 a7a6 e4e5 d7d5 e5d6".split()
        self.assertIsNone(
            chess.Board(view(dict(moves=moves))["fen"]).piece_at(chess.D5)
        )

    def test_castle_replay(self):
        moves = "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 e1g1".split()
        r = view(dict(moves=moves, cursor=6))
        self.assertIn("e1g1", r["legal"])
        self.assertEqual(parse_pgn(r["pgn"])[0]["moves"], moves)
        self.assertEqual(view(dict(moves=moves, cursor=0))["fen"], START)

    def test_repetition(self):
        r = view(dict(moves="g1f3 g8f6 f3g1 f6g8".split() * 2))
        self.assertIn("重复", r["reason"])

    def test_recorded_result_follows_only_original_pgn(self):
        source = (
            '[White "A_t1"]\n[Black "B_bt4"]\n[Result "0-1"]\n'
            '[Termination "time forfeit"]\n\n1. e4 e5 0-1\n'
        )
        g = parse_pgn(source)[0]
        replay = view({**g, "cursor": 1, "White": "human"})
        self.assertIn('[White "A_t1"]', replay["pgn"])
        self.assertIn('[Termination "time forfeit"]', replay["pgn"])
        self.assertIn('[Result "0-1"]', replay["pgn"])
        for moves in [["e2e4"], ["e2e4", "c7c5"]]:
            changed = view({**g, "moves": moves, "White": "human"})["pgn"]
            self.assertIn('[White "human"]', changed)
            self.assertIn('[Result "*"]', changed)
            self.assertNotIn("time forfeit", changed)

    def test_ending(self):
        self.assertEqual(
            view(dict(moves="f2f3 e7e5 g2g4 d8h4".split()))["result"], "0-1"
        )
        self.assertEqual(
            view(dict(fen="7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"))["reason"], "逼和"
        )
        self.assertRaises(ValueError, view, dict(moves=["e2e5"]))
        self.assertRaises(ValueError, position, "8/8/8/8/8/8/8/8 w - - 0 1")

    def test_analysis_black(self):
        b = chess.Board()
        b.push_san("e4")
        i = info_line(
            "info depth 13 score cp 54 wdl 700 200 100 nodes 50 pv c7c5 g1f3", b
        )
        self.assertEqual(
            (i["cp"], i["wdl"], i["line"]), (-54, [100, 200, 700], "c5 Nf3")
        )
        self.assertEqual(info_line("info score mate 2", b)["mate"], -2)


class Research(unittest.TestCase):
    def test_elo(self):
        self.assertEqual(elo(0.5), 0)
        self.assertAlmostEqual(elo(10 / 11), 400)
        self.assertEqual(ci([("a", 1)])[1], math.inf)
        self.assertEqual(ci([("a", 0)])[0], -math.inf)
        self.assertGreater(ci([("x", 0), ("x", 1)])[1], ci([("x", 0), ("y", 1)])[1])

    def test_bt(self):
        r = rank(
            [
                dict(a=a, b=b, score=s, opening=str(i))
                for i, (a, b, s) in enumerate(
                    [("a", "b", 1), ("a", "b", 0.5), ("b", "c", 1), ("d", "e", 0)]
                )
            ],
            "b",
            1200,
        )
        self.assertEqual([x["id"] for x in r], list("abc"))
        self.assertEqual(r[1]["shifted"], 1200)
        self.assertTrue(r[0]["lo"] < r[0]["elo"] <= r[0]["hi"])

    def test_validation(self):
        self.assertRaises(ValueError, parameters, "sf", {}, dict(EvalFile="x"))
        self.assertRaises(ValueError, config, dict(games=3))
        self.assertRaises(ValueError, config, dict(budget=-1))
        self.assertRaises(ValueError, bench, dict(movetime=[], nodes=[]))
        b = openings(dict(book="classic.epd", seed=1))
        self.assertEqual(len(set(b)), 16)
        self.assertEqual(b, openings(dict(book="classic.epd", seed=1)))


if __name__ == "__main__":
    unittest.main()
