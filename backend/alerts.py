"""지연·무정차 알림: 서울교통공사 지하철알림정보 API를 몇 분에 한 번만 부르고, 받은 결과를 메모리에 저장해 둡니다.
API는 지금 일어나는 일만이 아니라 지난 알림까지 최신순으로 돌려주므로, 서버가 그중 지금 볼 알림만 고릅니다."""
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import requests

ALERT_API_URL = "https://apis.data.go.kr/B553766/ntce/getNtceList"
REFRESH_SECONDS = 300            # 외부 API는 5분에 한 번만 부릅니다. (개발 계정 하루 한도 10,000번)
ROWS = 50                        # 최신 알림 50개만 받아 봅니다.
SHOW_HOURS = 6                   # 끝나는 시각이 없는 알림은 생긴 뒤(또는 시작 시각부터) 이 시간 동안만 보여 줍니다.
KST = timezone(timedelta(hours=9))

ENDED = re.compile(r"종료|정상\s*운행|재개|조치\s*완료|타결")       # 앞선 알림이 끝났다는 알림
NONSTOP = re.compile(r"무정차|운행\s*중단|운행\s*중지")
DELAY = re.compile(r"지연|장애|고장|정전|사고")

_lock = threading.Lock()
_cache = {"rows": [], "updated_at": None, "checked_at": None, "checked": None, "ok": False}
_names = {}                      # 역번호 → {"line", "name"} (DB stations 표에서 한 번 읽어 둠)


class AlertApiError(Exception):
    pass


def fetch_rows():
    """지하철알림정보 API에서 최신 알림을 받습니다. 연결 실패·오류 코드면 AlertApiError"""
    params = {"serviceKey": os.environ["PUBLIC_DATA_API_KEY"], "dataType": "JSON", "pageNo": 1, "numOfRows": ROWS}
    try:
        res = requests.get(ALERT_API_URL, params=params, timeout=10)
        data = json.loads(res.content)          # 바이트로 읽어야 한글이 깨지지 않습니다.
    except (requests.RequestException, ValueError) as e:
        raise AlertApiError(f"연결 실패: {type(e).__name__}")
    head = data.get("response", {}).get("header", {})
    if head.get("resultCode") != "00":
        raise AlertApiError(f"API 오류: {head or '응답 모양이 다름'}")
    items = (data["response"].get("body") or {}).get("items")     # 알림이 없으면 빈 글자로 올 수 있습니다.
    rows = (items.get("item") or []) if isinstance(items, dict) else []
    return rows if isinstance(rows, list) else [rows]


def parse_time(text):
    """'2026-11-20T06:36:11'(한국 시각)이나 '2026-09-15T19:00:00.000+00:00'(세계 표준시)을 한국 시각으로 바꿉니다."""
    if not text:
        return None
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        return None
    return t.replace(tzinfo=KST) if t.tzinfo is None else t.astimezone(KST)


def kind_of(raw, title):
    if raw.get("nonstopYn") == "Y" or NONSTOP.search(title):
        return "무정차"
    if DELAY.search(title):
        return "지연"
    return None                  # 운행 계획 조정, 행사 안내 등은 이 알림에서 다루지 않습니다.


def tidy(raw, names):
    """API 한 줄을 화면에 쓸 모양으로 바꿉니다. 역 코드(예: 0228)는 역번호(228 → 2호선 서울대입구)와 같습니다.
    모르는 역 코드(1~8호선 밖, 새로 생긴 역)뿐이면 역을 비워 노선 전체 알림으로 다룹니다."""
    title = (raw.get("noftTtl") or "").strip()
    occurred = parse_time(raw.get("noftOcrnDt"))
    if not title or not occurred:
        return None
    lines = sorted({part.strip() for part in (raw.get("lineNmLst") or "").split(",") if part.strip()},
                   key=lambda s: (len(s), s))
    place = raw.get("stnSctnCdLst") or ""
    codes = {int(c) for c in re.findall(r"\d+", place)}
    stations = [names[c] for c in sorted(codes) if c in names]
    content = re.sub(r"\s*\d{2}-\d{2} \d{2}:\d{2}:\d{2}\s*$", "", (raw.get("noftCn") or "").replace("\r\n", "\n")).strip()
    return {
        "title": title, "content": content, "kind": kind_of(raw, title),
        "lines": lines, "stations": stations,
        "directions": (raw.get("upbdnbSe") or "").strip() or None,
        "occurred_at": occurred, "starts_at": parse_time(raw.get("xcseSitnBgngDt")),
        "ends_at": parse_time(raw.get("xcseSitnEndDt")),
        "_ended": bool(ENDED.search(title)), "_codes": codes,
        "_whole": "전구간" in place or not codes,
    }


