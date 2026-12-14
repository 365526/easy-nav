"""경로 계산 도구: 최단경로 API 호출, 구간별 혼잡도, 후보 경로, 점수 (워크북 6, 7-1)"""
import os
from datetime import timedelta

import requests
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from scripts.congestion_level import to_level

# 최단경로 API의 방향 표기 → 혼잡도 표의 방향 표기
DIRECTION = {"상행": "상선", "하행": "하선", "내선": "내선", "외선": "외선"}
# 혼잡도 파일에서 번호가 따로 매겨진 곳 (워크북 2의 06번과 같음)
SPECIAL = {("2호선", 211, "외선"): 9001}
# 출발 시각 비교: 1시간 전부터 1시간 뒤까지 30분 간격
SHIFTS = (-60, -30, 0, 30, 60)
# 돌아가는 길이 빠른 길보다 이만큼(분) 넘게 더 걸리면 후보에서 뺍니다.
MAX_EXTRA_MINUTES = 25
# 환승 벌점(분): 갈아탈 때마다, 그리고 이미 탄 노선에 다시 탈 때마다 소요 시간에 더해 점수를 매깁니다.
# 바꿀 때는 화면(routeUtils.js)의 값도 함께 바꿉니다.
TRANSFER_PENALTY = 4
REPEAT_LINE_PENALTY = 3
# 환승이 이 횟수 이상이면 참고용으로만 보여 줍니다. (가장 빠른 길은 예외)
TOO_MANY_TRANSFERS = 3


def level_info(percent):
    level, name = to_level(percent)
    return {"level": level, "level_name": name}


def slot_name(minutes):
    """하루 중 몇 분째인지 → '8시30분' (30분 칸 이름). 자정을 넘기면 00시로 돌아갑니다."""
    hour, minute = divmod(minutes % (24 * 60), 60)
    hour_text = "00" if hour == 0 else str(hour)
    return f"{hour_text}시{'30' if minute >= 30 else '00'}분"


def has_paths(data):
    """최단경로 API 응답에 경로가 하나라도 들어 있는지"""
    return bool((data.get("body") or {}).get("paths"))


OUTAGE = "경로 조회 서비스(서울교통공사)가 일시적으로 응답하지 않습니다. 잠시 뒤 다시 시도해 주세요."


def saved_route(conn, start, end, search_type, exclude):
    """외부 API 장애 때 쓸, 같은 출발·도착·제외역으로 저장해 둔 가장 최근 응답(출발 일시는 따지지 않음).
    같은 검색 조건(search_type)을 먼저 고르고, 없으면 다른 조건이라도 씁니다. 없으면 None"""
    return conn.execute(
        "select response, search_dt from route_cache where dptre_stn = %s and arvl_stn = %s and excl_stn = %s"
        " and jsonb_array_length(response->'body'->'paths') > 0"
        " order by (search_type = %s) desc, created_at desc limit 1", (start, end, exclude, search_type)).fetchone()


def time_shift(route, depart_time):
    """저장된 경로로 대신 보여 줄 때(fallback_from), 그 경로의 열차 시각을 사용자가 고른 출발 시각으로 옮길 분 수.
    예: 08:30에 받아 둔 경로를 21:30 출발로 보면 +780분. 실시간 응답이면 0"""
    old = route.get("fallback_from")
    if old is None:
        return 0
    return ((depart_time.hour * 60 + depart_time.minute) - (old.hour * 60 + old.minute)) % (24 * 60)


