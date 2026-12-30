"""Bundle the standard monochrome vector set shipped by python-chess."""

from pathlib import Path

from chess.svg import PIECES

folder = Path(__file__).resolve().parents[1] / "frontend/public/pieces"
folder.mkdir(parents=True, exist_ok=True)
for symbol, g in PIECES.items():
    name = ("w" if symbol.isupper() else "b") + symbol.upper()
    (folder / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45">{g}</svg>',
        encoding="utf8",
    )
