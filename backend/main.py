"""easy-nav 서버: 역 검색, 혼잡도 조회, 경로 혼잡도 계산, 경로 추천, 분석용 API, 안내 도우미, 지연·무정차 알림, 의견 받기, 게임 순위표 (워크북 4~6, 7-1, 8, 9, 10)"""
import os
import threading
import time
from datetime import datetime
from typing import Literal

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from alerts import get_alerts
from game_scores import max_metro_score, min_crossy_seconds, nick_problem
from guide import ask as guide_ask, guide_route, search as guide_search
from route_logic import MAX_EXTRA_MINUTES, avoid_candidates, describe_route, fetch_route, level_info, no_data_entry, rank_routes
from terms import ask_terms, terms_info
from topic import CHOOSE, pick_topic

load_dotenv()
DATABASE_URL = os.environ["DATABASE_URL"]

app = FastAPI(
    title="easy-nav API",
    description="빨리 갈까, 편하게 갈까? · 지하철 경로의 소요 시간과 혼잡도를 함께 계산합니다.",
    version="0.5.0",
)

# 화면(Vercel)과 내 컴퓨터의 개발용 화면에서 이 서버를 부를 수 있게 허용합니다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://easy-nav-iota.vercel.app", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

DAY_TYPES = ("평일", "토요일", "일요일")


