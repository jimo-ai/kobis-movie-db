"""
[4단계] JSON → MySQL 적재

수집한 JSON 파일(영화 상세정보 587개, 박스오피스 730개)을 읽어 kobis_movie의 11개 테이블에 넣는다.
적재하면서 공백 제거, 빈 값 → NULL, 날짜 형식 변환, 한 영화 안의 중복 합치기를 한다 (보고서 2.2, 8.3).

- 적재 결과는 kobis_movie_dump.sql에 모두 들어 있으므로, 이 파일은 적재 과정을 보여 주기 위한 것이며
  프로그램 실행(덤프 복원 → app.py)에는 다시 실행할 필요가 없다.
- 다시 실행하려면 테이블 11개, 수집한 data 폴더, mysql_pw.txt(MySQL 비밀번호)가 필요하다.
  처음에 모든 테이블을 비우고 넣으므로 여러 번 실행해도 중복되지 않는다.
"""
import json
import re                                # 정규식: 날짜 문자열에서 숫자만 남길 때 사용
from datetime import datetime
from pathlib import Path

import pymysql                           # 파이썬에서 MySQL에 접속하는 라이브러리

# 비밀번호는 코드에 쓰지 않고 별도 파일에서 읽는다 (제출 파일에는 포함하지 않음)
with open("mysql_pw.txt") as f:
    PW = f.read().strip()

# MySQL 접속: 내 컴퓨터(127.0.0.1)의 3306 포트, root 계정, kobis_movie 데이터베이스
# charset="utf8mb4": 한글이 깨지지 않게 주고받는다
conn = pymysql.connect(host="127.0.0.1", port=3306, user="root", password=PW,
                       database="kobis_movie", charset="utf8mb4")
cur = conn.cursor()   # SQL을 실행하는 도구(커서)


def clean(v):
    """앞뒤 공백을 지우고, 비어 있으면 None(NULL)로"""
    v = (v or "").strip()
    return v if v else None


def to_int(v):
    """숫자로 바꿀 수 있으면 정수로, 아니면 None(NULL)으로 (예: 상영시간이 빈 값인 경우)"""
    try:
        return int(str(v).strip())
    except ValueError:
        return None


def to_date(v):
    """'20250903' 또는 '2025-09-03' → '2025-09-03', 비었거나 이상하면 None"""
    d = re.sub(r"\D", "", str(v or ""))   # 숫자가 아닌 글자(-)를 모두 지운다
    try:
        return datetime.strptime(d, "%Y%m%d").date().isoformat() if len(d) == 8 else None
    except ValueError:
        return None


# ---------- 0. 기존 데이터 비우기 (다시 실행해도 중복되지 않게) ----------
TABLES = ["boxoffice_daily", "audit", "movie_company", "company", "movie_person",
          "person", "movie_nation", "nation", "movie_genre", "genre", "movie"]
# 외래키 검사를 잠시 끄고 비운 뒤 다시 켠다 (서로 참조하는 테이블을 순서 걱정 없이 비우기 위해)
cur.execute("SET FOREIGN_KEY_CHECKS=0")
for t in TABLES:
    cur.execute(f"TRUNCATE TABLE {t}")   # 테이블의 모든 행 삭제
cur.execute("SET FOREIGN_KEY_CHECKS=1")

# ---------- 1. 원본 JSON 읽기 ----------
movies = []
for p in sorted(Path("data/movieinfo").glob("*.json")):
    with open(p, encoding="utf-8") as f:
        movies.append(json.load(f)["movieInfoResult"]["movieInfo"])

# ---------- 2. movie ----------
# 영화 한 편 = movie 한 행. 다른 테이블이 movie를 참조하므로 가장 먼저 넣는다
# executemany: 같은 INSERT를 여러 행에 한 번에 실행, %s 자리에 값이 순서대로 들어간다
cur.executemany(
    "INSERT INTO movie (movie_cd, title, title_en, show_tm, prdt_year, open_dt, type_nm) "
    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
    [(m["movieCd"], m["movieNm"].strip(), clean(m.get("movieNmEn")),
      to_int(m.get("showTm")), to_int(m.get("prdtYear")),
      to_date(m.get("openDt")), m["typeNm"]) for m in movies])


# ---------- 3. 이름 목록 테이블(genre, nation, person) 공통 처리 ----------
def load_lookup(table, id_col, nm_col, names):
    """이름들을 넣고, {이름: 번호} 사전을 돌려줌"""
    # INSERT IGNORE: 이미 있는 이름(UNIQUE 위반)은 오류 없이 건너뛴다 → 이름은 한 번만 저장
    cur.executemany(f"INSERT IGNORE INTO {table} ({nm_col}) VALUES (%s)",
                    [(n,) for n in sorted(names)])
    # AUTO_INCREMENT로 자동 부여된 번호를 다시 읽어 와서 '이름 → 번호' 사전을 만든다
    # casefold(): 대소문자를 구분하지 않고 찾기 위해 소문자로 맞춘다 (MySQL 비교 방식과 맞춤)
    cur.execute(f"SELECT {id_col}, {nm_col} FROM {table}")
    return {nm.casefold(): i for i, nm in cur.fetchall()}


