"""
KOBIS 박스오피스 DB — 영화 흥행·영화인 조회 웹 (Flask)

화면 구성
  /                    날짜별 박스오피스 (그날 TOP10, 전날 대비 순위 변동)
  /movies              ① 영화 검색          제목 일부, 장르, 국가
  /movie/<영화코드>     영화 상세            기본 정보, 장르·국가, 감독·배우, 회사, 심의, 일별 관객 그래프
  /people              ② 영화인 검색        이름 일부, 역할
  /person/<인물번호>    영화인 상세          참여 작품과 흥행 합계
  /stats               ③ 장르별 흥행 집계   기간, 국가 + 장르별·월별 그래프
  /ranking             ④ 영화 랭킹          최소 등재일수, 최고 순위, 정렬
  /person-stats        ⑤ 인물별 집계        역할, 최소 참여 작품 수

실행: python app.py → MySQL 비밀번호 입력 → http://127.0.0.1:5000

공통 방식: 입력한 조건만 WHERE(또는 HAVING)에 AND로 붙이고, 입력값은 %s 자리로 따로 넘긴다.
"""
import getpass
import os
from datetime import datetime, timedelta

from flask import Flask, abort, render_template, request

from db import query, query_one

app = Flask(__name__)


# ---------------- 화면에서 쓰는 작은 도구 ----------------
@app.template_filter("comma")
def comma(v):
    """1234567 → 1,234,567 (값이 없으면 -)"""
    if v is None:
        return "-"
    return f"{int(v):,}"


@app.template_filter("man")
def man(v):
    """관객수를 만 단위로 짧게: 16865820 → 1,687만"""
    if v is None:
        return "-"
    v = int(v)
    return f"{round(v / 10000):,}만" if v >= 10000 else f"{v:,}"


def to_int(v):
    """숫자로 바꿀 수 있으면 숫자, 아니면 None (빈 칸이나 이상한 입력은 무시)"""
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def dropdowns():
    """장르·국가 드롭다운 목록"""
    genres = query("SELECT genre_id, genre_nm FROM genre ORDER BY genre_nm")
    nations = query("SELECT nation_id, nation_nm FROM nation ORDER BY nation_nm")
    return genres, nations


# ================= 날짜별 박스오피스 (첫 화면) =================
@app.route("/")
def daily():
    span = query_one("SELECT MIN(target_dt) AS first, MAX(target_dt) AS last FROM boxoffice_daily")
    first, last = span["first"], span["last"]

    # 입력 날짜가 없거나 형식이 틀리거나 범위 밖이면 가장 최근 날짜를 보여 준다
    notice = None
    raw = request.args.get("date", "")
    try:
        day = datetime.strptime(raw, "%Y-%m-%d").date() if raw else last
    except ValueError:
        day, notice = last, "날짜 형식이 올바르지 않아 가장 최근 날짜를 보여 드려요."
    if day < first or day > last:
        notice = f"{first} ~ {last} 사이의 날짜만 볼 수 있어 가장 최근 날짜를 보여 드려요."
        day = last

    # 그날의 TOP10. 같은 테이블을 한 번 더 붙여(셀프 조인) 전날 순위를 함께 가져온다.
    # 전날 TOP10에 없던 영화는 LEFT JOIN 결과가 NULL → 화면에서 NEW로 표시
    # WHERE target_dt = ? ORDER BY rank_no 조회는 (target_dt, rank_no) 인덱스를 탄다
    rows = query("""
        SELECT b.rank_no, b.audi_cnt, b.audi_acc, b.sales_amt, b.scrn_cnt, b.show_cnt,
               m.movie_cd, m.title, m.open_dt,
               p.rank_no AS prev_rank
        FROM boxoffice_daily b
        JOIN movie m ON b.movie_cd = m.movie_cd
        LEFT JOIN boxoffice_daily p
               ON p.movie_cd = b.movie_cd
              AND p.target_dt = DATE_SUB(b.target_dt, INTERVAL 1 DAY)
        WHERE b.target_dt = %s
        ORDER BY b.rank_no, b.audi_cnt DESC
    """, [day])

    top_audi = max((r["audi_cnt"] for r in rows), default=1)
    total = sum(r["audi_cnt"] for r in rows)
    prev_day = day - timedelta(days=1) if day > first else None
    next_day = day + timedelta(days=1) if day < last else None
    return render_template("daily.html", rows=rows, day=day, first=first, last=last,
                           prev_day=prev_day, next_day=next_day, top_audi=top_audi,
                           total=total, notice=notice, is_first=(day == first))


