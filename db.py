"""
MySQL 접속과 조회를 담당하는 모듈.

접속 정보는 코드에 쓰지 않고 환경변수에서 읽는다.
  KOBIS_DB_HOST (기본 127.0.0.1)   KOBIS_DB_PORT (기본 3306)
  KOBIS_DB_USER (기본 root)        KOBIS_DB_NAME (기본 kobis_movie)
  KOBIS_DB_PW   (없으면 app.py 실행 시 한 번 입력받음, 또는 mysql_pw.txt에서 읽음)
"""
import os

import pymysql
import pymysql.cursors


def get_conn():
    """MySQL 연결을 하나 만들어 돌려준다. 결과 행은 r["title"]처럼 열 이름으로 꺼낸다(DictCursor)."""
    pw = os.environ.get("KOBIS_DB_PW")
    if pw is None and os.path.exists("mysql_pw.txt"):
        with open("mysql_pw.txt", encoding="utf-8") as f:
            pw = f.read().strip()
    return pymysql.connect(
        host=os.environ.get("KOBIS_DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("KOBIS_DB_PORT", "3306")),
        user=os.environ.get("KOBIS_DB_USER", "root"),
        password=pw or "",
        database=os.environ.get("KOBIS_DB_NAME", "kobis_movie"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def query(sql, params=None):
    """SELECT를 실행해 모든 행을 리스트로 돌려준다. 값은 %s 자리로 따로 넘긴다(SQL 인젝션 방지)."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or [])
            return cur.fetchall()
    finally:
        conn.close()


def query_one(sql, params=None):
    """결과가 한 행인 SELECT. 없으면 None."""
    rows = query(sql, params)
    return rows[0] if rows else None
