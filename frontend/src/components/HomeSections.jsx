import { useState } from "react";
import { Link } from "react-router-dom";
import LevelBadge, { People } from "./LevelBadge.jsx";
import { API_URL } from "../api.jsx";
import { DATA_FACT, ROADMAP } from "../data/site.js";
import { DEVLOG } from "../data/devlog.js";
import Phrases from "./Phrases.jsx";

// 홈 화면의 구역 제목: 모든 구역이 같은 모양을 쓰도록 한 곳에 둡니다.
export function SectionTitle({ eyebrow, title, text }) {
  return (
    <div className="mb-6">
      <p className="text-[15px] font-bold tracking-[.14em] text-[#22E5FF]">{eyebrow}</p>
      <h2 className="mt-2 text-[28px] font-black leading-tight md:text-[36px]"><Phrases text={title} /></h2>
      {text && <p className="mt-3 max-w-[720px] text-[16px] leading-relaxed text-[#A9A6D6]">{text}</p>}
    </div>
  );
}

const card = "rounded-2xl border border-[#2C2366] bg-[#120E2E] p-6";

// 1. 실제 데이터 한 장면
export function DataFact() {
  return (
    <section>
      <SectionTitle eyebrow="왜 필요할까" title="가장 붐비는 순간은/이 정도입니다" />
      <div className={`${card} grid items-center gap-6 md:grid-cols-[auto_1fr] md:p-8`}>
        <p className="text-[64px] font-black leading-none tabular-nums text-[#FF2E97] md:text-[88px]">{DATA_FACT.value}%</p>
        <div>
          <p className="text-[20px] font-black">{DATA_FACT.label}</p>
          <div className="mt-3 flex flex-wrap items-center gap-3"><LevelBadge lv={5} /><People n={5} size={16} /></div>
          <p className="mt-3 text-[15px] leading-relaxed text-[#A9A6D6]">{DATA_FACT.note}</p>
        </div>
      </div>
    </section>
  );
}

// 3. 작동 방식 3단계
const STEPS = [
  { title: "출발·도착·시각 입력", text: "어디서 어디로, 언제 나설지만 넣습니다." },
  { title: "구간별 혼잡도 계산", text: "경로의 역마다 공공데이터 혼잡도를 찾아 평균과 최댓값을 구하고 5단계로 바꿉니다." },
  { title: "빠른 길과 편한 길 비교", text: "소요 시간과 혼잡도를 함께 보여 주고, 고르는 것은 사용자가 합니다." },
];
export function HowItWorks() {
  return (
    <section>
      <SectionTitle eyebrow="작동 방식" title="계산은 데이터로,/안내는 AI로" />
      <ol className="grid gap-4 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.title} className={card}>
            <span className="grid h-9 w-9 place-items-center rounded-full bg-[#22E5FF] text-[16px] font-black text-[#0A0B1E]">{i + 1}</span>
            <h3 className="mt-4 text-[19px] font-black">{s.title}</h3>
            <p className="mt-2 text-[15px] leading-relaxed text-[#A9A6D6]">{s.text}</p>
          </li>
        ))}
      </ol>
      <p className={`${card} mt-4 text-[15px] leading-relaxed text-[#A9A6D6]`}>
        <strong className="text-[#39FFB0]">AI 안내 도우미</strong>는 빠른하차정보·교통약자이용정보에서 찾은 자료만 근거로 답하고,
        자료에 없는 내용은 지어내지 않고 못 찾았다고 알립니다. 경로의 시간과 혼잡도는 모두 공공데이터로 계산한 값입니다.
      </p>
    </section>
  );
}