# ================= ① 영화 검색 =================
@app.route("/movies")
def search_movies():
    title = request.args.get("title", "").strip()
    genre = request.args.get("genre", "")
    nation = request.args.get("nation", "")
    searched = bool(request.args)
    genres, nations = dropdowns()

    rows = []
    if searched:
        conditions, params = [], []
        if title:                                   # 제목 부분 일치
            conditions.append("m.title LIKE %s")
            params.append(f"%{title}%")
        if genre:                                   # 장르: EXISTS로 "이 영화에 그 장르가 있는가"만 확인
            conditions.append("EXISTS (SELECT 1 FROM movie_genre x "
                              "WHERE x.movie_cd = m.movie_cd AND x.genre_id = %s)")
            params.append(genre)
        if nation:                                  # 국가: 장르와 같은 방식
            conditions.append("EXISTS (SELECT 1 FROM movie_nation y "
                              "WHERE y.movie_cd = m.movie_cd AND y.nation_id = %s)")
            params.append(nation)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        # 영화 + 장르 + 국가 5개 테이블 JOIN → 영화별로 묶고 GROUP_CONCAT으로 한 칸에 모은다
        rows = query(f"""
            SELECT m.movie_cd, m.title, m.open_dt,
                   GROUP_CONCAT(DISTINCT g.genre_nm ORDER BY g.genre_nm SEPARATOR ', ') AS genres,
                   GROUP_CONCAT(DISTINCT n.nation_nm ORDER BY n.nation_nm SEPARATOR ', ') AS nations
            FROM movie m
            JOIN movie_genre mg ON m.movie_cd = mg.movie_cd
            JOIN genre g ON mg.genre_id = g.genre_id
            JOIN movie_nation mn ON m.movie_cd = mn.movie_cd
            JOIN nation n ON mn.nation_id = n.nation_id
            {where}
            GROUP BY m.movie_cd, m.title, m.open_dt
            ORDER BY m.open_dt DESC
            LIMIT 200
        """, params)

    return render_template("movies.html", title=title, genre=genre, nation=nation,
                           genres=genres, nations=nations, rows=rows, searched=searched)


