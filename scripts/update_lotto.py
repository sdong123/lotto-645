#!/usr/bin/env python3
"""로또 6/45 GitHub Pages 데이터(data.js) 자동 갱신 스크립트.

- Python 표준 라이브러리만 사용합니다 (별도 설치 필요 없음).
- 동행복권 공식 JSON API에서 최신 회차를 받아와, data.js에 없는 회차만
  기존 형식(`window.LOTTO_DATA = [...];`, 최신 회차가 맨 앞인 내림차순)에
  맞춰 병합합니다.
- 이미 최신이면 파일을 건드리지 않습니다 (멱등).
- 사용 예:
    python scripts/update_lotto.py            # 갱신 (data.js 저장)
    python scripts/update_lotto.py --dry-run  # 조회만, 파일은 쓰지 않음
    python scripts/update_lotto.py --data ../data.js
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_LATEST = "https://www.dhlottery.co.kr/lt645/selectPstLt645Info.do"
API_ROUND = (
    "https://www.dhlottery.co.kr/lt645/selectPstLt645InfoNew.do"
    "?srchDir=center&srchLtEpsd={round_no}"
)
REFERER = "https://www.dhlottery.co.kr/lt645/result"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

PREFIX = "window.LOTTO_DATA = "
DATA_FILE = Path(__file__).resolve().parent.parent / "data.js"
REQUEST_TIMEOUT = 25
MAX_ATTEMPTS = 3


class UpdateError(Exception):
    """사람에게 그대로 보여 줄 수 있는 오류."""


def log(msg: str) -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def fetch_json(url: str, *, timeout: int = REQUEST_TIMEOUT, attempts: int = MAX_ATTEMPTS) -> dict:
    """JSON API 호출. 대기/차단 HTML 페이지가 오면 JSON이 아니므로 실패로 처리한다."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Referer": REFERER,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "ko-KR,ko;q=0.9",
            "Cache-Control": "no-cache",
        },
        method="GET",
    )
    last_err: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                raw = resp.read()
            if status != 200:
                raise UpdateError(f"HTTP {status} 응답 ({url})")
            if ctype != "application/json":
                snippet = raw[:200].decode("utf-8", "replace").replace("\n", " ").strip()
                raise UpdateError(
                    "JSON이 아닌 응답을 받았습니다 "
                    f"(Content-Type: {ctype or '없음'}). 동행복권 대기/차단 페이지일 수 있습니다. "
                    f"응답 앞부분: {snippet!r}"
                )
            try:
                return json.loads(raw.decode("utf-8-sig"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise UpdateError(f"JSON 해석 실패: {exc}") from exc
        except UpdateError as exc:
            last_err = exc
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = UpdateError(f"요청 실패: {exc} ({url})")
        if attempt < attempts:
            wait = 2 ** (attempt - 1)
            warn(f"[재시도 {attempt}/{attempts - 1}] {last_err} → {wait}초 후 다시 시도")
            time.sleep(wait)
    assert last_err is not None
    raise last_err


# ---------------------------------------------------------------------------
# API → data.js 레코드 변환
# ---------------------------------------------------------------------------
def _int(item: dict, key: str, *, default: int | None = None) -> int:
    value = item.get(key, default)
    if value is None or value == "":
        if default is None:
            raise UpdateError(f"응답에 '{key}' 값이 없습니다 (회차 {item.get('ltEpsd')})")
        return default
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise UpdateError(f"'{key}' 값을 숫자로 바꿀 수 없습니다: {value!r}") from exc


def to_record(item: dict) -> dict:
    """API 항목 하나를 data.js 항목 형식으로 변환한다."""
    if not isinstance(item, dict):
        raise UpdateError(f"예상하지 못한 API 항목: {item!r}")
    n = _int(item, "ltEpsd")
    ymd = str(item.get("ltRflYmd") or "").strip()
    if re.fullmatch(r"\d{8}", ymd):
        date = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}"
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", ymd):
        date = ymd
    else:
        raise UpdateError(f"{n}회 추첨일 형식을 알 수 없습니다: {ymd!r}")

    nums = sorted(_int(item, f"tm{i}WnNo") for i in range(1, 7))
    bonus = _int(item, "bnsWnNo")
    if len(set(nums)) != 6 or any(not (1 <= x <= 45) for x in nums):
        raise UpdateError(f"{n}회 당첨번호가 올바르지 않습니다: {nums}")
    if not (1 <= bonus <= 45) or bonus in nums:
        raise UpdateError(f"{n}회 보너스 번호가 올바르지 않습니다: {bonus}")

    return {
        "n": n,
        "d": date,
        "nums": nums,
        "b": bonus,
        "w1c": _int(item, "rnk1WnNope", default=0),
        "w1a": _int(item, "rnk1WnAmt", default=0),
        "w2c": _int(item, "rnk2WnNope", default=0),
        "w2a": _int(item, "rnk2WnAmt", default=0),
        "w3c": _int(item, "rnk3WnNope", default=0),
        "w3a": _int(item, "rnk3WnAmt", default=0),
        "auto": _int(item, "winType1", default=0),
        "man": _int(item, "winType2", default=0),
        "semi": _int(item, "winType3", default=0),
        "tot": _int(item, "wholEpsdSumNtslAmt", default=0),
    }


def _list_of(payload: dict) -> list:
    data = payload.get("data") if isinstance(payload, dict) else None
    items = data.get("list") if isinstance(data, dict) else None
    return items if isinstance(items, list) else []


def fetch_latest() -> dict:
    payload = fetch_json(API_LATEST)
    items = [it for it in _list_of(payload) if isinstance(it, dict) and it.get("ltEpsd")]
    if not items:
        raise UpdateError("최신 회차 API 응답에 회차 데이터가 없습니다.")
    newest = max(items, key=lambda it: _int(it, "ltEpsd"))
    return to_record(newest)


def fetch_round(round_no: int) -> dict:
    payload = fetch_json(API_ROUND.format(round_no=round_no))
    for it in _list_of(payload):
        if isinstance(it, dict) and str(it.get("ltEpsd")) == str(round_no):
            return to_record(it)
    raise UpdateError(f"{round_no}회 데이터를 API 응답에서 찾지 못했습니다.")


# ---------------------------------------------------------------------------
# data.js 읽기 / 쓰기
# ---------------------------------------------------------------------------
def load_data(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise UpdateError(f"data.js를 읽을 수 없습니다: {exc}") from exc
    match = re.match(r"\s*window\.LOTTO_DATA\s*=\s*(.*?);?\s*$", text, re.S)
    if not match:
        raise UpdateError("data.js에서 `window.LOTTO_DATA = [...]` 형식을 찾지 못했습니다.")
    try:
        records = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise UpdateError(f"data.js의 JSON을 해석할 수 없습니다: {exc}") from exc
    if not isinstance(records, list) or not records:
        raise UpdateError("data.js의 LOTTO_DATA가 비어 있거나 배열이 아닙니다.")
    for rec in records:
        if not isinstance(rec, dict) or not isinstance(rec.get("n"), int):
            raise UpdateError(f"data.js 항목 형식이 올바르지 않습니다: {rec!r}")
    return records


def serialize(records: list[dict]) -> str:
    """기존 data.js와 같은 한 줄짜리 압축 JSON 형식으로 직렬화한다."""
    ordered = sorted(records, key=lambda r: -int(r["n"]))
    return PREFIX + json.dumps(ordered, separators=(",", ":"), ensure_ascii=False) + ";\n"


def save_data(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def describe(rec: dict) -> str:
    nums = " ".join(f"{n:2d}" for n in rec["nums"])
    return (
        f"{rec['n']}회 {rec['d']} · [{nums}] + {rec['b']:2d} · "
        f"1등 {rec['w1c']}명 / {rec['w1a']:,}원"
    )


# ---------------------------------------------------------------------------
def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="동행복권 6/45 최신 회차를 받아 data.js를 갱신합니다."
    )
    parser.add_argument(
        "--data",
        default=str(DATA_FILE),
        help="data.js 경로 (기본: 이 스크립트의 상위 폴더/data.js)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="API 조회와 변환만 하고 data.js는 쓰지 않습니다.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.7,
        help="빠진 회차를 연속 조회할 때의 간격(초). 기본 0.7",
    )
    args = parser.parse_args(argv)

    path = Path(args.data).resolve()
    records = load_data(path)
    stored_max = max(int(r["n"]) for r in records)

    latest = fetch_latest()
    log(f"저장된 최신 회차: {stored_max}회 / 동행복권 최신 회차: {latest['n']}회")

    if latest["n"] <= stored_max:
        log("이미 최신 회차까지 반영되어 있습니다. 변경 없음.")
        return 0

    by_n: dict[int, dict] = {int(r["n"]): r for r in records}
    added: list[dict] = []
    fetched_via_round_api = 0
    for n in range(stored_max + 1, latest["n"] + 1):
        if n in by_n:
            continue
        if n == latest["n"]:
            rec = latest  # 최신 회차 API에서 이미 받은 데이터
        else:
            if fetched_via_round_api > 0 and args.delay > 0:
                time.sleep(args.delay)
            rec = fetch_round(n)
            fetched_via_round_api += 1
        if rec["n"] != n:
            raise UpdateError(f"{n}회를 조회했는데 다른 회차({rec['n']})가 돌아왔습니다.")
        by_n[n] = rec
        added.append(rec)

    if not added:
        log("새로 추가할 회차가 없습니다. 변경 없음.")
        return 0

    for rec in sorted(added, key=lambda r: r["n"]):
        log(f"+ {describe(rec)}")

    new_text = serialize(list(by_n.values()))
    new_max = max(by_n)
    new_min = min(by_n)
    log(f"새 회차 {len(added)}개 병합 → 총 {len(by_n)}회 ({new_min}~{new_max}회)")

    if args.dry_run:
        log("[dry-run] data.js를 쓰지 않았습니다.")
        return 0

    save_data(path, new_text)
    log(f"저장 완료: {path}")
    return 0


def main() -> int:
    try:
        return run()
    except UpdateError as exc:
        warn(f"[오류] {exc}")
        return 1
    except KeyboardInterrupt:
        warn("[중단] 사용자에 의해 중단되었습니다.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