def db():
    """요청마다 DB에 접속합니다. 결과는 {칸 이름: 값} 모양으로 받습니다."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def check_day_type(day_type):
    if day_type not in DAY_TYPES:
        raise HTTPException(400, "day_type은 평일, 토요일, 일요일 중 하나입니다.")


@app.get("/", tags=["기본"], summary="서버 상태")
def home():
    return {"service": "easy-nav API", "docs": "/docs"}


# 초성 검색: 검색어의 초성 글자(ㄱㄴㄷ…)는 역 이름 글자의 첫 자음과 비교하고, 나머지 글자는 그대로 비교합니다.
CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"


def first_consonant(ch):
    code = ord(ch) - 0xAC00          # 한글 완성형('가'~'힣')이면 첫 자음 번호가 나옵니다.
    return CHOSEONG[code // 588] if 0 <= code < 11172 else ch


def matches_choseong(name, keyword):
    size = len(keyword)
    for start in range(len(name) - size + 1):
        part = name[start:start + size]
        if all(k == c or (k in CHOSEONG and k == first_consonant(c)) for k, c in zip(keyword, part)):
            return True
    return False


@app.get("/stations", tags=["역"], summary="역 검색")
def search_stations(keyword: str = Query(..., min_length=1, description="역 이름 일부. 예: 사당")):
    """역 이름에 keyword가 들어간 1~8호선 역을 찾습니다. 초성(예: ㅅㄷㄹ)이나 섞어 쓴 글자(예: 강ㄴ)도 찾습니다."""
    with db() as conn:
        if not any(ch in CHOSEONG for ch in keyword):      # 초성이 없으면 예전처럼 DB에서 바로 찾습니다.
            return conn.execute(
                "select station_no, line, name from stations"
                " where name like %s and station_no < 9000 order by name, line limit 20",
                (f"%{keyword}%",)).fetchall()
        rows = conn.execute(
            "select station_no, line, name from stations where station_no < 9000 order by name, line").fetchall()
    return [r for r in rows if matches_choseong(r["name"], keyword)][:20]


@app.get("/congestion/{station_no}", tags=["혼잡도"], summary="역 하나의 30분 단위 혼잡도")
def station_congestion(station_no: int, direction: str = Query(..., description="상선, 하선, 내선, 외선"),
                       day_type: str = "평일"):
    """역번호(예: 226 사당 2호선)와 방향으로 5시30분부터 00시30분까지 열차가 다니는 30분 칸의 혼잡도와 단계를 돌려줍니다."""
    check_day_type(day_type)
    with db() as conn:
        rows = conn.execute(
            "select time_slot, congestion::float as congestion, level from congestion_stats"
            " where station_no = %s and direction = %s and day_type = %s order by slot_order",
            (station_no, direction, day_type)).fetchall()
    if not rows:
        raise HTTPException(404, "해당 역번호와 방향의 혼잡도가 없습니다.")
    return rows


@app.get("/routes/congestion", tags=["경로"], summary="경로 하나의 혼잡도")
def route_congestion(from_station: str = Query(..., description="출발역 이름. 예: 신도림"),
                     to_station: str = Query(..., description="도착역 이름. 예: 강남"),
                     depart_time: datetime = Query(..., description="출발 일시. 예: 2026-10-22T08:30"),
                     day_type: str = "평일"):
    """가장 빠른 경로를 받아 구간마다 그 시각의 혼잡도를 붙이고, 평균과 가장 붐비는 구간을 5단계로 알려 줍니다."""
    check_day_type(day_type)
    with db() as conn:
        route = fetch_route(conn, from_station, to_station, depart_time)["body"]
        info = describe_route(conn, route, day_type, depart_time, to_station)
    if info is None or info["average"] is None:
        raise HTTPException(404, "이 경로에는 혼잡도를 붙일 수 있는 1~8호선 구간이 없습니다.")
    return {
        "from": from_station, "to": to_station, "depart_time": depart_time, "day_type": day_type,
        "fallback": "fallback_from" in route,
        "total_minutes": info["total_minutes"], "transfers": info["transfers"],
        "average": info["average"], "worst": info["worst"],
        "segments": info["segments"], "missing": info["missing"], "coverage": info["coverage"],
    }


@app.get("/routes/recommend", tags=["경로"], summary="빠른 길과 편한 길 비교 추천")
def recommend(from_station: str = Query(..., description="출발역 이름. 예: 잠실"),
              to_station: str = Query(..., description="도착역 이름. 예: 광화문"),
              depart_time: datetime = Query(..., description="출발 일시. 예: 2026-10-22T08:30"),
              day_type: str = "평일",
              time_weight: float = Query(0.5, ge=0, le=1, description="1에 가까울수록 시간을, 0에 가까울수록 덜 붐비는 것을 중시")):
    """가장 빠른 길과, 붐비는 역을 피해 돌아가는 길을 최대 2개 더 받아 비교합니다.
    돌아가는 길이 혼잡도 자료가 없는 노선(9호선, 신분당선 등)으로 가면, 그 노선으로 갈아타는 역도 함께 빼고 한 번 더 받습니다.
    그래도 자료가 없는 후보는 버리지 않고 average: null, no_data_lines로 알려 줍니다.
    최단경로 API 장애로 저장해 둔 경로를 대신 쓰면 fallback: true입니다(혼잡도는 고른 출발 시각 기준).
    저장해 둔 경로도 없으면 503, API는 정상인데 경로가 없으면 502입니다."""
    check_day_type(day_type)
    with db() as conn:
        first = fetch_route(conn, from_station, to_station, depart_time)["body"]
        fastest = describe_route(conn, first, day_type, depart_time, to_station)
        if fastest is None or fastest["average"] is None:
            raise HTTPException(404, "이 경로에는 혼잡도를 붙일 수 있는 1~8호선 구간이 없습니다.")
        candidates = [{**fastest, "avoid": None, "saved": "fallback_from" in first}]   # saved: 저장해 둔 경로를 대신 씀

        def ask(exclude):
            """제외역을 넣어 경로를 받아 정리합니다. 길이 없으면(API 오류) None"""
            try:
                route = fetch_route(conn, from_station, to_station, depart_time, exclude=exclude)["body"]
            except HTTPException:
                return None
            info = describe_route(conn, route, day_type, depart_time, to_station)
            return {**info, "avoid": exclude, "saved": "fallback_from" in route} if info else None

        for name in avoid_candidates(conn, first, fastest, from_station, to_station):
            other = ask(name)
            entry = no_data_entry(other) if other else None
            if entry and entry not in (from_station, to_station):
                retry = ask(f"{name},{entry}")   # 예: "사당,노량진" → 9호선 대신 7호선으로 돌아가는 길
                if retry and retry["coverage"] > other["coverage"]:
                    other = retry
            if (other and other["total_minutes"] - fastest["total_minutes"] <= MAX_EXTRA_MINUTES
                    and all(other["signature"] != c["signature"] for c in candidates)):
                candidates.append(other)
    fallback = any(c["saved"] for c in candidates)
    for c in candidates:
        del c["signature"], c["saved"]
    ranked = rank_routes(candidates, time_weight)
    return {
        "from": from_station, "to": to_station, "depart_time": depart_time, "day_type": day_type,
        "time_weight": time_weight, "fallback": fallback,
        "candidates": ranked,
    }


@app.get("/analysis/summary", tags=["분석"], summary="자료 요약")
def analysis_summary(day_type: str = "평일", time_slot: str = Query("8시30분", description="단계 분포를 볼 30분 칸")):
    """분석 페이지의 데이터 소개 탭에 씁니다. 자료 규모, 요일별 평균, 시간대별 평균, 한 시간대의 단계 분포를 돌려줍니다."""
    check_day_type(day_type)
    with db() as conn:
        size = conn.execute(
            "select count(*) as rows, count(distinct station_no) as stations, max(base_date) as base_date"
            " from congestion_stats").fetchone()
        days = conn.execute(
            "select day_type, round(avg(congestion), 1)::float as average, max(congestion)::float as max"
            " from congestion_stats group by day_type").fetchall()
        slots = conn.execute(
            "select time_slot, round(avg(congestion), 1)::float as average from congestion_stats"
            " where day_type = %s group by slot_order, time_slot order by slot_order", (day_type,)).fetchall()
        rows = conn.execute(
            "select level, count(*) as count from congestion_stats"
            " where day_type = %s and time_slot = %s group by level", (day_type, time_slot)).fetchall()
    counts = {r["level"]: r["count"] for r in rows}
    return {
        **size,
        "day_types": sorted(days, key=lambda d: DAY_TYPES.index(d["day_type"])),
        "time_slots": [{**s, **level_info(s["average"])} for s in slots],
        "levels": {"day_type": day_type, "time_slot": time_slot,
                   "counts": [{"level": lv, "count": counts.get(lv, 0)} for lv in range(1, 6)]},
    }


@app.get("/analysis/top-congested", tags=["분석"], summary="가장 붐비는 역·방향 순위")
def top_congested(time_slot: str = Query("8시30분", description="30분 칸. 예: 8시30분"),
                  day_type: str = "평일", limit: int = Query(10, ge=1, le=50)):
    check_day_type(day_type)
    with db() as conn:
        return conn.execute(
            "select s.name, s.line, c.direction, c.congestion::float as congestion, c.level"
            " from congestion_stats c join stations s on s.station_no = c.station_no"
            " where c.day_type = %s and c.time_slot = %s order by c.congestion desc limit %s",
            (day_type, time_slot, limit)).fetchall()


@app.get("/analysis/heatmap", tags=["분석"], summary="역 × 시간대 혼잡도 표")
def heatmap(line: str = Query("2호선", description="예: 2호선"), direction: str = Query("외선"),
            day_type: str = "평일"):
    """한 호선·방향의 모든 역에 대해 30분 칸별 혼잡도를 표 모양으로 돌려줍니다. 분석 페이지의 히트맵에 씁니다."""
    check_day_type(day_type)
    with db() as conn:
        rows = conn.execute(
            "select s.station_no, s.name, c.time_slot, c.slot_order, c.congestion::float as congestion, c.level"
            " from congestion_stats c join stations s on s.station_no = c.station_no"
            " where s.line = %s and c.direction = %s and c.day_type = %s and s.station_no < 9000"
            " order by s.station_no, c.slot_order", (line, direction, day_type)).fetchall()
    if not rows:
        raise HTTPException(404, "해당 호선과 방향의 자료가 없습니다.")
    # 열차가 다니지 않는 칸은 DB에 없으므로, 표의 빈칸은 None(null)으로 채웁니다.
    slots = sorted({(r["slot_order"], r["time_slot"]) for r in rows})
    column = {order: i for i, (order, _) in enumerate(slots)}
    table = {}
    for r in rows:
        values = table.setdefault((r["station_no"], r["name"]), [None] * len(slots))
        values[column[r["slot_order"]]] = r["congestion"]
    return {"line": line, "direction": direction, "day_type": day_type,
            "time_slots": [name for _, name in slots],
            "stations": [{"station_no": no, "name": name, "values": values} for (no, name), values in table.items()]}


@app.get("/guide/search", tags=["AI 길잡이"], summary="질문에 맞는 근거 자료 찾기")
def guide_docs(question: str = Query(..., min_length=1, max_length=100, description="예: 강남역 엘리베이터 위치"),
               station: str = Query("", description="질문에 역 이름이 없을 때 쓸 역. 예: 경로 찾기의 도착역")):
    """질문에서 역 이름과 궁금한 것(엘리베이터, 내리는 칸)을 골라 빠른하차정보·교통약자이용정보에서 그 역의 자료를 찾습니다.
    안내 도우미가 답할 때 근거로 쓰는 자료이며, 자료를 찾지 못하면 docs가 빈 목록입니다."""
    with db() as conn:
        return guide_search(conn, question, station)


@app.get("/guide/ask", tags=["AI 길잡이"], summary="안내 도우미에게 묻기 (찾은 자료로만 답함)")
def ask_guide(question: str = Query(..., min_length=1, max_length=100, description="예: 강남역 엘리베이터 위치"),
              station: str = Query("", description="질문에 역 이름이 없을 때 쓸 역. 예: 경로 찾기의 도착역")):
    """/guide/search로 찾은 자료만 AI에게 넘겨 짧게 답합니다. 자료가 없거나 자료로 답할 수 없으면 found: false입니다.
    sources는 답의 근거가 된 자료 이름과 기준일입니다. AI를 쓸 수 없으면 503 오류입니다."""
    with db() as conn:
        return guide_ask(conn, question, station)


class RouteLeg(BaseModel):
    """경로 추천(/routes/recommend) 결과의 legs 한 칸을 그대로 받습니다."""
    model_config = ConfigDict(populate_by_name=True)
    line: str = Field(..., max_length=20, description="호선. 예: 2호선")
    start: str = Field(..., alias="from", max_length=30, description="이 노선을 타는 역")
    to: str = Field(..., max_length=30, description="이 노선에서 내리는 역")
    direction: str = Field("", max_length=10, description="상행·하행·내선·외선")
    prev: str = Field("", max_length=30, description="내리는 역 바로 앞 역 (타고 온 쪽)")
    next: str = Field("", max_length=30, description="타는 역 바로 다음 역 (가는 쪽)")


class RouteGuideRequest(BaseModel):
    legs: list[RouteLeg] = Field(..., min_length=1, max_length=6)
    mode: Literal["fast", "access"] = Field("fast", description="fast: 빨리 갈아타기 · access: 휠체어·유모차 (계단 없이 엘리베이터로)")


@app.post("/guide/route", tags=["AI 길잡이"], summary="경로 길잡이: 출발·환승·도착역 안내를 한 번에")
def route_guide(body: RouteGuideRequest):
    """고른 경로의 출발·환승·도착역마다 빠른하차정보·교통약자이용정보를 모아, 그 자료로만 역별 안내를 한 줄씩 만듭니다.
    안내 문장의 숫자(칸-문, 출입구 등)가 자료에 없으면 그 문장을 버리고 자료 원문(facts)만 돌려줍니다(dropped에 개수).
    자료가 하나도 없으면 AI를 부르지 않습니다. AI를 쓸 수 없으면 503 오류입니다."""
    legs = [leg.model_dump(by_alias=True) for leg in body.legs]
    with db() as conn:
        return guide_route(conn, legs, body.mode)


@app.get("/guide/question", tags=["AI 길잡이"], summary="직접 질문: 역 안내와 이용 규정 중 맞는 쪽에서 찾아 답함")
def ask_question(question: str = Query(..., min_length=1, max_length=100, description="예: 자전거 가지고 타도 돼?"),
                 station: str = Query("", description="질문에 역 이름이 없을 때 쓸 역. 예: 경로 찾기의 도착역")):
    """질문의 낱말로 역 안내(/guide/ask)와 이용 규정(/guide/terms) 중 한쪽을 골라 답합니다. topic에 고른 쪽이 들어갑니다.
    두 쪽 낱말이 다 있으면(예: 캐리어 들고 엘리베이터 타도 돼?) AI를 부르지 않고 topic: choose로 어느 쪽인지 되묻습니다."""
    topic = pick_topic(question)
    if topic == "choose":
        return {"topic": topic, "found": False, "answer": CHOOSE}
    if topic == "terms":
        return {"topic": topic, **ask_terms(question)}
    with db() as conn:
        return {"topic": topic, **guide_ask(conn, question, station)}


@app.get("/guide/terms", tags=["AI 길잡이"], summary="이용 규정 묻기 (여객운송약관 조항으로만 답함)")
def ask_terms_api(question: str = Query(..., min_length=1, max_length=100, description="예: 자전거 가지고 타도 돼?")):
    """여객운송약관(data/terms.txt)에서 AI가 약관 용어로 바꾼 질문(keywords)과 가장 많이 겹치는 조항 3개를 찾아, 그 조항만 AI에게 넘겨 답합니다.
    articles는 답의 근거 조항입니다. AI 답의 숫자나 조항 번호가 찾은 조항과 맞지 않으면 checked: false와 조항 원문을 돌려줍니다.
    찾은 조항이 없으면 답하는 AI를 부르지 않고 found: false입니다."""
    return ask_terms(question)


@app.get("/guide/terms/info", tags=["AI 길잡이"], summary="약관 파일 읽기 확인")
def terms_info_api():
    """data/terms.txt를 조항으로 잘 나눴는지 확인합니다. 조항 수, 처음·마지막 조항, 빠진 조항 번호를 돌려줍니다."""
    return terms_info()


def load_station_names():
    with db() as conn:
        return conn.execute("select station_no, line, name from stations where station_no < 9000").fetchall()


# /api/{coll}보다 먼저 적어야 alerts가 순위표 이름으로 잡히지 않습니다.
@app.get("/api/alerts", tags=["알림"], summary="지연·무정차 알림")
def alerts(at: datetime | None = Query(None, description="시연용: 이 시각 기준으로 고름(한국 시각). 예: 2026-09-22T21:30")):
    """서울교통공사 지하철알림정보에서 지금 볼 지연·무정차 알림만 골라 줍니다. 외부 API는 5분에 한 번만 부릅니다.
    외부 API를 부르지 못하면 ok: false와 함께 마지막으로 받은 결과(없으면 빈 목록)를 돌려줍니다. updated_at은 마지막으로 받은 시각입니다.
    at을 주면 지난 알림을 그 시각 기준으로 골라 보여 주고(시연용), 결과에 at을 함께 넣습니다."""
    return get_alerts(load_station_names, at)


# 의견 받기: 개인 정보는 저장하지 않습니다. 기기 번호(device)는 연속 제출을 막는 데만 쓰고 DB에 넣지 않으며,
# 서버 메모리에만 잠깐 둡니다(서버가 다시 켜지면 사라짐). /api/{coll}보다 먼저 적어야 순위표 이름으로 잡히지 않습니다.
FEEDBACK_KINDS = ("불편한 점", "제안", "오류")
FEEDBACK_MAX = 1000              # 내용 최대 글자 수
FEEDBACK_GAP_SECONDS = 60        # 같은 기기가 이 시간 안에 다시 보내면 429
_last_feedback = {}              # 기기 번호 → 마지막으로 저장한 때(time.monotonic)
_feedback_lock = threading.Lock()


class FeedbackIn(BaseModel):
    kind: Literal[FEEDBACK_KINDS] = Field(..., description="불편한 점, 제안, 오류")
    content: str = Field(..., max_length=5000, description=f"의견 내용 ({FEEDBACK_MAX}자까지)")
    page: str = Field("", max_length=300, description="보고 있던 화면 주소. 예: /route?from=신도림&to=강남")
    device: str = Field(..., pattern=r"^[A-Za-z0-9_\-]{8,64}$", description="브라우저가 만든 무작위 번호. 연속 제출을 막는 데만 쓰고 저장하지 않음")
    website: str = Field("", max_length=300, description="사람에게는 보이지 않는 칸(honeypot). 값이 있으면 저장하지 않음")


@app.post("/api/feedback", tags=["의견"], summary="의견 보내기", status_code=201)
def send_feedback(body: FeedbackIn):
    """종류·내용·보고 있던 화면 주소만 저장합니다. 이름·연락처·IP 같은 개인 정보는 받지도 저장하지도 않습니다.
    내용이 비었거나 너무 길면 400, 같은 기기가 짧은 시간에 다시 보내면 429 오류입니다.
    숨은 칸(website)이 채워져 오면 자동 프로그램으로 보고, 저장하지 않은 채 성공한 것처럼 답합니다."""
    content = body.content.replace("\r\n", "\n").strip()
    if not content:
        raise HTTPException(400, "의견 내용을 적어 주세요.")
    if len(content) > FEEDBACK_MAX:
        raise HTTPException(400, f"의견은 {FEEDBACK_MAX}자까지 적을 수 있어요.")
    if body.website:
        return {"saved": True}
    page = body.page if body.page.startswith("/") else ""
    with _feedback_lock:
        now = time.monotonic()
        last = _last_feedback.get(body.device)
        if last is not None and now - last < FEEDBACK_GAP_SECONDS:
            raise HTTPException(429, "방금 의견을 보냈어요. 1분 뒤에 다시 보내 주세요.")
        if len(_last_feedback) > 5000:          # 오래된 기록은 지워 메모리가 늘지 않게 합니다.
            for key in [k for k, t in _last_feedback.items() if now - t >= FEEDBACK_GAP_SECONDS]:
                del _last_feedback[key]
        _last_feedback[body.device] = now       # 저장하는 동안 같은 기기가 또 보내도 막히도록 먼저 적어 둡니다.
    try:
        with db() as conn:
            conn.execute("insert into feedback (kind, content, page) values (%s, %s, %s)", (body.kind, content, page))
    except psycopg.Error:
        with _feedback_lock:
            _last_feedback.pop(body.device, None)   # 저장하지 못했으면 바로 다시 보낼 수 있게 합니다.
        raise HTTPException(503, "의견을 저장하지 못했어요. 잠시 뒤 다시 보내 주세요.")
    return {"saved": True}


# 게임 순위표: 저장소 이름(coll)은 게임 파일의 RANK_COLL과 같습니다. 사람(id)마다 최고 기록 한 줄만 남깁니다.
# METRO-MAN(시즌 3부터)은 난이도(diff)마다 순위표를 따로 둡니다. DB에는 coll을 "scores_s3_hard"처럼 난이도를 붙여 저장해,
# 기본키 (coll, player_id)를 그대로 쓰면서 한 사람이 난이도마다 한 줄씩 가집니다. 난이도가 없는 순위표의 diff는 'all'입니다.
CROSSY, METRO_MAN, METRO_MAN_S2 = "crossy_s2", "scores_s3", "scores_s2"   # scores_s2: 난이도를 섞어 쓰던 지난 시즌(그대로 둠)
DIFFS = ("easy", "normal", "hard")
SAVE_GAP_SECONDS = 5             # 같은 사람이 이 시간 안에 다시 저장하면 429


def board_key(coll, diff):
    """API의 순위표 이름과 난이도 → DB에 저장하는 coll. 난이도가 맞지 않으면 400"""
    if coll not in (CROSSY, METRO_MAN, METRO_MAN_S2):
        raise HTTPException(404, "없는 순위표입니다.")
    if coll == METRO_MAN:
        if diff not in DIFFS:
            raise HTTPException(400, "METRO-MAN 순위표는 난이도(diff)를 easy, normal, hard 중 하나로 골라 주세요.")
        return f"{coll}_{diff}"
    if diff != "all":
        raise HTTPException(400, "이 순위표는 난이도를 나누지 않습니다. diff는 all만 됩니다.")
    return coll


def game_row(coll, row, me):
    """DB 한 줄을 게임이 쓰는 모양으로 바꿉니다. (CROSSY METRO는 st·time, METRO-MAN은 score·level·diff)
    player_id를 알면 남의 기록을 고칠 수 있으므로 내보내지 않고, 내 줄인지(is_me)만 알려 줍니다."""
    shape = {"is_me": row["player_id"] == me, "name": row["name"], "at": row["at"]}
    if coll == CROSSY:
        return {**shape, "st": row["score"], "time": row["seconds"]}
    return {**shape, "score": row["score"], "level": row["level"], "diff": row["diff"]}


class GameScore(BaseModel):
    """게임이 보내는 기록. METRO-MAN은 score·level·diff, CROSSY METRO는 st(지난 역 수)·time(초)을 보냅니다."""
    id: str = Field(..., pattern=r"^[A-Za-z0-9_\-]{1,64}$")
    name: str = Field(..., max_length=40)
    score: int | None = Field(None, ge=0, le=100_000_000, strict=True)
    level: int | None = Field(None, ge=1, le=1000, strict=True)
    diff: Literal["easy", "normal", "hard"] | None = None
    st: int | None = Field(None, ge=1, le=10_000, strict=True)
    time: int | None = Field(None, ge=0, le=86_400, strict=True)
    at: int | None = Field(None, ge=0, le=10**13, strict=True)


@app.get("/api/{coll}", tags=["게임 순위표"], summary="게임 순위표 보기")
def game_board(coll: str, limit: int = Query(10, ge=1, le=100),
               me: str = Query("", max_length=64, description="내 id. 보내면 내 줄의 is_me가 true"),
               diff: str = Query("all", description="METRO-MAN(scores_s3)은 easy, normal, hard 중 하나. 다른 순위표는 all")):
    """점수가 높은 순으로 돌려줍니다. coll은 crossy_s2(CROSSY METRO), scores_s3(METRO-MAN, 난이도별), scores_s2(지난 시즌)만 됩니다.
    CROSSY METRO는 지난 역 수가 같으면 더 빨리 간 사람이 위입니다."""
    key = board_key(coll, diff)
    with db() as conn:
        rows = conn.execute(
            "select * from game_scores where coll = %s order by score desc, seconds, updated_at limit %s",
            (key, limit)).fetchall()
    return [game_row(coll, r, me) for r in rows]


@app.post("/api/{coll}", tags=["게임 순위표"], summary="게임 기록 남기기 (최고 기록만)")
def save_game_score(coll: str, body: GameScore):
    """예전 기록보다 좋을 때만 저장합니다. saved는 저장했는지, best는 저장된 내 최고 기록입니다.
    METRO-MAN(scores_s3)은 body의 diff 난이도 순위표에 저장합니다(diff가 없으면 422).
    닉네임이 규칙에 맞지 않거나 단계에 비해 점수가 너무 높으면 400, 같은 사람이 짧은 시간에 다시 저장하면 429 오류입니다."""
    if coll == METRO_MAN and body.diff is None:
        raise HTTPException(422, "기록에 빠진 값이 있어요.")
    key = board_key(coll, body.diff if coll == METRO_MAN else "all")
    name = body.name.strip()
    problem = nick_problem(name)
    if problem:
        raise HTTPException(400, problem)
    if coll == CROSSY:
        score, level, diff, seconds = body.st, None, None, body.time
        missing = score is None or seconds is None
        too_good = not missing and seconds < min_crossy_seconds(score)
    else:
        score, level, diff, seconds = body.score, body.level, body.diff, None
        missing = score is None or level is None
        too_good = not missing and score > max_metro_score(level)
    if missing:
        raise HTTPException(422, "기록에 빠진 값이 있어요.")
    if too_good:
        raise HTTPException(400, "나올 수 없는 기록이에요.")

    new = {"coll": key, "id": body.id, "name": name, "score": score, "level": level, "diff": diff,
           "seconds": seconds, "at": body.at, "gap": SAVE_GAP_SECONDS}
    better = "(excluded.score > g.score or (excluded.score = g.score and excluded.seconds < g.seconds))"
    with db() as conn:
        saved = conn.execute(
            f"""insert into game_scores as g (coll, player_id, name, score, level, diff, seconds, at)
                values (%(coll)s, %(id)s, %(name)s, %(score)s, %(level)s, %(diff)s, %(seconds)s, %(at)s)
                on conflict (coll, player_id) do update
                  set name = excluded.name, score = excluded.score, level = excluded.level, diff = excluded.diff,
                      seconds = excluded.seconds, at = excluded.at, updated_at = now()
                  where {better} and g.updated_at < now() - make_interval(secs => %(gap)s)
                returning *""", new).fetchone()
        if saved:
            return {"saved": True, "best": game_row(coll, saved, body.id)}
        old = conn.execute("select * from game_scores where coll = %(coll)s and player_id = %(id)s", new).fetchone()
    if score > old["score"] or (score == old["score"] and seconds is not None and seconds < old["seconds"]):
        raise HTTPException(429, "방금 저장했어요. 잠시 뒤 다시 남겨 주세요.")
    return {"saved": False, "best": game_row(coll, old, body.id)}