# ================= 영화 상세 =================
@app.route("/movie/<movie_cd>")
def movie_detail(movie_cd):
    m = query_one("SELECT * FROM movie WHERE movie_cd = %s", [movie_cd])
    if m is None:
        abort(404)

    # 영화 한 편에 연결된 정보를 릴레이션마다 따로 조회한다 (교차 릴레이션을 거쳐 JOIN)
    genres = query("""SELECT g.genre_nm FROM movie_genre mg JOIN genre g ON mg.genre_id = g.genre_id
                      WHERE mg.movie_cd = %s ORDER BY g.genre_nm""", [movie_cd])
    nations = query("""SELECT n.nation_nm FROM movie_nation mn JOIN nation n ON mn.nation_id = n.nation_id
                       WHERE mn.movie_cd = %s ORDER BY n.nation_nm""", [movie_cd])
    people = query("""SELECT p.person_id, p.person_nm, mp.role_type, mp.cast_nm
                      FROM movie_person mp JOIN person p ON mp.person_id = p.person_id
                      WHERE mp.movie_cd = %s ORDER BY mp.role_type, p.person_nm""", [movie_cd])
    companies = query("""SELECT c.company_nm, mc.part_nm
                         FROM movie_company mc JOIN company c ON mc.company_cd = c.company_cd
                         WHERE mc.movie_cd = %s ORDER BY mc.part_nm, c.company_nm""", [movie_cd])
    audits = query("SELECT audit_no, watch_grade_nm FROM audit WHERE movie_cd = %s ORDER BY audit_no",
                   [movie_cd])
    series = query("""SELECT target_dt, rank_no, audi_cnt, audi_acc FROM boxoffice_daily
                      WHERE movie_cd = %s ORDER BY target_dt""", [movie_cd])

    # 흥행 요약: 등재일수(COUNT), 최고 순위(MIN), TOP10 관객 합계(SUM), KOBIS 누적 관객(MAX)
    summary = query_one("""
        SELECT COUNT(*) AS days, MIN(rank_no) AS best_rank, SUM(audi_cnt) AS audi_sum,
               MAX(audi_acc) AS audi_acc, MIN(target_dt) AS first_day, MAX(target_dt) AS last_day
        FROM boxoffice_daily WHERE movie_cd = %s""", [movie_cd])

    directors = [p for p in people if p["role_type"] == "감독"]
    actors = [p for p in people if p["role_type"] == "배우"]
    chart = {
        "labels": [str(r["target_dt"]) for r in series],
        "audi": [r["audi_cnt"] for r in series],
        "rank": [r["rank_no"] for r in series],
    }
    return render_template("movie_detail.html", m=m, genres=genres, nations=nations,
                           directors=directors, actors=actors, companies=companies,
                           audits=audits, summary=summary, chart=chart)


# ================= ② 영화인 검색 =================
@app.route("/people")
def search_people():
    name = request.args.get("name", "").strip()
    role = request.args.get("role", "")
    searched = bool(request.args)

    rows = []
    if searched:
        conditions, params = [], []
        if name:                                    # 이름 부분 일치
            conditions.append("p.person_nm LIKE %s")
            params.append(f"%{name}%")
        if role:                                    # 역할: 감독 또는 배우
            conditions.append("mp.role_type = %s")
            params.append(role)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        # person과 movie는 교차 릴레이션 movie_person을 사이에 두고 JOIN한다
        rows = query(f"""
            SELECT p.person_id, p.person_nm, mp.role_type, mp.cast_nm,
                   m.movie_cd, m.title, m.open_dt
            FROM person p
            JOIN movie_person mp ON p.person_id = mp.person_id
            JOIN movie m ON mp.movie_cd = m.movie_cd
            {where}
            ORDER BY p.person_nm, m.open_dt DESC
            LIMIT 300
        """, params)

    return render_template("people.html", name=name, role=role, rows=rows, searched=searched)


# ================= 영화인 상세 =================
@app.route("/person/<int:person_id>")
def person_detail(person_id):
    p = query_one("SELECT person_id, person_nm FROM person WHERE person_id = %s", [person_id])
    if p is None:
        abort(404)

    # 참여 작품별 한 줄. 감독 겸 배우면 역할을 한 칸에 모은다(GROUP_CONCAT).
    # 흥행 기록은 영화별로 먼저 집계한 서브쿼리(bo)와 JOIN해서, 역할이 두 줄이어도 관객수가 두 번 더해지지 않게 한다.
    films = query("""
        SELECT m.movie_cd, m.title, m.open_dt,
               GROUP_CONCAT(mp.role_type ORDER BY mp.role_type SEPARATOR ', ') AS roles,
               MAX(mp.cast_nm) AS cast_nm,
               bo.days, bo.best_rank, bo.audi_sum
        FROM movie_person mp
        JOIN movie m ON mp.movie_cd = m.movie_cd
        JOIN (SELECT movie_cd, COUNT(*) AS days, MIN(rank_no) AS best_rank, SUM(audi_cnt) AS audi_sum
                FROM boxoffice_daily GROUP BY movie_cd) bo ON bo.movie_cd = m.movie_cd
        WHERE mp.person_id = %s
        GROUP BY m.movie_cd, m.title, m.open_dt, bo.days, bo.best_rank, bo.audi_sum
        ORDER BY m.open_dt DESC
    """, [person_id])

    total = sum(f["audi_sum"] for f in films)
    as_director = sum(1 for f in films if "감독" in f["roles"])
    as_actor = sum(1 for f in films if "배우" in f["roles"])
    chart = {"labels": [f["title"] for f in reversed(films)],
             "audi": [int(f["audi_sum"]) for f in reversed(films)]}
    return render_template("person_detail.html", p=p, films=films, total=total,
                           as_director=as_director, as_actor=as_actor, chart=chart)


