import hashlib
import io

import chess
import chess.pgn

from .common import int_range

START = chess.STARTING_FEN
PGN_TAGS = ("Event", "Site", "Date", "Round", "White", "Black", "Result", "Termination")


def mainline_id(fen, moves):
    """Tie an imported result to the original line, independent of the replay cursor."""
    return hashlib.sha256("\n".join([fen, *moves]).encode()).hexdigest()


def position(fen):
    if not isinstance(fen, str) or len(fen) > 150:
        raise ValueError("FEN 格式错误")
    b = chess.Board(fen)
    if not b.is_valid():
        raise ValueError("非法局面，请核对双方王、兵和行棋方")
    return b


def parse_pgn(text):
    if not isinstance(text, str) or len(text) > 2000000:
        raise ValueError("单份棋谱需在 2 MB 以内")
    stream = io.StringIO(text)
    games = []
    while len(games) < 1000:
        g = chess.pgn.read_game(stream)
        if g is None:
            break
        if g.errors or g.board().chess960 or type(g.board()) is not chess.Board:
            raise ValueError("棋谱有错误或不是标准国际象棋")
        fen = g.board().fen()
        moves = [m.uci() for m in g.mainline_moves()]
        games.append(
            dict(
                fen=fen,
                moves=moves,
                imported={
                    "id": mainline_id(fen, moves),
                    "tags": {k: g.headers[k] for k in PGN_TAGS if k in g.headers},
                },
                title=f"{g.headers.get('White', '?')} – {g.headers.get('Black', '?')} · {g.headers.get('Result', '*')}",
            )
        )
    if not games:
        raise ValueError("未读取到 PGN")
    return games


def replay(data, full=False):
    b = position(data.get("fen", START))
    moves = data.get("moves", [])
    if not isinstance(moves, list) or len(moves) > 2000:
        raise ValueError("走法列表无效")
    cut = int_range(data.get("cursor", len(moves)), 0, len(moves))
    steps = []
    for i, u in enumerate(moves if full else moves[:cut]):
        if not isinstance(u, str) or len(u) not in (4, 5):
            raise ValueError("走法格式错误")
        m = b.parse_uci(u)
        if not m or b.is_game_over():
            raise ValueError("走法不合法或局面已结束")
        steps.append(dict(uci=u, san=b.san(m), number=b.fullmove_number, white=b.turn))
        b.push(m)
    return b, steps


def view(data):
    b, steps = replay(data, True)
    total = len(steps)
    cursor = int(data.get("cursor", total))
    game = chess.pgn.Game.from_board(b)
    for tag in ("White", "Black"):
        label = (
            str(data.get(tag, tag))
            .replace("\n", " ")
            .replace("\r", " ")
            .replace('"', "'")
        )
        game.headers[tag] = label[:80]
    if b.is_repetition(3) or b.is_fifty_moves():
        game.headers["Result"] = "1/2-1/2"
    # A resignation or time forfeit cannot be inferred from board.outcome().
    # Discard recorded headers on a changed branch or truncated game.
    imported = data.get("imported")
    if isinstance(imported, dict) and imported.get("id") == mainline_id(
        b.root().fen(), [s["uci"] for s in steps]
    ):
        tags = imported.get("tags")
        if isinstance(tags, dict):
            for k in PGN_TAGS:
                value = tags.get(k)
                if not isinstance(value, str) or any(c in value for c in "\r\n"):
                    continue
                if k == "Result" and value not in ("1-0", "0-1", "1/2-1/2", "*"):
                    continue
                game.headers[k] = value.replace('"', "'")
    while len(b.move_stack) > cursor:
        b.pop()
    outcome = b.outcome()
    if not outcome and (b.is_repetition(3) or b.is_fifty_moves()):
        outcome = chess.Outcome(
            chess.Termination.THREEFOLD_REPETITION
            if b.is_repetition(3)
            else chess.Termination.FIFTY_MOVES,
            None,
        )
    reason = {
        "CHECKMATE": "将死",
        "STALEMATE": "逼和",
        "INSUFFICIENT_MATERIAL": "子力不足",
        "THREEFOLD_REPETITION": "三次重复（自动申和）",
        "FIVEFOLD_REPETITION": "五次重复",
        "FIFTY_MOVES": "五十回合（自动申和）",
        "SEVENTYFIVE_MOVES": "七十五回合",
    }
    return dict(
        fen=b.fen(),
        turn="w" if b.turn else "b",
        steps=steps,
        cursor=cursor,
        last=steps[cursor - 1]["uci"] if cursor else "",
        pgn=str(game) + "\n",
        legal=[m.uci() for m in b.legal_moves] if not outcome else [],
        check=chess.square_name(b.king(b.turn)) if b.is_check() else None,
        result=outcome.result() if outcome else None,
        reason=reason.get(outcome.termination.name) if outcome else None,
    )
