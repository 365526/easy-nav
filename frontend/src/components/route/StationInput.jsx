import { useState } from "react";
import { useApi } from "../../api.jsx";

// 역 이름 입력 칸: 글자(초성도 가능)를 넣으면 서버의 역 검색(/stations)으로 추천 목록을 보여 줍니다.
//  예: ㅅㄷㄹ → 신도림, 강ㄴ → 강남. 브라우저 기본 목록(datalist)은 입력한 글자와 이름이 달라 초성 검색을 걸러 내므로,
//  입력 칸 아래에 직접 만든 목록을 두고 눌러서 고르게 했습니다.
export default function StationInput({ id, label, value, onChange, placeholder = "역 이름" }) {
  const [focused, setFocused] = useState(false);
  const keyword = value.trim();
  const { data } = useApi(keyword ? "/stations" : null, { keyword });
  // 환승역은 호선마다 한 줄씩 오므로 이름으로 묶습니다. 예: 사당 → 2호선 · 4호선
  const names = {};
  for (const s of data || []) (names[s.name] ||= []).push(s.line);
  const entries = Object.entries(names);
  // 이미 이름을 끝까지 쓴 경우(목록에 그 이름 하나뿐)에는 목록을 닫습니다.
  const done = entries.length === 1 && entries[0][0] === keyword;
  const show = focused && keyword !== "" && entries.length > 0 && !done;

  return (
    <div className="relative flex min-w-0 flex-col gap-2">
      <label htmlFor={id} className="text-[15px] font-bold">{label}</label>
      <input
        id={id}
        role="combobox"
        aria-expanded={show}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onFocus={() => setFocused(true)}
        onBlur={() => setTimeout(() => setFocused(false), 150)} // 목록을 누르는 동안 닫히지 않게 잠깐 기다립니다.
        placeholder={placeholder}
        autoComplete="off"
        required
        className="min-h-[48px] w-full min-w-0 rounded-xl border border-[#2C2366] bg-[#0A0B1E] px-4 text-[17px] font-bold text-white placeholder:font-normal placeholder:text-[#6E6A9E] focus:border-[#22E5FF] focus:outline-none"
      />
      {show && (
        <ul
          id={`${id}-list`}
          role="listbox"
          className="absolute left-0 right-0 top-full z-20 mt-1 max-h-60 overflow-y-auto rounded-xl border border-[#2C2366] bg-[#120E2E] py-1 shadow-[0_8px_24px_rgba(0,0,0,.5)]"
        >
          {entries.map(([name, lines]) => (
            <li key={name} role="option" aria-selected={name === keyword}>
              <button
                type="button"
                onClick={() => {
                  onChange(name);
                  setFocused(false);
                }}
                className="flex min-h-[44px] w-full items-center justify-between gap-3 px-4 text-left text-[16px] font-bold text-white hover:bg-[#2C2366]"
              >
                <span>{name}</span>
                <span className="text-[13px] font-normal text-[#A9A6D6]">{lines.join(" · ")}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

