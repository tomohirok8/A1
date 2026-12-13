import json
import threading
import urllib.error
import urllib.request

import pytest

from furusato import store
from furusato.models import Inputs
from furusato.web import DEFAULT_SALARY, STATIC_DIR, make_server, parse_inputs


@pytest.fixture
def data_path(tmp_path):
    return tmp_path / "data" / "furusato.json"


@pytest.fixture
def base_url(data_path):
    server = make_server(0, data_path)  # 実際の保存ファイルには触れない
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def request(url, data=None, headers=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_serves_page_and_assets(base_url):
    status, body = request(base_url + "/")
    assert status == 200 and "ふるさと納税".encode() in body
    assert request(base_url + "/app.js")[0] == 200
    assert request(base_url + "/style.css")[0] == 200


def test_unknown_paths_are_404(base_url):
    assert request(base_url + "/web.py")[0] == 404
    assert request(base_url + "/../params.py")[0] == 404


def test_years(base_url):
    status, body = request(base_url + "/api/data")
    data = json.loads(body)
    assert status == 200 and data["default"] == 2026 and 2025 in data["years"]


def test_calculate_13m(base_url):
    payload = {"year": 2026, "salary": 13_000_000, "spouse_salary": 0, "dependents_young": 1}
    status, body = request(base_url + "/api/calculate", payload)
    result = json.loads(body)
    assert status == 200
    assert result["donation_limit"] == 257_423
    assert result["marginal_rate_pct"] == 23


def test_calculate_rejects_bad_input(base_url):
    status, body = request(base_url + "/api/calculate", {"year": 2026, "salary": -1})
    assert status == 400 and "error" in json.loads(body)
    assert request(base_url + "/api/calculate", {"year": 1999, "salary": 1})[0] == 400


def test_rejects_foreign_host(base_url):
    assert request(base_url + "/", headers={"Host": "evil.example"})[0] == 403


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"salary": 1},
        {"year": 2026, "salary": "500万"},
        {"year": 2026, "salary": 1.5},
        {"year": 2026, "salary": True},
        {"year": 2026, "salary": 1, "spouse_senior": 1},
        {"year": 2026, "salary": 1, "medical_mode": "other"},
        {"year": 2026, "salary": 1, "unknown": 0},
        {"year": 2026, "salary": None},
    ],
)
def test_parse_inputs_rejects(data):
    with pytest.raises(ValueError):
        parse_inputs(data)


def test_parse_inputs_accepts_optional_none():
    inp = parse_inputs({"year": 2026, "salary": 5_000_000, "spouse_salary": None, "social_insurance": None})
    assert inp.spouse_salary is None and inp.social_insurance is None


def test_error_messages_use_japanese_labels():
    with pytest.raises(ValueError, match="給与収入"):
        parse_inputs({"year": 2026, "salary": -1})


def test_every_input_field_has_a_label():
    from dataclasses import fields

    from furusato.models import Inputs
    from furusato.web import FIELD_LABELS

    assert set(FIELD_LABELS) == {f.name for f in fields(Inputs)}


def test_loan_rate_is_entered_in_percent():
    base = {"year": 2026, "salary": 5_000_000, "loan_balance": 30_000_000, "loan_limit": 30_000_000}
    assert parse_inputs({**base, "loan_rate_pct": 0.7}).loan_rate_pct == 0.7
    for bad in (-0.1, 11, "0.7", True):
        with pytest.raises(ValueError, match="控除率"):
            parse_inputs({**base, "loan_rate_pct": bad})


def test_new_fields_are_accepted_and_validated():
    base = {"year": 2026, "salary": 5_000_000}
    inp = parse_inputs({**base, "pref_rate_pct": 4.025, "city_rate_pct": 6, "res_life_deduction": 50_000})
    assert inp.pref_rate_pct == 4.025 and inp.res_life_deduction == 50_000 and inp.res_social_insurance is None
    with pytest.raises(ValueError, match="都道府県民税の税率"):
        parse_inputs({**base, "pref_rate_pct": -1})
    with pytest.raises(ValueError, match="住民税の生命保険料控除"):
        parse_inputs({**base, "res_life_deduction": -5})


def test_donated_is_validated():
    base = {"year": 2026, "salary": 5_000_000}
    assert parse_inputs({**base, "donated": 30_000}).donated == 30_000
    with pytest.raises(ValueError, match="寄付済みの額"):
        parse_inputs({**base, "donated": -1})


def save(base_url, inputs, **extra):
    status, body = request(base_url + "/api/save", {"inputs": inputs, **extra})
    return status, json.loads(body)


def test_save_keeps_each_year_in_one_file(base_url, data_path):
    assert save(base_url, {"year": 2026, "salary": 6_000_000})[0] == 200
    assert save(base_url, {"year": 2027, "salary": 7_000_000})[0] == 200
    years = store.load(data_path)
    assert {y: e["inputs"]["salary"] for y, e in years.items()} == {"2026": 6_000_000, "2027": 7_000_000}
    assert years["2026"]["result"]["donation_limit"] > 0
    assert [p.name for p in data_path.parent.iterdir()] == ["furusato.json"]
    data = json.loads(request(base_url + "/api/data")[1])
    assert data["years"] == [2027, 2026, 2025] and data["default"] == 2027


def test_save_asks_before_overwriting_non_default_values(base_url, data_path):
    first = {"year": 2026, "salary": 6_000_000}
    second = {"year": 2026, "salary": 7_000_000}
    save(base_url, first)
    assert save(base_url, first)[0] == 200  # 同じ値なら確認しない
    status, body = save(base_url, second)
    assert status == 409 and "2026年" in body["error"]
    assert store.load(data_path)["2026"]["inputs"]["salary"] == 6_000_000
    assert save(base_url, second, overwrite=True)[0] == 200
    assert store.load(data_path)["2026"]["inputs"]["salary"] == 7_000_000


def test_save_over_default_values_needs_no_confirmation(base_url):
    assert save(base_url, {"year": 2026, "salary": DEFAULT_SALARY})[0] == 200
    assert save(base_url, {"year": 2026, "salary": 7_000_000})[0] == 200


def test_default_salary_matches_the_page():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert f'name="salary" value="{DEFAULT_SALARY}"' in html
    assert Inputs(year=2026, salary=DEFAULT_SALARY).pref_rate_pct == 4


def test_broken_file_is_reported_and_not_overwritten(base_url, data_path):
    data_path.parent.mkdir()
    data_path.write_text("{oops", encoding="utf-8")
    assert "error" in json.loads(request(base_url + "/api/data")[1])
    assert save(base_url, {"year": 2026, "salary": 1})[0] == 500
    assert data_path.read_text(encoding="utf-8") == "{oops"


def test_save_rejects_bad_input_and_foreign_origin(base_url, data_path):
    assert save(base_url, {"year": 2026, "salary": -1})[0] == 400
    assert save(base_url, {"year": 1999, "salary": 1})[0] == 400
    payload = {"inputs": {"year": 2026, "salary": 1}}
    assert request(base_url + "/api/save", payload, {"Origin": "http://evil.example"})[0] == 403
    assert not data_path.exists()