// 4. 데이터 출처와 한계
export function SourcesLimits() {
  return (
    <section>
      <SectionTitle eyebrow="데이터와 한계" title="어떤 자료로,/어디까지 알 수 있을까" />
      <div className="grid gap-4 md:grid-cols-2">
      <div className={card}>
        <h3 className="text-[19px] font-black">사용하는 공공데이터</h3>
        <ul className="mt-3 list-disc pl-5 text-[15px] leading-relaxed text-[#A9A6D6]">
          <li>서울교통공사 지하철혼잡도정보 (1~8호선, 30분 단위)</li>
          <li>서울교통공사 최단경로이동정보 Open API</li>
          <li>서울교통공사 지하철알림정보 Open API (지연·무정차 알림)</li>
          <li>서울교통공사 빠른하차정보·교통약자이용정보 Open API (AI 안내 도우미 근거)</li>
          <li>역 정보, 역간 소요시간, 환승 소요시간 자료</li>
        </ul>
      </div>
      <div className={card}>
        <h3 className="text-[19px] font-black">미리 알려 드릴 한계</h3>
        <ul className="mt-3 list-disc pl-5 text-[15px] leading-relaxed text-[#A9A6D6]">
          <li>분기 평균 통계로 계산한 예측이라 오늘의 실제 혼잡과 다를 수 있습니다.</li>
          <li>혼잡도 자료가 있는 1~8호선 구간만 계산합니다.</li>
          <li>지연·무정차 알림은 따로 보여 주지만, 혼잡도 계산에는 반영하지 않습니다.</li>
          <li>엘리베이터 가동 여부는 수시로 바뀌어 안내 도우미 답에 넣지 않습니다.</li>
        </ul>
      </div>
      </div>
    </section>
  );
}

