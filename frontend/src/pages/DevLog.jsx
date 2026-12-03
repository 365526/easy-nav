import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import { DEVLOG } from "../data/devlog.js";
import { ROLES } from "../data/roles.js";
import Phrases from "../components/Phrases.jsx";

// GitHub 저장소 주소: 기록에 pr 번호가 있으면 Pull Request 링크를 붙입니다.
//  pr: 3 처럼 하나만 적거나, pr: [5, 6, 7] 처럼 여러 개를 적을 수 있습니다.
const REPO = "https://github.com/365526/easy-nav";
const WEEKDAY = ["일", "월", "화", "수", "목", "금", "토"];
const dayName = (date) => WEEKDAY[new Date(`${date}T00:00:00`).getDay()];

// 기록 문장 속 "자료 조사 담당자"처럼 쓴 말에 그 역할의 색을 입힙니다(roles.js의 word + " 담당자").
const ROLE_COLOR = Object.fromEntries(ROLES.map((r) => [`${r.word} 담당자`, r.color]));
const ROLE_WORD = new RegExp(`(${ROLES.map((r) => `${r.word} 담당자`).join("|")})`);
function Roles({ text }) {
  return text.split(ROLE_WORD).map((part, i) =>
    i % 2 ? <b key={i} style={{ color: ROLE_COLOR[part] }}>{part}</b> : part,
  );
}

