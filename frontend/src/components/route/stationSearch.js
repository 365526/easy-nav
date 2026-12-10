// 역 이름 검색 (backend/main.py의 matches_choseong과 같은 방식)
// 검색어의 초성 글자(ㄱㄴㄷ…)는 역 이름 글자의 첫 자음과 비교하고, 나머지 글자는 그대로 비교합니다.
const CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";

function firstConsonant(ch) {
  const code = ch.charCodeAt(0) - 0xac00; // 한글 완성형('가'~'힣')이면 첫 자음 번호가 나옵니다.
  return code >= 0 && code < 11172 ? CHOSEONG[Math.floor(code / 588)] : ch;
}

// 초성 글자(ㄱㄴㄷ…)가 하나라도 섞여 있는지 봅니다.
export function hasChoseong(keyword) {
  return [...keyword].some((ch) => CHOSEONG.includes(ch));
}

export function matchesChoseong(name, keyword) {
  for (let start = 0; start + keyword.length <= name.length; start++) {
    const same = [...keyword].every((k, i) => {
      const c = name[start + i];
      return k === c || (CHOSEONG.includes(k) && k === firstConsonant(c));
    });
    if (same) return true;
  }
  return false;
}

// 검색어와 이름이 똑같은 역인지 봅니다. 끝에 '역'을 빼고 쓴 이름도 똑같은 것으로 칩니다.
//  2: 글자까지 똑같음(산성 → 산성), 1: '역'을 붙이면 똑같음(서울 → 서울역), 0: 다름
export function sameName(name, keyword) {
  return name === keyword ? 2 : name === `${keyword}역` ? 1 : 0;
}

// 검색어에 맞는 역을 서버의 /stations처럼 20개까지 돌려줍니다. 검색어와 이름이 똑같은 역은 맨 위에 둡니다.
export function searchStations(stations, keyword) {
  if (!keyword) return [];
  return stations
    .filter((s) => matchesChoseong(s.name, keyword))
    .sort((a, b) => sameName(b.name, keyword) - sameName(a.name, keyword))
    .slice(0, 20);
}
