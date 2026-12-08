"""
[점검 1] 영화 상세정보 데이터 살펴보기

DB 설계 전에 영화 587편의 상세정보를 읽어 빈 값, 목록 개수, 감독 겸 배우 수 등을 확인한다.
여기서 나온 숫자를 NULL 허용, 관계 참여, 키 결정의 근거로 사용했다 (보고서 2.2, 3장, 7장).

- DB에는 아무것도 쓰지 않고 화면에 출력만 한다.
- 설계 과정을 보여 주기 위한 것이며, 프로그램 실행에는 다시 실행할 필요가 없다.
"""
import json
from collections import Counter, defaultdict   # Counter: 개수 세기, defaultdict: 기본값이 있는 사전
from pathlib import Path

# 모든 상세정보 파일을 읽어 영화 정보(movieInfo)만 목록에 담는다
movies = []
for p in sorted(Path("data/movieinfo").glob("*.json")):
    with open(p, encoding="utf-8") as f:
        movies.append(json.load(f)["movieInfoResult"]["movieInfo"])

n = len(movies)
print(f"영화 수: {n}\n")

# 1. 기본 항목의 빈 값
print("[1] 빈 값 개수")
for field in ["movieNmEn", "showTm", "prdtYear", "openDt", "typeNm", "prdtStatNm"]:
    # 값이 없거나 공백뿐이면 빈 값으로 센다
    empty = sum(1 for m in movies if not str(m.get(field, "")).strip())
    print(f"  {field}: {empty}")

# 2. 목록형 항목: 영화당 개수 분포
print("\n[2] 영화당 항목 개수 (최소 / 최대 / 0개인 영화 수)")
for field in ["nations", "genres", "directors", "actors", "companys", "audits", "staffs"]:
    counts = [len(m.get(field, [])) for m in movies]
    zero = sum(1 for c in counts if c == 0)   # 0개인 영화가 있으면 '선택 참여'가 된다
    print(f"  {field}: {min(counts)} / {max(counts)} / {zero}편")

# 3. 장르, 국가
for field, name_key in [("genres", "genreNm"), ("nations", "nationNm")]:
    c = Counter(x[name_key] for m in movies for x in m.get(field, []))
    print(f"\n[3] {field}: 종류 {len(c)}개, 상위 8개")
    print("  ", c.most_common(8))

# 4. 관람등급 (영화당 1개인지 확인)
grades = Counter(a["watchGradeNm"] for m in movies for a in m.get("audits", []))
print("\n[4] 관람등급 종류:", dict(grades))

# 5. 회사: 코드가 같으면 이름도 항상 같은지 확인
names_by_cd = defaultdict(set)   # 회사코드 -> 그 코드에 붙은 회사명들의 집합
part_counter = Counter()
for m in movies:
    for c in m.get("companys", []):
        names_by_cd[c["companyCd"]].add(c["companyNm"])
        part_counter[c["companyPartNm"]] += 1
# 이름이 2개 이상인 코드가 있으면 '회사코드 → 회사명'이 성립하지 않는다 (결과: 0건)
conflict = {cd: v for cd, v in names_by_cd.items() if len(v) > 1}
print(f"\n[5] 회사: 고유 코드 {len(names_by_cd)}개, 코드 하나에 이름이 여러 개인 경우 {len(conflict)}건")
print("  구분(제작사/배급사 등):", dict(part_counter))
if conflict:
    print("  충돌 예시:", list(conflict.items())[:3])

# 6. 인물: 이름이 겹치는 정도
dir_names = Counter(d["peopleNm"] for m in movies for d in m.get("directors", []))
act_names = Counter(a["peopleNm"] for m in movies for a in m.get("actors", []))
print(f"\n[6] 감독: 등장 {sum(dir_names.values())}건, 고유 이름 {len(dir_names)}명")
print(f"    배우: 등장 {sum(act_names.values())}건, 고유 이름 {len(act_names)}명")
# 두 집합의 교집합(&) = 감독 목록과 배우 목록에 모두 있는 이름 (결과: 29명)
print(f"    감독이면서 배우로도 나온 이름: {len(set(dir_names) & set(act_names))}명")

# 같은 한글 이름에 영문 이름이 여러 개 붙는지 확인 → 영문명을 쓰지 않기로 한 근거 (결과: 14건)
en_by_name = defaultdict(set)
for m in movies:
    for x in m.get("directors", []) + m.get("actors", []):
        if x.get("peopleNmEn"):
            en_by_name[x["peopleNm"]].add(x["peopleNmEn"])
multi_en = {k: v for k, v in en_by_name.items() if len(v) > 1}
print(f"    같은 한글 이름에 영문명이 여러 개 붙은 경우: {len(multi_en)}건")
print("    예시:", list(multi_en.items())[:5])

# 7. 배역명이 채워진 비율 → 배역명(cast_nm)은 NULL 허용으로 결정
cast_filled = sum(1 for m in movies for a in m.get("actors", []) if a.get("cast"))
cast_total = sum(len(m.get("actors", [])) for m in movies)
print(f"\n[7] 배우 배역명이 채워진 비율: {cast_filled}/{cast_total}")

# 8. 스태프 역할 종류
roles = Counter(s["staffRoleNm"] for m in movies for s in m.get("staffs", []))
print(f"\n[8] 스태프: 총 {sum(roles.values())}건, 역할 종류 {len(roles)}개, 상위 12개")
print("  ", roles.most_common(12))
