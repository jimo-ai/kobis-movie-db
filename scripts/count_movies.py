"""
[2단계] 수집 대상 영화 목록 만들기

1단계에서 받은 날짜별 박스오피스 파일 730개를 모두 읽어서,
TOP10에 한 번이라도 오른 영화를 중복 없이 모은다 (결과: 587편).
결과는 data/movie_codes.json으로 저장하며, 3단계(상세정보 수집)가 이 목록을 사용한다.

개봉일 기준으로 '최근 2년 개봉작 / 그 이전 개봉작 / 개봉일 없음'이 각각 몇 편인지도 출력한다.

- 이 파일도 수집 과정을 보여 주기 위한 것이며, 프로그램 실행에는 다시 실행할 필요가 없다.
  (다시 실행하려면 1단계에서 받은 data/boxoffice 폴더가 필요하다.)
"""
import json
from datetime import date, timedelta
from pathlib import Path

files = sorted(Path("data/boxoffice").glob("*.json"))   # 날짜순으로 정렬된 파일 목록

movies = {}      # 영화코드 -> 정보 (같은 영화는 한 번만 담김)
empty_days = 0   # 영화가 한 편도 없던 날

for p in files:
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    # JSON 안에서 그날의 순위 목록(최대 10편)을 꺼낸다
    items = data["boxOfficeResult"]["dailyBoxOfficeList"]
    if not items:
        empty_days += 1
    for m in items:
        cd = m["movieCd"]
        if cd not in movies:   # 처음 보는 영화만 추가 → 여러 날 오른 영화도 한 번만 담긴다
            movies[cd] = {
                "movieNm": m["movieNm"],
                "openDt": m["openDt"].strip(),  # 예: 2026-09-23
                "first_seen": p.stem,           # 처음 순위에 오른 날짜
            }

# 최근 2년 기준일 (날짜 문자열은 'YYYY-MM-DD' 형식이라 그대로 비교 가능)
# 오늘 날짜 기준이라, 수집일(2026-10-29)이 아닌 날 실행하면 세 그룹의 편수가 보고서와 조금 다를 수 있다
cutoff = (date.today() - timedelta(days=730)).isoformat()

# 개봉일을 기준으로 세 그룹으로 나눠 개수를 확인한다 (보고서 2.2에 쓴 숫자)
recent = {cd: v for cd, v in movies.items() if v["openDt"] and v["openDt"] >= cutoff}
older = {cd: v for cd, v in movies.items() if v["openDt"] and v["openDt"] < cutoff}
no_date = {cd: v for cd, v in movies.items() if not v["openDt"]}

print(f"읽은 파일 수: {len(files)}  (영화 없는 날: {empty_days})")
print(f"고유 영화 수 전체: {len(movies)}")
print(f"  - 개봉일이 {cutoff} 이후 (최근 2년 개봉작): {len(recent)}")
print(f"  - 그 이전 개봉작(재개봉·장기상영 등): {len(older)}")
print(f"  - 개봉일 정보 없음: {len(no_date)}")

print("\n[오래된 개봉작 예시 5개]")
for cd, v in sorted(older.items(), key=lambda x: x[1]["openDt"])[:5]:
    print(cd, v["movieNm"], v["openDt"], "처음 등장:", v["first_seen"])

# 다음 단계(상세정보 수집)에서 쓸 영화 목록 저장
with open("data/movie_codes.json", "w", encoding="utf-8") as f:
    json.dump(movies, f, ensure_ascii=False, indent=2)
print("\ndata/movie_codes.json 저장 완료")
