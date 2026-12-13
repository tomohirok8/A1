"""ブラウザ用の画面を配信し、計算は Python で行うローカル Web サーバー（標準ライブラリのみ）。

    python3 -m furusato.web            # ブラウザが開く
    python3 -m furusato.web --port 8800 --no-browser
"""
from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from dataclasses import asdict, fields
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

from . import store
from .limit import calculate
from .models import MEDICAL_MODES, Inputs
from .params import MAX_YEAR, MIN_YEAR, PARAMS_BY_YEAR

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY = 64 * 1024
MAX_RATE_PCT = 10
MAX_AMOUNT = 10**11  # 1,000億円。桁あふれや入力ミスの防止

STATIC_DIR = Path(__file__).parent / "static"
# 配信するファイルは固定。パスをそのままファイル名に使わない
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}

DEFAULT_SALARY = 5_000_000  # index.html の初期値と同じ（ほかの項目は Inputs の初期値と同じ）
SAVE_LOCK = threading.Lock()

# エラーメッセージに出す項目名
FIELD_LABELS = {
    "year": "寄付する年",
    "salary": "給与収入",
    "social_insurance": "社会保険料",
    "spouse_salary": "配偶者の給与収入",
    "spouse_senior": "配偶者は70歳以上",
    "spouse_young_dependent": "配偶者に23歳未満の扶養親族がいる",
    "dependents_young": "扶養親族（0〜15歳）",
    "dependents_teen": "扶養親族（16〜18歳）",
    "dependents_specific": "扶養親族（19〜22歳）",
    "dependents_general": "扶養親族（23〜69歳）",
    "dependents_senior": "扶養親族（70歳以上）",
    "special_disabled_household": "特別障害者の有無",
    "medical_mode": "医療費控除の種類",
    "medical_paid": "医療費・医薬品の購入額",
    "medical_reimbursed": "補填される額",
    "health_checkup_done": "健康診断などの受診",
    "life_general_new": "一般生命保険料（2012年以後）",
    "life_general_old": "一般生命保険料（2011年以前）",
    "life_care": "介護医療保険料",
    "life_annuity_new": "個人年金保険料（2012年以後）",
    "life_annuity_old": "個人年金保険料（2011年以前）",
    "quake_premium": "地震保険料",
    "quake_old_long": "旧長期損害保険料",
    "loan_balance": "年末のローン残高",
    "loan_limit": "借入限度額",
    "loan_rate_pct": "控除率",
    "pref_rate_pct": "都道府県民税の税率",
    "city_rate_pct": "区市町村民税の税率",
    "res_social_insurance": "住民税の社会保険料控除",
    "res_life_deduction": "住民税の生命保険料控除",
    "res_quake_deduction": "住民税の地震保険料控除",
    "donated": "寄付済みの額",
}


def parse_inputs(data: Any) -> Inputs:
    """画面から届いた JSON を検証して Inputs にする。不正なら ValueError。"""
    if not isinstance(data, dict):
        raise ValueError("入力の形式が正しくありません。")
    known = {f.name: f for f in fields(Inputs)}
    unknown = set(data) - set(known)
    if unknown:
        raise ValueError(f"不明な項目があります: {', '.join(sorted(unknown))}")

    values: Dict[str, Any] = {}
    for name, value in data.items():
        kind = known[name].type
        label = FIELD_LABELS.get(name, name)
        if kind == "bool":
            if not isinstance(value, bool):
                raise ValueError(f"{label} の指定が正しくありません。")
        elif kind == "str":
            if value not in MEDICAL_MODES:
                raise ValueError(f"{label} の値が正しくありません。")
        elif kind == "float":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{label} は数値で入力してください。")
            if not 0 <= value <= MAX_RATE_PCT:
                raise ValueError(f"{label} は0〜{MAX_RATE_PCT}%の範囲で入力してください。")
        else:  # int または Optional[int]
            if value is None and kind.startswith("Optional"):
                pass
            elif isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{label} は整数で入力してください。")
            elif not 0 <= value <= MAX_AMOUNT:
                raise ValueError(f"{label} は0以上で入力してください。")
        values[name] = value

    for required in ("year", "salary"):
        if required not in values:
            raise ValueError(f"{FIELD_LABELS[required]} は必須です。")
    if not MIN_YEAR <= values["year"] <= MAX_YEAR:
        raise ValueError(f"年は{MIN_YEAR}〜{MAX_YEAR}の範囲で入力してください。")
    return Inputs(**values)