// 5. 로드맵
const STATUS = {
  done: { label: "완료", color: "#39FFB0" },
  now: { label: "진행 중", color: "#22E5FF" },
  next: { label: "예정", color: "#A9A6D6" },
};
export function Roadmap() {
  return (
    <section>
      <SectionTitle eyebrow="로드맵" title="지금 만들고 있습니다" />
      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {ROADMAP.map((r) => (
          <li key={r.title} className={`${card} flex items-center gap-4 py-5`}>
            <span className="whitespace-nowrap rounded-full px-3 py-1 text-[13px] font-bold"
              style={{ color: STATUS[r.status].color, boxShadow: `inset 0 0 0 1.5px ${STATUS[r.status].color}` }}>
              {STATUS[r.status].label}
            </span>
            <span className="text-[16px] font-bold">{r.title}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

// 6. 개발 기록 요약 (최근 3개)
export function RecentLog() {
  return (
    <section>
      <SectionTitle eyebrow="개발 기록" title="최근에 한 일" />
      <ul className="grid gap-4 md:grid-cols-3">
        {DEVLOG.slice(0, 3).map((d) => (
          <li key={d.date + d.title} className={card}>
            <p className="text-[14px] font-bold text-[#A9A6D6]">{d.date}</p>
            <h3 className="mt-1 text-[18px] font-black">{d.title}</h3>
            <p className="mt-2 text-[15px] leading-relaxed text-[#A9A6D6]">{d.items[0]}</p>
          </li>
        ))}
      </ul>
      <Link to="/log" className="mt-4 inline-flex min-h-[44px] items-center text-[15px] font-bold text-[#22E5FF]">개발 기록 전체 보기 →</Link>
    </section>
  );
}

// 7. 의견 받기: 사이트 안 폼으로 서버(POST /api/feedback)에 보냅니다.
const FEEDBACK_KINDS = ["불편한 점", "제안", "오류"];
const FEEDBACK_MAX = 1000;

// 연속 제출을 막는 데만 쓰는 무작위 기기 번호. 서버는 이 번호를 저장하지 않습니다.
function deviceId() {
  const key = "easynav-feedback-device";
  try {
    let id = localStorage.getItem(key);
    if (!id) {
      id = (crypto.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`).replace(/[^A-Za-z0-9_-]/g, "");
      localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return `tmp-${Date.now()}`; // 저장소를 쓸 수 없는 브라우저
  }
}

export function Feedback() {
  const [kind, setKind] = useState(FEEDBACK_KINDS[0]);
  const [content, setContent] = useState("");
  const [website, setWebsite] = useState(""); // 사람에게는 보이지 않는 칸(honeypot)
  const [state, setState] = useState({ status: "idle", message: "" }); // idle · sending · sent · error

  async function submit(e) {
    e.preventDefault();
    if (!content.trim()) {
      setState({ status: "error", message: "의견 내용을 적어 주세요." });
      return;
    }
    setState({ status: "sending", message: "" });
    try {
      const res = await fetch(`${API_URL}/api/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind, content, website, device: deviceId(), page: window.location.pathname + window.location.search }),
      });
      if (!res.ok) {
        const detail = await res.json().then((d) => (typeof d.detail === "string" ? d.detail : ""), () => "");
        throw new Error(detail || `서버가 ${res.status} 오류를 돌려줬습니다.`);
      }
      setContent("");
      setState({ status: "sent", message: "의견을 받았어요. 고맙습니다! 고친 내용은 개발 기록에 남길게요." });
    } catch (err) {
      // 실패하면 적은 내용은 그대로 두고 까닭만 알립니다.
      const message = err instanceof TypeError ? "서버에 연결하지 못했어요." : err.message;
      setState({ status: "error", message: `${message} 적은 내용은 그대로 있으니 잠시 뒤 다시 보내 주세요.` });
    }
  }

  const sending = state.status === "sending";
  return (
    <section className={`${card} flex flex-col gap-5 md:p-8`}>
      <div>
        <h2 className="text-[24px] font-black"><Phrases text="써 보고/불편한 점을 알려 주세요" /></h2>
        <p className="mt-2 text-[15px] text-[#A9A6D6]">받은 의견은 개발 기록에 남기고, 고친 내용을 함께 적습니다.</p>
      </div>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-[15px] font-bold">종류</legend>
          <div className="grid grid-cols-3 gap-2">
            {FEEDBACK_KINDS.map((k) => (
              <button
                key={k}
                type="button"
                aria-pressed={kind === k}
                onClick={() => setKind(k)}
                className={`min-h-[44px] rounded-xl border text-[15px] font-bold ${
                  kind === k ? "border-[#FF2E97] bg-[#FF2E97] text-[#0A0B1E]" : "border-[#2C2366] text-[#A9A6D6] hover:text-white"
                }`}
              >
                {k}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="flex flex-col gap-2">
          <span className="flex items-baseline justify-between gap-2">
            <span className="text-[15px] font-bold">내용</span>
            <span className="text-[13px] tabular-nums text-[#A9A6D6]">{content.length} / {FEEDBACK_MAX}</span>
          </span>
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            maxLength={FEEDBACK_MAX}
            rows={4}
            placeholder="예: 경로 결과에서 환승역이 잘 안 보여요."
            className="rounded-xl border border-[#2C2366] bg-[#0A0B1E] px-4 py-3 text-[16px] leading-relaxed text-white placeholder:text-[#6B6799] focus:border-[#22E5FF] focus:outline-none"
          />
          <span className="text-[13px] text-[#A9A6D6]">이름, 연락처 같은 개인 정보는 적지 말아 주세요.</span>
        </label>
        {/* 자동 프로그램만 채우는 칸: 화면과 화면 낭독기에서 숨깁니다. */}
        <input type="text" name="website" value={website} onChange={(e) => setWebsite(e.target.value)}
          tabIndex={-1} autoComplete="off" aria-hidden="true" className="absolute -left-[9999px] h-px w-px opacity-0" />
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <button type="submit" disabled={sending}
            className="inline-flex min-h-[48px] items-center justify-center whitespace-nowrap rounded-full bg-[#FF2E97] px-7 text-[17px] font-bold text-[#0A0B1E] disabled:opacity-60">
            {sending ? "보내는 중…" : "의견 보내기"}
          </button>
          <p role="status" aria-live="polite" className={`text-[15px] leading-relaxed ${state.status === "error" ? "text-[#FF7AB8]" : state.status === "sent" ? "text-[#39FFB0]" : "text-[#A9A6D6]"}`}>
            {sending ? "서버가 잠들어 있으면 1분 정도 걸릴 수 있어요." : state.message}
          </p>
        </div>
      </form>
    </section>
  );
}
