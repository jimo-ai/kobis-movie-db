"""
[점검 2] 키로 쓸 값이 정말 유일한지 확인

기본키를 정하기 전에 실제 데이터에서 중복을 확인한다 (보고서 3.3, 7장).
  [1] 심의번호가 영화마다 고유한가? (0건 → audit_no를 기본키로)
  [2] 한 영화에 같은 인물이 같은 역할로 두 번 나오는가? (12건 → 적재할 때 합침)
  [3] 한 영화에 같은 (회사, 구분)이 두 번 나오는가? (movie_company 기본키 확인)

- DB에는 아무것도 쓰지 않고 화면에 출력만 한다.
- 설계 과정을 보여 주기 위한 것이며, 프로그램 실행에는 다시 실행할 필요가 없다.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

movies = []
for p in sorted(Path("data/movieinfo").glob("*.json")):
    with open(p, encoding="utf-8") as f:
        movies.append(json.load(f)["movieInfoResult"]["movieInfo"])

# 1. 심의번호가 영화마다 고유한가?
movies_by_audit = defaultdict(set)   # 심의번호 -> 그 번호를 쓰는 영화코드들의 집합
empty_audit_no = 0
for m in movies:
    for a in m.get("audits", []):
        no = a.get("auditNo", "").strip()
        if not no:
            empty_audit_no += 1
        else:
            movies_by_audit[no].add(m["movieCd"])
# 한 심의번호를 영화 2편 이상이 쓰면 심의번호만으로는 키가 될 수 없다
shared = {k: v for k, v in movies_by_audit.items() if len(v) > 1}
print(f"[1] 심의번호 {len(movies_by_audit)}종, 빈 번호 {empty_audit_no}건")
print(f"    여러 영화가 같은 심의번호를 쓰는 경우: {len(shared)}건")
if shared:
    print("    예시:", list(shared.items())[:3])

# 2. 한 영화 안에서 같은 (이름, 역할)이 중복되는가?
dup_cnt = 0
for m in movies:
    for key in ["directors", "actors"]:
        names = [x["peopleNm"] for x in m.get(key, [])]
        # 같은 이름이 c번 나오면 (c - 1)번이 중복이다
        dup_cnt += sum(c - 1 for c in Counter(names).values() if c > 1)
print(f"\n[2] 한 영화 안에서 같은 이름이 같은 역할로 중복 등장: {dup_cnt}건")

# 3. 한 영화 안에서 같은 (회사, 구분)이 중복되는가?
dup_co = 0
for m in movies:
    keys = [(c["companyCd"], c["companyPartNm"]) for c in m.get("companys", [])]
    dup_co += sum(c - 1 for c in Counter(keys).values() if c > 1)
print(f"[3] 한 영화 안에서 같은 (회사, 구분)이 중복: {dup_co}건")
