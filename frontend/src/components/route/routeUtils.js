// 경로 찾기 화면에서 쓰는 계산 도구

export const DAYS = ["평일", "토요일", "일요일"];

// 노선 색 (서울 지하철 공식 색). 1~8호선 밖은 회색입니다.
const LINE_COLORS = {
  "1호선": "#0052A4", "2호선": "#00A84D", "3호선": "#EF7C1C", "4호선": "#00A5DE",
  "5호선": "#996CAC", "6호선": "#CD7C2F", "7호선": "#747F00", "8호선": "#E6186C",
};
export const lineColor = (line) => LINE_COLORS[line] || "#8A86B8";

// 혼잡도(%) → 5단계 (backend의 congestion_level.py와 같은 기준)
export const toLevel = (v) => (v <= 34 ? 1 : v <= 60 ? 2 : v <= 90 ? 3 : v <= 120 ? 4 : 5);

// 받침이 있으면 "을", 없으면 "를"을 붙입니다. 예: 사당을, 교대를
export function objectJosa(word) {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  return word + (code >= 0 && code <= 11171 && code % 28 !== 0 ? "을" : "를");
}

// 고른 요일 구분에 맞는 가장 가까운 날짜(오늘 포함)를 "2026-10-22"처럼 만듭니다.
// 최단경로 API는 날짜별 시간표로 경로를 찾기 때문에, 평일이면 평일 날짜를 넣어야 합니다.
export function nextDate(dayType, from = new Date()) {
  for (let i = 0; i < 7; i++) {
    const d = new Date(from.getFullYear(), from.getMonth(), from.getDate() + i);
    const w = d.getDay();
    const match = dayType === "토요일" ? w === 6 : dayType === "일요일" ? w === 0 : w >= 1 && w <= 5;
    if (match) {
      const mm = String(d.getMonth() + 1).padStart(2, "0");
      const dd = String(d.getDate()).padStart(2, "0");
      return `${d.getFullYear()}-${mm}-${dd}`;
    }
  }
  return "";
}

// "08:30"에 분을 더해 "08:57"처럼 돌려줍니다.
export function addMinutes(clock, minutes) {
  const [h, m] = clock.split(":").map(Number);
  const total = (((h * 60 + m + Math.round(minutes)) % 1440) + 1440) % 1440;
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

// 환승 벌점과 기준 (backend의 route_logic.py와 같은 값)
const TRANSFER_PENALTY = 4; // 환승 1회당 더하는 분
const REPEAT_LINE_PENALTY = 3; // 이미 탄 노선에 다시 탈 때 1회당 더하는 분
const TOO_MANY_TRANSFERS = 3; // 환승이 이 횟수 이상이면 참고용 (가장 빠른 길은 예외)

// 유효 소요 시간 = 소요 시간 + 환승 벌점 + 같은 노선에 다시 타는 벌점
export function effectiveMinutes(c) {
  const repeats = c.lines.length - new Set(c.lines).size;
  return c.total_minutes + TRANSFER_PENALTY * c.transfers + REPEAT_LINE_PENALTY * repeats;
}

// 추천 1위가 환승이 적은 덕분에 빠른 길을 앞질렀으면 몇 회 적은지, 아니면 0을 돌려줍니다.
// 환승 벌점을 빼고 같은 슬라이더 위치에서 다시 매긴 점수로는 빠른 길이 앞서거나 같을 때만 '환승 덕분'으로 봅니다.
function fewerTransfers(withScore, timeWeight) {
  const top = withScore[0];
  const fastest = withScore.find((c) => c.tags.includes("빠른 길"));
  if (!fastest || top === fastest || top.too_many_transfers) return 0;
  const fewer = fastest.transfers - top.transfers;
  if (fewer <= 0 || top.score >= fastest.score) return 0;
  const bestMinutes = Math.min(...withScore.map((c) => c.total_minutes));
  const bestCongestion = Math.min(...withScore.map((c) => c.average.congestion));
  const plain = (c) => timeWeight * (c.total_minutes / bestMinutes) + (1 - timeWeight) * (c.average.congestion / bestCongestion);
  return plain(fastest) <= plain(top) ? fewer : 0;
}

// 슬라이더를 움직일 때 서버에 다시 묻지 않고 화면에서 점수를 다시 매깁니다.
// 서버(route_logic.py의 rank_routes)와 같은 식입니다.
//   점수 = 시간 가중치 × (유효 소요 시간 ÷ 가장 짧은 유효 소요 시간) + (1 − 시간 가중치) × (평균 혼잡도 ÷ 가장 낮은 평균 혼잡도)
// 환승 3회 이상인 후보는 점수와 상관없이 뒤로 보내고(빠른 길은 예외),
// 혼잡도 자료가 없는 후보(average: null)는 점수를 매기지 않고 맨 뒤에 둡니다.
export function rerank(candidates, timeWeight) {
  const all = candidates.map((c) => ({
    ...c,
    key: c.avoid ?? "fastest",
    score: null,
    too_many_transfers: c.transfers >= TOO_MANY_TRANSFERS && !c.tags.includes("빠른 길"),
  }));
  const scored = all.filter((c) => c.average);
  const unscored = all.filter((c) => !c.average); // 서버가 이미 순서를 정해 둔 그대로 둡니다.
  const bestMinutes = Math.min(...scored.map(effectiveMinutes));
  const bestCongestion = Math.min(...scored.map((c) => c.average.congestion));
  const withScore = scored
    .map((c) => ({
      ...c,
      score: timeWeight * (effectiveMinutes(c) / bestMinutes) + (1 - timeWeight) * (c.average.congestion / bestCongestion),
    }))
    .sort((a, b) => a.too_many_transfers - b.too_many_transfers || a.score - b.score);
  if (withScore.length > 0) withScore[0].fewer_transfers = fewerTransfers(withScore, timeWeight);
  return [...withScore, ...unscored];
}
