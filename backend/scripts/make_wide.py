"""서울교통공사 지하철혼잡도정보 xlsx(평일·토요일·일요일 시트)를 예전 CSV와 같은 모양으로 바꿉니다. (워크북 12)

- 시트 이름을 '구분' 열로, '05:30~06:00' 같은 열 이름을 '5시30분'으로 바꿉니다.
- 값은 소수 첫째 자리까지 반올림합니다(예전 CSV와 같음). 0.04 같은 아주 작은 값이 0.0으로 DB에 들어가는 것을 막습니다.
- 결과: data/congestion.csv (cp949). 이어서 make_long.py → load_db.py를 실행합니다.

backend 폴더에서: python scripts/make_wide.py data/서울교통공사_지하철혼잡도정보_20260930.xlsx
"""
import re
import sys

import pandas as pd

if len(sys.argv) != 2:
    raise SystemExit("사용법: python scripts/make_wide.py data/<혼잡도 xlsx 파일>")


def slot_label(header):
    """'05:30~06:00' → '5시30분', '24:00~24:30' → '00시00분' (칸의 시작 시각)"""
    hour, minute = map(int, re.match(r"(\d+):(\d+)", header).groups())
    hour %= 24
    return f"{'00' if hour == 0 else hour}시{minute:02d}분"


sheets = pd.read_excel(sys.argv[1], sheet_name=None)   # {"평일": 표, "토요일": 표, "일요일": 표}
frames = []
for day_type, table in sheets.items():
    slots = [c for c in table.columns if re.match(r"\d+:\d+~", str(c))]
    table = table[["호선", "역번호", "역명", "상하구분"] + slots].copy()
    table[slots] = table[slots].apply(pd.to_numeric).round(1)
    table = table.rename(columns={c: slot_label(c) for c in slots})
    table.insert(0, "구분", day_type)
    frames.append(table)

wide = pd.concat(frames, ignore_index=True)
wide.to_csv("data/congestion.csv", index=False, encoding="cp949")
print("행:", len(wide), "| 시간대 칸:", wide.shape[1] - 5)
print("요일:", list(sheets), "| 역번호:", wide["역번호"].nunique())