def fetch_route(conn, start, end, search_dt, exclude=""):
    """최단경로 API로 경로 하나를 받습니다. exclude에 역 이름을 넣으면 그 역을 지나지 않는 경로를 받습니다.
    여러 역은 "사당,노량진"처럼 쉼표로 잇습니다. 같은 조건으로 받은 적이 있으면 DB(route_cache)에 저장해 둔 응답을 씁니다.
    외부 API가 실패하면 같은 출발·도착역으로 저장해 둔 가장 최근 응답을 쓰고 body에 fallback_from(그 응답의 출발 일시)을 붙입니다.
    저장해 둔 응답도 없으면 503(OUTAGE), API는 정상인데 경로가 없으면 502입니다."""
    key = (start, end, search_dt, "duration", exclude)
    saved = conn.execute(
        "select response from route_cache where dptre_stn = %s and arvl_stn = %s"
        " and search_dt = %s and search_type = %s and excl_stn = %s", key).fetchone()
    if saved and has_paths(saved["response"]):
        return saved["response"]
    params = {
        "serviceKey": os.environ["PUBLIC_DATA_API_KEY"],
        "dataType": "JSON",
        "dptreStn": start,
        "arvlStn": end,
        "searchDt": search_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "searchType": "duration",
    }
    if exclude:
        params["exclTrfstns"] = exclude
    try:
        data = requests.get(os.environ["ROUTE_API_URL"], params=params, timeout=20).json()
    except (requests.RequestException, ValueError):
        data = None                      # 연결 실패, 시간 초과, JSON이 아닌 응답
    if not isinstance(data, dict) or (data.get("header") or {}).get("resultCode") != "00":
        # 외부 API 장애(오류 99 등): 같은 출발·도착(·제외역)으로 전에 받아 둔 경로를 대신 씁니다. 다시 저장하지는 않습니다.
        old = saved_route(conn, start, end, "duration", exclude)
        if old:
            # 쓰는 쪽은 ["body"]만 넘겨받으므로 표시도 body 안에 둡니다. (화면으로는 내보내지 않음)
            return {**old["response"], "body": {**old["response"]["body"], "fallback_from": old["search_dt"]}}
        raise HTTPException(503, OUTAGE)
    if not has_paths(data):
        # API가 경로를 비워 돌려주면, 같은 출발·도착(·제외역)으로 받아 둔 가장 최근 정상 응답을 대신 씁니다.
        spare = conn.execute(
            "select response from route_cache where dptre_stn = %s and arvl_stn = %s and search_type = %s"
            " and excl_stn = %s and jsonb_array_length(response->'body'->'paths') > 0"
            " order by search_dt desc limit 1", (start, end, "duration", exclude)).fetchone()
        if spare:
            return spare["response"]
        raise HTTPException(502, "최단경로 API가 경로를 돌려주지 않았습니다. 잠시 뒤 다시 시도해 주세요.")
    conn.execute(
        "insert into route_cache (dptre_stn, arvl_stn, search_dt, search_type, excl_stn, response)"
        " values (%s, %s, %s, %s, %s, %s) on conflict do nothing", (*key, Jsonb(data)))
    return data


def ride_segments(route, shift=0):
    """경로에서 열차를 타는 구간만 골라 혼잡도 표의 역번호·방향과 출발 시각(분)을 붙입니다.
    역코드에 글자가 있으면(1~8호선 밖) 역번호를 None으로 둡니다. 혼잡도 자료가 없는 구간도 목록에는 남깁니다.
    shift(분)를 주면 열차 출발 시각을 그만큼 옮깁니다(저장된 경로를 고른 시각 기준으로 볼 때)."""
    rides = []
    for seg in route["paths"]:
        if seg["trsitYn"] == "Y":          # 환승 구간은 열차를 타지 않습니다.
            continue
        station = seg["dptreStn"]
        direction = DIRECTION.get(seg["upbdnbSe"])
        number = None
        if station["stnCd"].isdigit():
            number = SPECIAL.get((station["lineNm"], int(station["stnCd"]), direction), int(station["stnCd"]))
        hour, minute, _ = seg["trainDptreTm"].split(":")
        rides.append({
            "station": station["stnNm"], "line": station["lineNm"], "direction": seg["upbdnbSe"],
            "station_no": number, "db_direction": direction,
            "minute": int(hour) * 60 + int(minute) + shift, "seconds": seg["reqHr"],
        })
    return rides


def congestion_table(conn, rides, day_type):
    """경로가 지나는 역의 혼잡도를 한 번에 읽어 {(역번호, 방향, 30분 칸): 혼잡도} 사전으로 만듭니다."""
    numbers = sorted({r["station_no"] for r in rides if r["station_no"] is not None})
    if not numbers:
        return {}
    rows = conn.execute(
        "select station_no, direction, time_slot, congestion::float as congestion from congestion_stats"
        " where day_type = %s and station_no = any(%s)", (day_type, numbers)).fetchall()
    return {(r["station_no"], r["direction"], r["time_slot"]): r["congestion"] for r in rows}


def value_at(table, ride, shift=0):
    """구간 하나가 그 시각(shift분만큼 옮긴 시각)에 가진 혼잡도. 자료가 없으면 None"""
    return table.get((ride["station_no"], ride["db_direction"], slot_name(ride["minute"] + shift)))