# ================= ③ 장르별 흥행 집계 + 그래프 =================
@app.route("/stats")
def stats():
    start = request.args.get("start", "")
    end = request.args.get("end", "")
    nation = request.args.get("nation", "")
    searched = bool(request.args)
    _, nations = dropdowns()

    rows, trend = [], None
    if searched:
        conditions, params = [], []
        if start:                                   # 기간: 줄 단위 조건이라 WHERE
            conditions.append("b.target_dt >= %s")
            params.append(start)
        if end:
            conditions.append("b.target_dt <= %s")
            params.append(end)
        if nation:                                  # 국가: 그 국가에서 제작된 영화의 기록만
            conditions.append("EXISTS (SELECT 1 FROM movie_nation y "
                              "WHERE y.movie_cd = m.movie_cd AND y.nation_id = %s)")
            params.append(nation)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        # 장르 → 영화 → 박스오피스 JOIN 후 장르별로 묶는다. COUNT(DISTINCT): 여러 날 기록된 영화를 한 번만 센다
        rows = query(f"""
            SELECT g.genre_id, g.genre_nm,
                   COUNT(DISTINCT m.movie_cd) AS movie_cnt,
                   SUM(b.audi_cnt)            AS audi_sum,
                   SUM(b.sales_amt)           AS sales_sum,
                   ROUND(AVG(b.audi_cnt))     AS audi_avg
            FROM genre g
            JOIN movie_genre mg ON g.genre_id = mg.genre_id
            JOIN movie m ON mg.movie_cd = m.movie_cd
            JOIN boxoffice_daily b ON m.movie_cd = b.movie_cd
            {where}
            GROUP BY g.genre_id, g.genre_nm
            ORDER BY audi_sum DESC
        """, params)

        # 월별 추이: 관객수 상위 5개 장르만, 같은 조건에 장르 조건을 더해 (월, 장르)별로 묶는다
        top = rows[:5]
        if top:
            t_cond = conditions + ["g.genre_id IN (" + ", ".join(["%s"] * len(top)) + ")"]
            t_params = params + [r["genre_id"] for r in top]
            # 값을 %s로 넘길 때는 DATE_FORMAT의 %도 %%로 써야 한다
            t_rows = query(f"""
                SELECT DATE_FORMAT(b.target_dt, '%%Y-%%m') AS ym, g.genre_nm, SUM(b.audi_cnt) AS audi
                FROM genre g
                JOIN movie_genre mg ON g.genre_id = mg.genre_id
                JOIN movie m ON mg.movie_cd = m.movie_cd
                JOIN boxoffice_daily b ON m.movie_cd = b.movie_cd
                WHERE {" AND ".join(t_cond)}
                GROUP BY ym, g.genre_nm
                ORDER BY ym
            """, t_params)
            months = sorted({r["ym"] for r in t_rows})
            cell = {(r["ym"], r["genre_nm"]): int(r["audi"]) for r in t_rows}
            trend = {"months": months,
                     "series": [{"name": r["genre_nm"],
                                 "data": [cell.get((ym, r["genre_nm"]), 0) for ym in months]}
                                for r in top]}

    bars = {"labels": [r["genre_nm"] for r in rows], "audi": [int(r["audi_sum"]) for r in rows]}
    return render_template("stats.html", start=start, end=end, nation=nation, nations=nations,
                           rows=rows, searched=searched, bars=bars, trend=trend)