def closes(end, alert):
    """더 나중에 나온 '종료·정상운행' 알림(end)이 앞선 알림(alert)을 끝내는지: 노선이 겹치고 역이 겹치거나 노선 전체일 때"""
    if not set(end["lines"]) & set(alert["lines"]):
        return False
    return end["_whole"] or alert["_whole"] or bool(end["_codes"] & alert["_codes"])


def same_event(newer, older):
    """종류·노선·역이 모두 같으면 같은 일을 다시 알린 것으로 봅니다. 예: 서울역 무정차 통과 알림이 두 번"""
    return (newer["kind"] == older["kind"] and newer["lines"] == older["lines"]
            and newer["_whole"] == older["_whole"] and newer["_codes"] == older["_codes"])


def pick_active(rows, names, now):
    """지금 볼 지연·무정차 알림만 최신순으로 고릅니다.
    - 같은 제목·시각의 복사본과 노선이 비어 있는 줄은 뺍니다.
    - 끝났다는 알림이 뒤에 나온 일, 끝났다는 알림 자체는 뺍니다.
    - 끝나는 시각이 있으면 그때까지, 없으면 SHOW_HOURS 동안만 보여 줍니다. 미리 알린 일은 알린 때부터 보여 줍니다."""
    seen, kept, enders = set(), [], []
    tidied = [a for a in (tidy(r, names) for r in rows) if a]
    for a in sorted(tidied, key=lambda a: a["occurred_at"], reverse=True):
        key = (a["title"], a["occurred_at"])
        if not a["lines"] or key in seen or a["occurred_at"] > now:
            continue
        seen.add(key)
        if a["_ended"]:
            enders.append(a)     # 최신순으로 보므로 enders에는 늘 a보다 나중 알림만 들어 있습니다.
            continue
        if a["kind"] is None or any(closes(e, a) for e in enders):
            continue
        if any(same_event(k, a) for k in kept):
            continue             # 같은 일을 다시 알린 예전 알림은 빼고 최신 것만 남깁니다.
        until = a["ends_at"] or max(a["starts_at"] or a["occurred_at"], a["occurred_at"]) + timedelta(hours=SHOW_HOURS)
        if now <= until:
            kept.append(a)
    return [{k: v for k, v in a.items() if not k.startswith("_")} for a in kept]


def station_names(load_names):
    """역번호 → 노선·역 이름. 처음 한 번만 DB에서 읽고, 실패하면 다음 요청에서 다시 읽습니다."""
    if not _names:
        try:
            _names.update({r["station_no"]: {"line": r["line"], "name": r["name"]} for r in load_names()})
        except Exception:
            pass                 # 역 이름을 못 읽어도 노선 단위 알림은 보여 줄 수 있습니다.
    return _names


def get_alerts(load_names, at=None):
    """마지막으로 부른 지 REFRESH_SECONDS가 지났을 때만 외부 API를 부릅니다.
    실패하면 ok: false와 함께 마지막으로 받은 결과를, 받은 적이 없으면 빈 목록을 돌려줍니다.
    at(시연용)을 주면 지금 대신 그 시각 기준으로 고르고, 결과에 at을 함께 넣습니다. 시각만 적으면 한국 시각으로 봅니다.
    받아 둔 최신 알림(ROWS개) 안에서만 고르므로, 너무 오래된 시각은 빈 목록이 됩니다."""
    if at is not None:
        at = at.replace(tzinfo=KST) if at.tzinfo is None else at.astimezone(KST)
    with _lock:
        if _cache["checked"] is None or time.monotonic() - _cache["checked"] >= REFRESH_SECONDS:
            _cache["checked"], _cache["checked_at"] = time.monotonic(), datetime.now(KST)
            try:
                _cache["rows"] = fetch_rows()
                _cache["updated_at"], _cache["ok"] = _cache["checked_at"], True
            except AlertApiError:
                _cache["ok"] = False
        rows, ok, updated_at, checked_at = _cache["rows"], _cache["ok"], _cache["updated_at"], _cache["checked_at"]
    result = {
        "ok": ok, "updated_at": updated_at, "checked_at": checked_at, "refresh_seconds": REFRESH_SECONDS,
        "alerts": pick_active(rows, station_names(load_names), at or datetime.now(KST)),
    }
    if at is not None:
        result["at"] = at
    return result