def score_route(rides, table, shift=0):
    """구간마다 혼잡도를 붙이고, 소요시간으로 가중한 평균과 가장 붐비는 구간, 계산한 범위(coverage)를 구합니다.
    혼잡도를 하나도 붙이지 못하면 average와 worst가 None입니다."""
    segments, missing = [], []
    for r in rides:
        value = value_at(table, r, shift)
        if value is None:                  # 1~8호선 밖이거나, 운행 없음(0)으로 뺀 칸
            missing.append(r["station"])
            continue
        segments.append({"station": r["station"], "line": r["line"], "direction": r["direction"],
                         "time_slot": slot_name(r["minute"] + shift), "seconds": r["seconds"],
                         "congestion": value, **level_info(value)})
    ride_seconds = sum(r["seconds"] for r in rides) or 1
    covered = sum(s["seconds"] for s in segments)
    result = {"average": None, "worst": None, "segments": segments, "missing": missing,
              "coverage": round(covered / ride_seconds * 100)}
    if segments:
        average = round(sum(s["congestion"] * s["seconds"] for s in segments) / covered, 1)
        worst = max(segments, key=lambda s: s["congestion"])
        result["average"] = {"congestion": average, **level_info(average)}
        result["worst"] = {"station": worst["station"], "congestion": worst["congestion"], **level_info(worst["congestion"])}
    return result


def route_legs(rides, table, destination):
    """구간을 같은 노선끼리 묶습니다. 예: 2호선 신도림 → 대림, 7호선 대림 → 논현
    노선마다 평균 혼잡도를 붙이고, 혼잡도를 하나도 모르는 노선은 average를 None으로 둡니다."""
    groups = []
    for r in rides:
        if groups and groups[-1]["line"] == r["line"]:
            groups[-1]["rides"].append(r)
        else:
            groups.append({"line": r["line"], "from": r["station"], "direction": r["direction"], "rides": [r]})
    legs = []
    for i, g in enumerate(groups):
        known = [(value_at(table, r), r["seconds"]) for r in g["rides"]]
        known = [(v, s) for v, s in known if v is not None]
        average = None
        if known:
            value = round(sum(v * s for v, s in known) / sum(s for _, s in known), 1)
            average = {"congestion": value, **level_info(value)}
        to = groups[i + 1]["from"] if i + 1 < len(groups) else destination
        # prev: 내리는 역 바로 앞 역(타고 온 쪽), next: 타는 역 바로 다음 역(가는 쪽). AI 길잡이가 방면을 고를 때 씁니다(9-2).
        nxt = g["rides"][1]["station"] if len(g["rides"]) > 1 else to
        legs.append({"line": g["line"], "from": g["from"], "direction": g["direction"],
                     "prev": g["rides"][-1]["station"], "next": nxt, "to": to,
                     "minutes": round(sum(r["seconds"] for r in g["rides"]) / 60), "average": average})
    return legs


def describe_route(conn, route, day_type, depart_time, destination):
    """경로 하나를 화면에 보여 줄 모양으로 정리합니다. 출발 시각을 앞뒤로 옮긴 평균 혼잡도도 함께 붙입니다."""
    rides = ride_segments(route, time_shift(route, depart_time))   # 저장된 경로로 대신 보여 줄 때는 고른 시각으로 옮김
    if not rides:
        return None
    table = congestion_table(conn, rides, day_type)
    now = score_route(rides, table)
    departures = []
    for shift in SHIFTS:
        departures.append({
            "shift_minutes": shift,
            "depart": (depart_time + timedelta(minutes=shift)).strftime("%H:%M"),
            "average": score_route(rides, table, shift)["average"],
        })
    legs = route_legs(rides, table, destination)
    return {
        "total_minutes": round(route["totalReqHr"] / 60, 1),
        "transfers": route["trsitNmtm"],
        "transfer_stations": [t["stnNm"] for t in route.get("trfstnNms") or []],
        "lines": [leg["line"] for leg in legs],
        "no_data_lines": [leg["line"] for leg in legs if leg["average"] is None],
        "legs": legs,
        **now,
        "departures": departures,
        "signature": tuple((r["line"], r["station"]) for r in rides),
    }


def avoid_candidates(conn, route, described, start, end, limit=2):
    """돌아가는 길을 만들 때 피할 역을 고릅니다.
    1) 가장 빠른 길에서 갈아타는 역, 2) 지나가는 환승역 중 그 시각에 붐비는 역 순서로 limit개까지 고릅니다."""
    names = [t["stnNm"] for t in route.get("trfstnNms") or []]
    transfer_names = {r["name"] for r in conn.execute(
        "select name from stations where station_no < 9000 group by name having count(*) > 1").fetchall()}
    for seg in sorted(described["segments"], key=lambda s: s["congestion"], reverse=True):
        if seg["station"] in transfer_names:
            names.append(seg["station"])
    picked = []
    for name in names:
        if name not in (start, end) and name not in picked:
            picked.append(name)
    return picked[:limit]


