"""게임 순위표에 저장하기 전 검사: 닉네임 규칙, 단계·역 수에 비해 너무 좋은 기록 (main.py의 /api/{coll}에서 씀)"""
import re

# 닉네임 규칙은 두 게임의 nickProblem(frontend/public/game/**/index.html)과 같게 맞춥니다.
BANNED = (
    "시발", "씨발", "씨바", "시바", "쉬발", "씨팔", "시팔", "ㅅㅂ", "ㅆㅂ", "ㅅㅂㄹ", "병신", "븅신", "빙신", "ㅂㅅ", "등신", "좆", "존나", "졸라", "ㅈㄴ",
    "개새", "개색", "개세", "새끼", "색기", "쌔끼", "ㅅㄲ", "지랄", "ㅈㄹ", "미친", "미친놈", "미친년", "ㅁㅊ", "닥쳐", "꺼져", "엿먹", "염병", "호로", "후레",
    "니애미", "니엄마", "느금", "애미", "애비", "니미", "엠창", "썅", "쌍년", "쌍놈", "년아", "놈아", "걸레", "창녀", "섹스", "보지", "자지", "씹", "딸딸",
    "한남", "김치녀", "된장녀", "틀딱", "급식충", "맘충", "장애새", "정신병", "찐따", "찌질", "뒤져", "뒤질", "죽어", "자살", "살인",
    "운영자", "관리자", "admin", "운영진",
    "fuck", "fuk", "shit", "bitch", "btch", "sex", "dick", "pussy", "asshole", "cunt", "nigg", "bastard", "slut", "whore", "porn", "retard",
)
LEET = str.maketrans("013457@$", "oieastas")


def nick_problem(name):
    """쓸 수 없는 닉네임이면 까닭을, 괜찮으면 빈 글자를 돌려줍니다."""
    if not 2 <= len(name) <= 12:
        return "닉네임은 2자 이상 12자 이하로 적어 주세요."
    if not re.fullmatch(r"[가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 _\-]+", name):
        return "한글, 영문, 숫자, 띄어쓰기, _ - 만 쓸 수 있어요."
    flat = re.sub(r"[^가-힣ㄱ-ㅎㅏ-ㅣa-z]", "", name.lower().translate(LEET))
    if any(word in flat for word in BANNED):
        return "쓸 수 없는 말이 들어 있어요. 다른 닉네임을 적어 주세요."
    return ""


def max_metro_score(level):
    """METRO-MAN에서 level단계까지 갔을 때 나올 수 있는 점수의 넉넉한 상한.
    k단계를 마치면 도착 300+100×(k-1)점에 하트 최대 150점, 시간 점수를 받으므로 시간 점수를 150점으로 잡아 더합니다."""
    cleared = level - 1
    return cleared * 600 + 50 * cleared * (cleared - 1)


def min_crossy_seconds(stations):
    """CROSSY METRO에서 그 역 수를 지나는 데 걸리는 가장 짧은 시간(초). 2칸 뛰기 한 번이 0.34초라 역마다 0.3초로 잡고,
    게임이 초를 반올림해 보내므로 0.5초를 뺍니다."""
    return stations * 0.3 - 0.5