def needs_confirmation(saved: Dict[str, Any], new: Inputs) -> bool:
    """保存済みの値が初期値でも今回と同じ値でもなければ、上書きの確認が必要。"""
    try:
        old = parse_inputs(saved["inputs"])
    except ValueError:
        return True
    return old not in (new, Inputs(year=new.year, salary=DEFAULT_SALARY))


def saved_data(path: Path) -> Dict[str, Any]:
    """画面の初期表示に使う、選べる年と保存済みデータ。"""
    payload: Dict[str, Any] = {"saved": {}, "min_year": MIN_YEAR, "max_year": MAX_YEAR}
    try:
        payload["saved"] = {
            year: {"saved_at": entry.get("saved_at"), "inputs": entry["inputs"]}
            for year, entry in store.load(path).items()
        }
    except store.StoreError as e:
        payload["error"] = str(e)
    saved_years = {int(y) for y in payload["saved"]}
    payload["years"] = sorted(saved_years | set(PARAMS_BY_YEAR), reverse=True)
    payload["default"] = max(saved_years or PARAMS_BY_YEAR)
    return payload


class Handler(BaseHTTPRequestHandler):
    server_version = "Furusato/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass  # アクセスログは出さない

    def _host_allowed(self) -> bool:
        # 別サイトから localhost を叩かれる（DNS リバインディング）のを防ぐ
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ALLOWED_HOSTS

    def _origin_allowed(self) -> bool:
        # 別サイトのページから保存データを書き換えられるのを防ぐ
        origin = self.headers.get("Origin")
        return origin is None or origin == f"http://{self.headers.get('Host')}"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_allowed():
            return self._send_json(403, {"error": "forbidden"})
        path = self.path.split("?", 1)[0]
        if path == "/api/data":
            return self._send_json(200, saved_data(self.server.data_path))
        if path in STATIC_FILES:
            name, content_type = STATIC_FILES[path]
            return self._send(200, (STATIC_DIR / name).read_bytes(), content_type)
        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_allowed() or not self._origin_allowed():
            return self._send_json(403, {"error": "forbidden"})
        if self.path not in ("/api/calculate", "/api/save"):
            return self._send_json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 < length <= MAX_BODY:
            return self._send_json(400, {"error": "リクエストの大きさが正しくありません。"})
        try:
            data = json.loads(self.rfile.read(length))
            overwrite = False
            if self.path == "/api/save":
                if not isinstance(data, dict):
                    raise ValueError("入力の形式が正しくありません。")
                overwrite = data.get("overwrite") is True
                data = data.get("inputs")
            inputs = parse_inputs(data)
        except (ValueError, UnicodeDecodeError) as e:  # json.JSONDecodeError は ValueError
            message = str(e) if not isinstance(e, json.JSONDecodeError) else "JSON の形式が正しくありません。"
            return self._send_json(400, {"error": message})
        if self.path == "/api/save":
            return self._save(inputs, overwrite)
        self._send_json(200, asdict(calculate(inputs)))

    def _save(self, inputs: Inputs, overwrite: bool) -> None:
        path = self.server.data_path
        entry = {
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "inputs": asdict(inputs),
            "result": asdict(calculate(inputs)),
        }
        try:
            with SAVE_LOCK:
                saved = store.load(path).get(str(inputs.year))
                if saved and not overwrite and needs_confirmation(saved, inputs):
                    return self._send_json(409, {"error": f"{inputs.year}年のデータは保存済みです。"})
                store.save_year(path, inputs.year, entry)
        except store.StoreError as e:
            return self._send_json(500, {"error": str(e)})
        self._send_json(200, {"saved_at": entry["saved_at"], "inputs": entry["inputs"]})


class Server(ThreadingHTTPServer):
    data_path: Path = store.DEFAULT_PATH


def make_server(port: int = DEFAULT_PORT, data_path: Path = store.DEFAULT_PATH) -> Server:
    """指定ポートが使用中なら空いているポートで起動する。"""
    try:
        server = Server((HOST, port), Handler)
    except OSError:
        server = Server((HOST, 0), Handler)
    server.data_path = data_path
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="ふるさと納税 控除上限額シミュレーター")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true", help="ブラウザを自動で開かない")
    parser.add_argument("--data", type=Path, default=store.DEFAULT_PATH, help="保存ファイルの場所")
    args = parser.parse_args()

    server = make_server(args.port, args.data)
    url = f"http://localhost:{server.server_address[1]}/"
    print(f"起動しました: {url}")
    print(f"保存ファイル: {args.data}")
    print("終了するには Ctrl+C を押すか、このウィンドウを閉じてください。")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
