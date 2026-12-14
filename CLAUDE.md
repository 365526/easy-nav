# easy-nav 작업 규칙

지하철 경로를 소요 시간과 혼잡도로 비교하는 웹 서비스 "빨리 갈까, 편하게 갈까?" (수업 팀 프로젝트).
개발은 시스템 구현 담당 한 명이 맡고, 다른 역할(기획 및 발표 · 자료 조사 · 사용성 검증)은 의견을 냄.

## 구조
- frontend: React(Vite) → Vercel / backend: FastAPI → Render(무료, 15분 쉬면 잠듦) / DB: Supabase(PostgreSQL)
- 미니게임: frontend/public/game/index.html (CROSSY METRO), frontend/public/game/metro-man/index.html (METRO-MAN)
- 자세한 설명은 README.md, backend/docs/API.md, backend/docs/DB_TABLES.md를 먼저 볼 것. 필요한 파일만 열기.

## 꼭 지킬 것
- 커밋·푸시·PR은 사용자가 요청할 때만. 작업은 feature/ 브랜치에서.
- 커밋에서 빼기: .env, .env.local
- 운영 DB(Supabase)에는 직접 SQL을 실행하거나 데이터를 쓰지 말 것. SQL은 보여 주기만 하고 실행은 사용자가 함. 시험은 로컬 임시 DB로.
- 요청에 없는 기능은 넣지 말고, 필요해 보이면 끝에 제안만.
- 서버와 화면이 같은 식을 쓰는 곳은 함께 고치기:
  - 경로 점수: backend/route_logic.py의 rank_routes ↔ frontend/src/components/route/routeUtils.js의 rerank
  - 초성 검색: backend/main.py의 matches_choseong ↔ frontend/src/components/route/stationSearch.js
- 혼잡도 자료를 바꾸면 backend/scripts/make_stations.py를 다시 실행해 frontend/src/data/stations.json 갱신.
- 게임 난이도는 "가혹해도 공정하게": 어느 단계에서도 통과 가능, 위험 요소는 미리 보이게.

## 확인(검증) 범위
- 기본: 프론트엔드는 `npm run build`, 백엔드는 바꾼 함수의 핵심 경우만.
- 테스트 파일을 새로 만들거나 브라우저 자동 검사를 돌리는 건 요청에 있을 때만.
- 브라우저로 직접 보지 않았으면 "직접 보지 않음"이라고 밝히기.

## 개발 기록 (frontend/src/data/devlog.js)
- 새 기록은 맨 위. 날짜는 커밋한 날(YYYY-MM-DD).
- title은 짧은 명사구(예: "역 이름 초성 검색"). items는 2~3개, 각 1~2문장.
- "무엇을 발견해 어떻게 고쳤는지"를 사용자 눈높이로. 세부 규칙·수치는 PR에 쓰고 기록에는 빼기.
- 다른 역할의 의견이면 밝히기(예: "사용성 검증 담당자의 의견으로"). 교수님 피드백은 원칙만 받은 경우 구체적 방법을 교수님이 제시한 것처럼 쓰지 않기.
- 정거장·단계·초 같은 수치는 넣지 않기.
- pr: PR 번호. 아직 없으면 줄을 빼고, 번호가 나오면 추가.

## PR 형식
- 제목: `feat: …` 또는 `fix: …` (한 줄 한국어)
- 본문:
  ```
  ## 변경 내용
  - 묶음별 글머리표 (필요하면 들여쓴 하위 항목)

  ## 확인 사항
  - [x] 한 것
  - [ ] 병합 뒤 Render(서버)·Vercel(화면) 배포 확인 등 아직 안 한 것
  ```

## 보고 방식
- 한국어, 짧게. "바꾼 것 / 확인한 것 / 알아 둘 것(정해 줄 것)" 순서.
- 파일은 경로 링크로, 코드 전체를 다시 붙이지 말 것.

## 작업 환경 메모 (Windows)
- 생성형 AI API 연결의 SSL 문제는 검사를 끄지 말고 truststore(Windows 인증서 저장소)로 해결.
- 애플리케이션 제어 정책 때문에 가상환경의 pip.exe가 막힐 수 있음 → `python -m pip` 사용.