# genre / movie_genre
# 모든 영화의 장르 이름을 집합(set)으로 모은다 → 중복이 자동으로 사라진다. None(빈 값)은 뺀다
genre_names = {clean(g["genreNm"]) for m in movies for g in m.get("genres", [])} - {None}
genre_id = load_lookup("genre", "genre_id", "genre_nm", genre_names)
# 연결 테이블에는 장르 이름 대신 번호(genre_id)를 넣는다
cur.executemany(
    "INSERT IGNORE INTO movie_genre (movie_cd, genre_id) VALUES (%s,%s)",
    [(m["movieCd"], genre_id[clean(g["genreNm"]).casefold()])
     for m in movies for g in m.get("genres", []) if clean(g["genreNm"])])

# nation / movie_nation (장르와 같은 방식)
nation_names = {clean(n["nationNm"]) for m in movies for n in m.get("nations", [])} - {None}
nation_id = load_lookup("nation", "nation_id", "nation_nm", nation_names)
cur.executemany(
    "INSERT IGNORE INTO movie_nation (movie_cd, nation_id) VALUES (%s,%s)",
    [(m["movieCd"], nation_id[clean(n["nationNm"]).casefold()])
     for m in movies for n in m.get("nations", []) if clean(n["nationNm"])])

# person / movie_person (감독, 배우)
# 감독 목록과 배우 목록의 이름을 하나로 모은다 → 감독이면서 배우인 사람도 person에는 한 번만 저장
people_names = set()
for m in movies:
    for key in ("directors", "actors"):
        for x in m.get(key, []):
            if clean(x.get("peopleNm")):
                people_names.add(clean(x["peopleNm"]))
person_id = load_lookup("person", "person_id", "person_nm", people_names)

mp = {}  # (영화, 인물, 역할) -> 배역명 (같은 키가 두 번 나오면 한 건으로 합침)
for m in movies:
    for role, key in (("감독", "directors"), ("배우", "actors")):
        for x in m.get(key, []):
            nm = clean(x.get("peopleNm"))
            if not nm:
                continue
            k = (m["movieCd"], person_id[nm.casefold()], role)   # movie_person의 기본키와 같은 조합
            # 배역명은 배우일 때만 저장하고, 칸 크기(100자)에 맞춰 자른다. 감독은 None(NULL)
            cast = clean(x.get("cast"))[:100] if role == "배우" and clean(x.get("cast")) else None
            # 처음 나온 키이거나, 먼저 들어간 값이 빈 배역명이면 지금 값으로 채운다 (중복 12건 처리)
            if k not in mp or (mp[k] is None and cast):
                mp[k] = cast
cur.executemany(
    "INSERT INTO movie_person (movie_cd, person_id, role_type, cast_nm) VALUES (%s,%s,%s,%s)",
    [(k[0], k[1], k[2], v) for k, v in mp.items()])

# company / movie_company
# companies: 회사코드 -> 회사명 (사전이라 같은 회사는 한 번만), mc: (영화, 회사, 구분) 집합 (중복 자동 제거)
companies, mc = {}, set()
for m in movies:
    for c in m.get("companys", []):
        cd, nm, part = clean(c.get("companyCd")), clean(c.get("companyNm")), clean(c.get("companyPartNm"))
        if cd and nm and part:   # 세 값이 모두 있을 때만 저장
            companies[cd] = nm
            mc.add((m["movieCd"], cd, part))
cur.executemany("INSERT INTO company (company_cd, company_nm) VALUES (%s,%s)", list(companies.items()))
cur.executemany("INSERT INTO movie_company (movie_cd, company_cd, part_nm) VALUES (%s,%s,%s)", sorted(mc))

# audit
# 심의번호 -> (심의번호, 영화코드, 관람등급). 영화코드를 함께 넣어 '영화–심의(1:N)' 관계를 외래키로 표현
audits = {}
for m in movies:
    for a in m.get("audits", []):
        no, grade = clean(a.get("auditNo")), clean(a.get("watchGradeNm"))
        if no and grade:
            audits[no] = (no, m["movieCd"], grade)
cur.executemany("INSERT INTO audit (audit_no, movie_cd, watch_grade_nm) VALUES (%s,%s,%s)",
                list(audits.values()))

# ---------- 4. boxoffice_daily ----------
# 날짜별 파일 730개 × 하루 10편 = 7,300행
bo_rows = []
for p in sorted(Path("data/boxoffice").glob("*.json")):
    with open(p, encoding="utf-8") as f:
        items = json.load(f)["boxOfficeResult"]["dailyBoxOfficeList"]
    target_dt = to_date(p.stem)   # 파일 이름 '20260501' → 날짜 '2026-05-01'
    for x in items:
        # 원본은 숫자도 글자("120000")로 오므로 int()로 숫자로 바꾼다
        bo_rows.append((target_dt, x["movieCd"], int(x["rank"]), int(x["salesAmt"]),
                        int(x["audiCnt"]), int(x["salesAcc"]), int(x["audiAcc"]),
                        int(x["scrnCnt"]), int(x["showCnt"])))
cur.executemany(
    "INSERT INTO boxoffice_daily (target_dt, movie_cd, rank_no, sales_amt, audi_cnt, "
    "sales_acc, audi_acc, scrn_cnt, show_cnt) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", bo_rows)

conn.commit()   # 지금까지의 INSERT를 실제로 DB에 확정 저장한다 (이게 없으면 저장되지 않음)

# ---------- 5. 결과 확인 ----------
print("적재 완료. 테이블별 행 수:")
for t in reversed(TABLES):
    cur.execute(f"SELECT COUNT(*) FROM {t}")
    print(f"  {t}: {cur.fetchone()[0]}")
conn.close()   # DB 연결 종료