def no_data_entry(described):
    """혼잡도 자료가 없는 노선으로 갈아타는 첫 역을 찾습니다. 예: 노량진(→ 9호선)
    이 역까지 함께 빼고 다시 요청하면 1~8호선으로 돌아가는 길을 받을 수 있습니다. 출발역부터 자료가 없으면 None"""
    for i, leg in enumerate(described["legs"]):
        if leg["average"] is None and i > 0:
            return leg["from"]
    return None


def effective_minutes(c):
    """유효 소요 시간 = 소요 시간 + 환승 1회당 4분 + 이미 탄 노선에 다시 타면 1회당 3분
    예: 2호선 → 4호선 → 2호선은 환승 2회(8분)에 2호선을 다시 타므로(3분) 11분을 더합니다."""
    repeats = len(c["lines"]) - len(set(c["lines"]))
    return c["total_minutes"] + TRANSFER_PENALTY * c["transfers"] + REPEAT_LINE_PENALTY * repeats


def find_comfiest(scored, fastest):
    """편한 길: 빠른 길보다 평균 혼잡도가 낮고 가장 붐비는 구간의 단계가 높지 않은 후보 중 평균 혼잡도가 가장 낮은 길.
    환승 0~1회에서 먼저 찾고, 없으면 2회까지 넓힙니다. 그래도 없으면 None"""
    better = [c for c in scored
              if c["average"]["congestion"] < fastest["average"]["congestion"]
              and c["worst"]["level"] <= fastest["worst"]["level"]]
    for max_transfers in (1, 2):
        found = [c for c in better if c["transfers"] <= max_transfers]
        if found:
            return min(found, key=lambda c: (c["average"]["congestion"], c["total_minutes"]))
    return None


def rank_routes(candidates, time_weight):
    """혼잡도를 아는 후보끼리 점수를 매깁니다. 유효 소요 시간과 평균 혼잡도를 각각 가장 좋은 후보의 몇 배인지로 바꾼 뒤
    점수 = 시간 가중치 × 시간 배수 + (1 − 시간 가중치) × 혼잡도 배수. 점수가 낮을수록 좋습니다.
    환승이 3회 이상인 후보(too_many_transfers)는 점수와 상관없이 뒤로 보내고(빠른 길은 예외),
    혼잡도 자료가 없는 후보는 점수 없이(score: None) 맨 뒤에 둡니다."""
    scored = [c for c in candidates if c["average"]]
    unscored = [c for c in candidates if not c["average"]]
    fastest = min(scored, key=lambda c: (c["total_minutes"], c["average"]["congestion"]))
    for c in candidates:
        c["too_many_transfers"] = c["transfers"] >= TOO_MANY_TRANSFERS and c is not fastest
    comfiest = find_comfiest(scored, fastest)
    best_minutes = fastest["total_minutes"]
    best_effective = min(effective_minutes(c) for c in scored)
    best_congestion = min(c["average"]["congestion"] for c in scored)
    for c in scored:
        c["score"] = round(time_weight * effective_minutes(c) / best_effective
                           + (1 - time_weight) * c["average"]["congestion"] / best_congestion, 3)
        c["tags"] = [tag for tag, who in (("빠른 길", fastest), ("편한 길", comfiest)) if c is who]
        c["vs_fastest"] = {
            "extra_minutes": round(c["total_minutes"] - best_minutes, 1),
            "congestion_down": round(fastest["average"]["congestion"] - c["average"]["congestion"], 1),
            "level_down": fastest["average"]["level"] - c["average"]["level"],
        }
    for c in unscored:
        c["score"] = None
        c["tags"] = []
        c["vs_fastest"] = {"extra_minutes": round(c["total_minutes"] - best_minutes, 1),
                           "congestion_down": None, "level_down": None}
    ranked = (sorted(scored, key=lambda c: (c["too_many_transfers"], c["score"]))
              + sorted(unscored, key=lambda c: (c["too_many_transfers"], c["total_minutes"])))
    for i, c in enumerate(ranked):
        c["rank"] = i + 1
    return ranked
