from __future__ import annotations

import json
from pathlib import Path

from .models import GameState


def save_game(state: GameState, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state.to_dict(), indent=2), encoding="utf-8")


def load_game(path: Path) -> GameState:
    data = json.loads(path.read_text(encoding="utf-8"))
    return GameState.from_dict(data)
