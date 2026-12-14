import { useSearchParams } from "react-router-dom";
import { useApi } from "../api.jsx";

// 지연·무정차 알림: 서버의 /api/alerts(서울교통공사 지하철알림정보를 5분마다 확인)를 받아 보여 줍니다.
// 홈 상단 알림 띠(AlertBanner)와 경로 결과의 내 경로 알림(RouteAlerts) 두 곳에 씁니다. 알림이 없으면 아무것도 보이지 않습니다.
// 시연용: 주소에 ?at=2026-09-22T21:30 이 붙었을 때만 그 시각 기준의 지난 알림을 받고, "지난 알림 예시"라고 밝힙니다.

const KIND_COLOR = { 무정차: "#FF2E97", 지연: "#FF9F45" };

// 역 이름 비교용: "자양(뚝섬한강공원)" → "자양", "서울역" → "서울"
const bare = (name) => String(name).replace(/\(.*\)/, "").replace(/역$/, "").trim();

// 서버 시각은 한국 시각(예: 2026-11-20T06:36:11+09:00)이라 글자를 그대로 잘라 씁니다. → "11/20 06:36"
const when = (iso) => (iso ? `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))} ${iso.slice(11, 16)}` : "");

// 주소의 ?at= (형식이 맞을 때만). 없으면 빈 글자 → 지금 알림
export function useDemoAt() {
  const [params] = useSearchParams();
  const at = params.get("at") || "";
  return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(at) ? at : "";
}

// 기준 시각이 붙은 알림 받기. 시연이 아니면 예전과 똑같이 /api/alerts만 부릅니다.
function useAlerts() {
  const at = useDemoAt();
  return useApi("/api/alerts", at ? { at } : {}).data;
}

// 시연 표시: "지난 알림 예시 (9월 22일 21:30 기준)"
function DemoTag({ at }) {
  return (
    <p className="w-fit rounded-md border-2 border-dashed border-[#22E5FF] px-3 py-1 text-[14px] font-black text-[#22E5FF]">
      지난 알림 예시 ({Number(at.slice(5, 7))}월 {Number(at.slice(8, 10))}일 {at.slice(11, 16)} 기준)
    </p>
  );
}

// 내 경로에 걸리는 알림만 고릅니다.
// - 알림에 역이 있으면: 내 경로의 같은 노선이 그 역을 지날 때
// - 역이 없는 노선(노선 전체 알림, 또는 역을 알 수 없는 노선): 내 경로가 그 노선을 탈 때
export function routeAlerts(alerts, route) {
  const lines = new Set(route.legs.map((l) => l.line));
  const stops = new Set(
    [...route.segments.map((s) => s.station), ...route.missing, ...route.legs.flatMap((l) => [l.from, l.to])].map(bare),
  );
  return alerts.filter((a) => {
    const placed = new Set(a.stations.map((s) => s.line));
    const atStop = a.stations.some((s) => lines.has(s.line) && stops.has(bare(s.name)));
    const lineWide = a.lines.some((l) => !placed.has(l) && lines.has(l));
    return atStop || lineWide;
  });
}

function KindBadge({ kind }) {
  return (
    <span className="shrink-0 rounded-md px-2 py-0.5 text-[13px] font-black text-[#0A0B1E]" style={{ background: KIND_COLOR[kind] || "#A9A6D6" }}>
      {kind}
    </span>
  );
}

// 알림을 어디서 언제 받았는지. 서버가 새로 받지 못했으면 마지막으로 받은 시각을 밝힙니다.
function SourceNote({ data }) {
  if (data.at) {
    return <p className="text-[13px] leading-relaxed text-[#A9A6D6]">서울교통공사 지하철알림정보의 지난 알림을 그 시각 기준으로 다시 보여 주는 예시입니다. 지금 일어나는 일이 아닙니다.</p>;
  }
  return (
    <p className="text-[13px] leading-relaxed text-[#A9A6D6]">
      서울교통공사 지하철알림정보 ·{" "}
      {data.ok ? "5분마다 새로 확인합니다." : `${when(data.updated_at)}에 받은 알림입니다. 지금은 새로 받지 못했습니다.`}
    </p>
  );
}

// 홈 상단 알림 띠: 지금 있는 지연·무정차 알림을 3개까지 보여 줍니다.
export function AlertBanner() {
  const data = useAlerts();
  const list = data?.alerts || [];
  if (list.length === 0) return null;
  return (
    <section aria-label="지하철 지연·무정차 알림" className="flex flex-col gap-2 rounded-2xl border border-[#FF9F45]/60 bg-[#9A2E08]/25 px-4 py-3">
      {data.at && <DemoTag at={data.at} />}
      <ul className="flex flex-col gap-2">
        {list.slice(0, 3).map((a) => (
          <li key={`${a.occurred_at}-${a.title}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[15px]">
            <KindBadge kind={a.kind} />
            <span className="font-bold text-[#FFD9C7]">{a.title}</span>
            <span className="text-[13px] tabular-nums text-[#A9A6D6]">{when(a.occurred_at)}</span>
          </li>
        ))}
      </ul>
      {list.length > 3 && <p className="text-[13px] text-[#A9A6D6]">외 {list.length - 3}건</p>}
      <SourceNote data={data} />
    </section>
  );
}

// 경로 결과: 고른 경로의 노선·역에 걸리는 알림만 보여 줍니다.
export function RouteAlerts({ route }) {
  const data = useAlerts();
  if (!data) return null;
  const mine = routeAlerts(data.alerts, route);
  if (mine.length === 0) {
    // 알림을 받지 못했는데 "알림 없음"처럼 보이지 않게, 확인하지 못했다는 것만 알립니다.
    return data.ok ? null : <p className="text-[13px] text-[#A9A6D6]">지연·무정차 알림을 지금 확인하지 못했습니다.</p>;
  }
  return (
    <section role="alert" className="flex flex-col gap-3 rounded-2xl border border-[#FF9F45]/60 bg-[#9A2E08]/25 p-5 md:p-6">
      {data.at && <DemoTag at={data.at} />}
      <h3 className="text-[18px] font-black">이 경로에 운행 알림이 있습니다</h3>
      <ul className="flex flex-col gap-3">
        {mine.map((a) => (
          <li key={`${a.occurred_at}-${a.title}`} className="flex flex-col gap-1">
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <KindBadge kind={a.kind} />
              <span className="text-[15px] font-bold text-[#FFD9C7]">{a.title}</span>
              <span className="text-[13px] tabular-nums text-[#A9A6D6]">{when(a.occurred_at)}</span>
            </span>
            {a.content && <span className="whitespace-pre-line text-[14px] leading-relaxed text-[#A9A6D6]">{a.content}</span>}
          </li>
        ))}
      </ul>
      <SourceNote data={data} />
    </section>
  );
}
