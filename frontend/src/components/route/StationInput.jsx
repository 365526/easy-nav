import { useEffect, useImperativeHandle, useRef, useState } from "react";
import STATIONS from "../../data/stations.json";
import { hasChoseong, sameName, searchStations } from "./stationSearch.js";

// 역 이름 입력 칸: 글자(초성도 가능)를 넣으면 화면이 가진 역 목록(stations.json)에서 찾아 추천 목록을 보여 줍니다.
//  서버에 묻지 않으므로 서버가 잠들어 있어도 바로 찾습니다.
//  예: ㅅㄷㄹ → 신도림, 강ㄴ → 강남. 브라우저 기본 목록(datalist)은 입력한 글자와 이름이 달라 초성 검색을 걸러 내므로,
//  입력 칸 아래에 직접 만든 목록을 두고 눌러서 고르게 했습니다.
// onPicked: 키보드 Enter로 역을 정했을 때만 부릅니다(마우스·터치는 아님).
// ref: 바깥에서 ref.current.focusClosed()를 부르면 추천 목록을 열지 않고 이 칸에 포커스를 줍니다.
export default function StationInput({ id, label, value, onChange, onPicked, ref, placeholder = "역 이름" }) {
  const [open, setOpen] = useState(false);
  // 고른 항목: 키보드(↓↑)와 마우스가 함께 씁니다. 어떤 검색어에서 골랐는지도 적어 두어, 검색어가 바뀌면 저절로 풀립니다.
  const [pick, setPick] = useState({ keyword: "", index: -1 });
  const listRef = useRef(null);
  const inputRef = useRef(null);
  const blurTimer = useRef(0);
  useImperativeHandle(ref, () => ({
    focusClosed() {
      inputRef.current.focus();
      setOpen(false); // 포커스를 받으며 열린 목록을 바로 닫습니다. 한꺼번에 처리되어 화면에는 나타나지 않습니다.
    },
  }), []);
  const keyword = value.trim();
  const found = searchStations(STATIONS, keyword);
  // 환승역은 호선마다 한 줄씩 나오므로 이름으로 묶습니다. 예: 사당 → 2호선 · 4호선
  const names = {};
  for (const s of found) (names[s.name] ||= []).push(s.line);
  const entries = Object.entries(names);
  // 이미 이름을 끝까지 쓴 경우(목록에 그 이름 하나뿐)에는 목록을 닫습니다.
  const done = entries.length === 1 && entries[0][0] === keyword;
  const show = open && keyword !== "" && entries.length > 0 && !done;
  // 초성은 역 이름과 똑같을 수 없으므로, 초성이 섞인 입력에는 안내 문구를 보이지 않습니다.
  const showNote = !hasChoseong(keyword) && !entries.some(([name]) => sameName(name, keyword));
  const active = show && pick.keyword === keyword ? pick.index : -1; // -1: 고른 항목 없음
  const setActive = (index) => setPick({ keyword, index });

  // 고른 항목이 목록 밖에 있으면 보이는 곳까지 스크롤합니다.
  useEffect(() => {
    if (active >= 0) listRef.current?.children[active]?.scrollIntoView({ block: "nearest" });
  }, [active]);

  function close() {
    setOpen(false);
    setActive(-1);
  }

  function choose(name) {
    onChange(name);
    close();
  }

  function onKeyDown(e) {
    // 한글을 조합하는 중의 키(글자를 확정하는 Enter 등)는 입력기가 쓰는 것이므로 건드리지 않습니다.
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    if (e.key === "ArrowDown" && !show) {
      e.preventDefault();
      setOpen(true);
    } else if (!show) {
      // 목록이 닫혀 있을 때의 Enter: 이미 역 이름이 다 들어 있으면 다음 칸으로 넘어가고, 아니면 원래대로 폼을 제출합니다.
      if (e.key === "Enter" && entries.some(([name]) => name === keyword)) {
        e.preventDefault();
        onPicked?.();
      }
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((active + 1) % entries.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive(active <= 0 ? entries.length - 1 : active - 1);
    } else if (e.key === "Enter") {
      e.preventDefault(); // 역을 고르는 Enter가 폼까지 제출하지 않게 합니다.
      // 고른 항목이 없으면 목록의 첫 역: 입력값과 이름이 똑같은 역이 있으면 그 역이 맨 위에 있습니다(stationSearch.js).
      choose(entries[Math.max(active, 0)][0]);
      onPicked?.();
    } else if (e.key === "Escape") {
      e.preventDefault();
      close();
    }
  }

  return (
    <div className="relative flex min-w-0 flex-col gap-2">
      <label htmlFor={id} className="text-[15px] font-bold">{label}</label>
      <input
        ref={inputRef}
        id={id}
        role="combobox"
        aria-expanded={show}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `${id}-option-${active}` : undefined}
        value={value}
        onChange={(e) => {
          onChange(e.target.value);
          setOpen(true);
          setPick({ keyword: "", index: -1 });
        }}
        onKeyDown={onKeyDown}
        onFocus={() => {
          clearTimeout(blurTimer.current); // 곧바로 돌아왔을 때 예전 타이머가 새로 연 목록을 닫지 않게 합니다.
          setOpen(true);
        }}
        onBlur={() => (blurTimer.current = setTimeout(close, 150))} // 목록을 누르는 동안 닫히지 않게 잠깐 기다립니다.
        placeholder={placeholder}
        autoComplete="off"
        required
        className="min-h-[48px] w-full min-w-0 rounded-xl border border-[#2C2366] bg-[#0A0B1E] px-4 text-[17px] font-bold text-white placeholder:font-normal placeholder:text-[#6E6A9E] focus:border-[#22E5FF] focus:outline-none"
      />
      {show && (
        <div className="absolute left-0 right-0 top-full z-20 mt-1 overflow-hidden rounded-xl border border-[#2C2366] bg-[#120E2E] shadow-[0_8px_24px_rgba(0,0,0,.5)]">
          <ul ref={listRef} id={`${id}-list`} role="listbox" className="max-h-60 overflow-y-auto py-1">
            {entries.map(([name, lines], i) => (
              <li
                key={name}
                id={`${id}-option-${i}`}
                role="option"
                aria-selected={i === active}
                // 키보드로 스크롤할 때 가만히 있는 마우스 밑의 항목이 골라지지 않게, 실제로 움직였을 때만 고릅니다.
                onMouseMove={(e) => (e.movementX || e.movementY) && i !== active && setActive(i)}
              >
                <button
                  type="button"
                  tabIndex={-1}
                  onClick={() => choose(name)}
                  className={`flex min-h-[44px] w-full items-center justify-between gap-3 px-4 text-left text-[16px] font-bold text-white ${i === active ? "bg-[#2C2366]" : ""}`}
                >
                  <span>{name}</span>
                  <span className="text-[13px] font-normal text-[#A9A6D6]">{lines.join(" · ")}</span>
                </button>
              </li>
            ))}
          </ul>
          {showNote && (
            <p className="border-t border-[#2C2366] px-4 py-2 text-[13px] text-[#A9A6D6]">1~8호선 서울교통공사 구간 역만 찾을 수 있어요</p>
          )}
        </div>
      )}
    </div>
  );
}

