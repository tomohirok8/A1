"""入力値と結果の保存。1つの JSON ファイルに西暦年ごとのデータをまとめる。

    {"years": {"2026": {"saved_at": "...", "inputs": {...}, "result": {...}}}}
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict

# 実際の収入などが入るため、data/ は .gitignore で Git の対象外にしている
DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "furusato.json"


class StoreError(Exception):
    """保存ファイルを読み書きできない。"""


def load(path: Path) -> Dict[str, Dict[str, Any]]:
    """{"2026": {...}} の形で返す。ファイルがなければ空。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise StoreError(f"保存ファイルを読み込めません（{path}）。") from e
    years = data.get("years") if isinstance(data, dict) else None
    if not isinstance(years, dict) or not all(
        year.isdecimal() and isinstance(entry, dict) and isinstance(entry.get("inputs"), dict)
        for year, entry in years.items()
    ):
        raise StoreError(f"保存ファイルの形式が正しくありません（{path}）。")
    return years


def save_year(path: Path, year: int, entry: Dict[str, Any]) -> None:
    """指定した年だけを置き換える。書き込み途中で壊れないよう、別ファイルに書いてから差し替える。"""
    years = load(path)
    years[str(year)] = entry
    text = json.dumps({"years": dict(sorted(years.items()))}, ensure_ascii=False, indent=2)
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".furusato-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        os.replace(tmp, path)
    except OSError as e:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
        raise StoreError(f"保存ファイルに書き込めません（{path}）。") from e