# ================= ④ 영화 랭킹 =================
@app.route("/ranking")
def ranking():
    min_days = request.args.get("min_days", "").strip()
    best_rank = request.args.get("best_rank", "").strip()
    sort = request.args.get("sort", "audi")
    searched = bool(request.args)

    # 정렬은 정해 둔 목록에서만 고른다 (사용자 입력이 SQL에 직접 들어가지 않게)
    order_by = {"audi": "audi_sum DESC",
                "days": "days DESC, audi_sum DESC",
                "rank": "best_rank ASC, audi_sum DESC"}.get(sort, "audi_sum DESC")

    rows = []
    if searched:
        # 등재일수(COUNT)와 최고 순위(MIN)는 묶은 뒤에야 나오는 값 → HAVING
        having, params = [], []
        if to_int(min_days) is not None:
            having.append("COUNT(*) >= %s")
            params.append(to_int(min_days))
        if to_int(best_rank) is not None:
            having.append("MIN(b.rank_no) <= %s")
            params.append(to_int(best_rank))
        having_sql = ("HAVING " + " AND ".join(having)) if having else ""

        rows = query(f"""
            SELECT m.movie_cd, m.title, m.open_dt,
                   (SELECT GROUP_CONCAT(g.genre_nm ORDER BY g.genre_nm SEPARATOR ', ')
                      FROM movie_genre mg JOIN genre g ON mg.genre_id = g.genre_id
                     WHERE mg.movie_cd = m.movie_cd) AS genres,
                   COUNT(*)        AS days,
                   MIN(b.rank_no)  AS best_rank,
                   SUM(b.audi_cnt) AS audi_sum
            FROM movie m
            JOIN boxoffice_daily b ON m.movie_cd = b.movie_cd
            GROUP BY m.movie_cd, m.title, m.open_dt
            {having_sql}
            ORDER BY {order_by}
            LIMIT 100
        """, params)

    return render_template("ranking.html", min_days=min_days, best_rank=best_rank, sort=sort,
                           rows=rows, searched=searched)


# ================= ⑤ 인물별 집계 =================
@app.route("/person-stats")
def person_stats():
    role = request.args.get("role", "")
    min_movies = request.args.get("min_movies", "").strip()
    searched = bool(request.args)

    rows = []
    if searched:
        params, role_sql = [], ""
        if role in ("감독", "배우"):
            role_sql = "WHERE role_type = %s"
            params.append(role)
        having_sql = ""
        n = to_int(min_movies)
        if n is not None:                           # 사람별로 묶은 뒤의 개수 → HAVING
            having_sql = "HAVING COUNT(DISTINCT pm.movie_cd) >= %s"
            params.append(n)

        # 같은 영화에서 감독 겸 배우면 관객수가 두 번 더해지므로 (인물, 영화) 쌍을 먼저 DISTINCT로 뽑는다
        rows = query(f"""
            SELECT p.person_id, p.person_nm,
                   COUNT(DISTINCT pm.movie_cd) AS movie_cnt,
                   SUM(b.audi_cnt)             AS audi_sum
            FROM person p
            JOIN (SELECT DISTINCT person_id, movie_cd
                    FROM movie_person {role_sql}) pm ON p.person_id = pm.person_id
            JOIN movie m ON pm.movie_cd = m.movie_cd
            JOIN boxoffice_daily b ON m.movie_cd = b.movie_cd
            GROUP BY p.person_id, p.person_nm
            {having_sql}
            ORDER BY audi_sum DESC, movie_cnt DESC
            LIMIT 100
        """, params)

    return render_template("person_stats.html", role=role, min_movies=min_movies,
                           rows=rows, searched=searched)


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


if __name__ == "__main__":
    # 비밀번호가 환경변수나 mysql_pw.txt에 없으면 한 번 입력받는다 (화면에 보이지 않음)
    if "KOBIS_DB_PW" not in os.environ and not os.path.exists("mysql_pw.txt"):
        os.environ["KOBIS_DB_PW"] = getpass.getpass("MySQL 비밀번호를 입력하고 Enter: ").strip()
    app.run(debug=True)