// 기록 문장 속 {#FF2E97}처럼 쓴 색 코드는 작은 색상표 네모와 코드로 보여 줍니다.
function Item({ text }) {
  return text.split(/\{(#[0-9A-Fa-f]{6})\}/).map((part, i) =>
    i % 2 ? (
      <span key={i} className="inline-flex items-center gap-1 whitespace-nowrap align-middle">
        <span aria-hidden="true" className="inline-block h-3.5 w-3.5 rounded-[3px] ring-1 ring-white/30" style={{ background: part }} />
        <code className="text-[14px] text-[#F2F4FF]">{part}</code>
      </span>
    ) : (
      <Fragment key={i}><Roles text={part} /></Fragment>
    ),
  );
}

// 맨 위 역할 배지: 휴대폰처럼 좁은 화면에서는 네 칸 한 줄에 줄임 이름(short)으로(380px보다 좁으면 글자를 조금 더 작게),
//  sm(640px) 이상에서는 점과 함께 전체 이름(title)으로, "역할 소개 보기 →"까지 한 줄에 보여 줍니다.
function RoleBadges() {
  return (
    <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
      <ul className="grid grid-cols-4 gap-1.5 sm:flex sm:flex-wrap sm:gap-2">
        {ROLES.map((r) => (
          <li
            key={r.title}
            className="flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full py-1 text-[12px] font-bold min-[380px]:text-[13px] sm:px-3 sm:text-[14px]"
            style={{ color: r.color, boxShadow: `inset 0 0 0 1.5px ${r.color}`, background: `${r.color}1A` }}
          >
            <span aria-hidden="true" className="hidden h-2 w-2 rounded-full sm:inline-block" style={{ background: r.color }} />
            <span className="sm:hidden">{r.short}</span>
            <span className="hidden sm:inline">{r.title}</span>
          </li>
        ))}
      </ul>
      <p className="text-right">
        <Link to="/team" className="text-[14px] font-bold text-[#22E5FF] underline-offset-4 hover:underline">역할 소개 보기 →</Link>
      </p>
    </div>
  );
}

// 접어 둔 제목 줄에 보여 줄 역할 표시: 기록 문장에 "○○ 담당자"가 나온 역할만 골라 줄임 이름(short)으로 보입니다.
//  (개발은 시스템 구현 담당이 기본이라, 문장에 따로 적힌 역할만 표시됩니다.)
const rolesOf = (entry) => ROLES.filter((r) => entry.items.some((t) => t.includes(`${r.word} 담당자`)));

// 같은 날짜의 기록을 하나로 묶습니다.
//  devlog.js는 새 기록이 맨 위이므로 날짜는 최신순 그대로 두고,
//  하루 안에서는 먼저 한 작업이 위에 오도록 순서를 뒤집습니다.
function groupByDate(list) {
  const groups = [];
  for (const entry of list) {
    const last = groups[groups.length - 1];
    if (last && last.date === entry.date) last.entries.unshift(entry);
    else groups.push({ date: entry.date, entries: [entry] });
  }
  return groups;
}

export default function DevLog() {
  const groups = groupByDate(DEVLOG);
  // 처음에는 가장 최근 날짜의 기록(devlog.js 맨 위와 같은 날짜)을 모두 펼쳐 둡니다. 나머지는 제목만 보입니다.
  const [open, setOpen] = useState(() => new Set(DEVLOG.filter((e) => e.date === DEVLOG[0].date).map((e) => e.title)));
  const allOpen = open.size === DEVLOG.length;
  const toggle = (title) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(title)) next.delete(title);
      else next.add(title);
      return next;
    });
  const setAll = (on) => setOpen(on ? new Set(DEVLOG.map((e) => e.title)) : new Set());
  return (
    <div className="flex flex-col gap-8">
      <section>
        <p className="text-[15px] font-bold tracking-[.14em] text-[#22E5FF]">개발 기록</p>
        <h1 className="mt-2 text-[32px] font-black leading-tight md:text-[44px]"><Phrases text="어디까지/만들었을까" /></h1>
        <p className="mt-4 max-w-[720px] text-[17px] leading-relaxed text-[#A9A6D6]">
          개발은 시스템 구현 담당이 진행했고, 다른 역할의 일은 이름에 색을 넣어 표시했습니다.
        </p>
        <RoleBadges />
      </section>
      <div className="flex items-center justify-between gap-3">
        <p className="text-[14px] text-[#A9A6D6]">기록 {DEVLOG.length}개 · 제목을 누르면 내용이 펼쳐집니다</p>
        <button
          type="button"
          onClick={() => setAll(!allOpen)}
          className="min-h-[44px] whitespace-nowrap rounded-full px-4 text-[14px] font-bold text-[#22E5FF] ring-1 ring-[#22E5FF]/50 hover:bg-[#22E5FF]/10"
        >
          {allOpen ? "모두 접기" : "모두 펼치기"}
        </button>
      </div>
      <ol className="relative flex flex-col gap-10 border-l-2 border-[#2C2366] pl-6">
        {groups.map((group, gi) => {
          const latestDay = gi === 0; // 맨 위 날짜 = 가장 최근에 작업한 날, 그날 마지막 항목 = 최신 기록
          return (
            <li key={group.date} className="relative">
              {/* 날짜 점: 가장 최근 날짜만 분홍색 */}
              <span
                aria-hidden="true"
                className={`absolute -left-[33px] top-[3px] h-4 w-4 rounded-full border-2 border-[#0A0B1E] ${
                  latestDay ? "bg-[#FF2E97] shadow-[0_0_12px_#FF2E97]" : "bg-[#22E5FF]"
                }`}
              />
              <h2 className="text-[15px] font-bold text-[#A9A6D6]">
                <time dateTime={group.date}>{group.date} ({dayName(group.date)})</time>
              </h2>
              <ul className="mt-2 flex flex-col gap-2">
                {group.entries.map((entry, ei) => {
                  const isOpen = open.has(entry.title);
                  const panelId = `log-${DEVLOG.indexOf(entry)}`;
                  return (
                    <li key={entry.title}>
                      <h3 className="text-[20px] font-black">
                        <button
                          type="button"
                          onClick={() => toggle(entry.title)}
                          aria-expanded={isOpen}
                          aria-controls={panelId}
                          className="flex min-h-[44px] w-full items-center justify-between gap-3 text-left"
                        >
                          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                            {entry.title}
                            {rolesOf(entry).map((r) => (
                              <span
                                key={r.title}
                                className="whitespace-nowrap rounded-full px-2.5 py-0.5 text-[12px] font-bold"
                                style={{ color: r.color, boxShadow: `inset 0 0 0 1.5px ${r.color}`, background: `${r.color}1A` }}
                              >
                                {r.short}
                              </span>
                            ))}
                            {latestDay && ei === group.entries.length - 1 && (
                              <span className="rounded-full bg-[#FF2E97] px-2.5 py-0.5 text-[13px] font-bold text-[#0A0B1E]">최신</span>
                            )}
                          </span>
                          <span
                            aria-hidden="true"
                            className={`shrink-0 text-[18px] text-[#22E5FF] transition-transform ${isOpen ? "rotate-180" : ""}`}
                          >
                            ▾
                          </span>
                        </button>
                      </h3>
                      <div id={panelId} hidden={!isOpen}>
                        <ul className="list-disc pl-5 text-[15px] leading-relaxed text-[#A9A6D6]">
                          {entry.items.map((item) => <li key={item}><Item text={item} /></li>)}
                        </ul>
                        {[].concat(entry.pr ?? []).length > 0 && (
                          <p className="mt-2 flex flex-wrap gap-x-4">
                            {[].concat(entry.pr ?? []).map((n) => (
                              <a
                                key={n}
                                href={`${REPO}/pull/${n}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex min-h-[44px] items-center text-[14px] font-bold text-[#22E5FF] underline-offset-4 hover:underline"
                              >
                                PR #{n}
                              </a>
                            ))}
                          </p>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
