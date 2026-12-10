"""혼잡도 파일(congestion.csv)에서 화면의 역 검색에 쓸 역 목록을 만듭니다.

- 서버가 잠들어 있어도 역을 찾을 수 있게, 화면이 이 목록을 직접 가지고 있습니다(StationInput.jsx).
- 역번호 하나에 이름이 둘이면 짧은 이름을 씁니다(load_db.py와 같음). 9000번대(지선·특수 승강장)는 뺍니다.
- 혼잡도 자료를 새로 바꾸면(make_wide.py) 이 파일도 다시 실행합니다.
- 결과: frontend/src/data/stations.json

backend 폴더에서: python scripts/make_stations.py
"""
import csv
import json

INPUT = "data/congestion.csv"
OUTPUT = "../frontend/src/data/stations.json"

stations = {}   # 역번호 → {station_no, line, name}
with open(INPUT, encoding="cp949", newline="") as f:
    for row in csv.DictReader(f):
        number, name = int(row["역번호"]), row["역명"].strip()
        if number >= 9000:
            continue
        if number not in stations or len(name) < len(stations[number]["name"]):
            stations[number] = {"station_no": number, "line": row["호선"].strip(), "name": name}

# 서버의 /stations와 같은 순서: 이름순, 이름이 같으면 호선순
rows = sorted(stations.values(), key=lambda s: (s["name"], s["line"]))
with open(OUTPUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("[\n" + ",\n".join("  " + json.dumps(s, ensure_ascii=False) for s in rows) + "\n]\n")
print("역:", len(rows), "| 이름:", len({s["name"] for s in rows}))
