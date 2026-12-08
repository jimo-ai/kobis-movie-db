"""
[3단계] 영화 상세정보 수집

2단계에서 만든 영화 목록(data/movie_codes.json, 587편)의 영화코드마다
KOBIS '영화 상세정보' API를 호출해서 data/movieinfo/영화코드.json으로 저장한다.
상세정보에는 장르, 제작 국가, 감독, 배우(배역명), 회사, 심의(관람등급) 등이 들어 있다.

- 실행 전 준비: kobis_key.txt, data/movie_codes.json
- 이미 받은 영화는 건너뛰므로 다시 실행해도 호출 횟수가 늘지 않는다.
"""
import json
import time
from pathlib import Path

import requests

# API 키는 별도 파일에서 읽는다 (코드에 직접 쓰지 않음)
with open("kobis_key.txt") as f:
    KEY = f.read().strip()

BASE = "http://www.kobis.or.kr/kobisopenapi/webservice/rest"
OUT_DIR = Path("data/movieinfo")  # 영화별 상세정보를 모아둘 폴더
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 앞 단계에서 만든 영화 목록 읽기
with open("data/movie_codes.json", encoding="utf-8") as f:
    movie_codes = list(json.load(f).keys())   # 영화코드만 꺼내 목록으로 만든다


def fetch_movie_info(movie_cd):
    """영화코드를 받아 영화 상세정보를 반환"""
    url = f"{BASE}/movie/searchMovieInfo.json"
    # key(API 키)와 movieCd(영화코드)를 보내 요청한다
    res = requests.get(url, params={"key": KEY, "movieCd": movie_cd}, timeout=10)
    res.raise_for_status()
    data = res.json()
    if "faultInfo" in data:   # KOBIS가 오류를 JSON으로 돌려준 경우
        raise RuntimeError(data["faultInfo"])
    return data


downloaded, skipped, failed = 0, 0, []
for i, cd in enumerate(movie_codes, start=1):   # i는 진행 상황 표시용 번호(1부터)
    path = OUT_DIR / f"{cd}.json"

    if path.exists():  # 이미 받은 영화는 건너뜀
        skipped += 1
    else:
        try:
            data = fetch_movie_info(cd)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            downloaded += 1
            time.sleep(0.1)   # 서버에 부담을 주지 않도록 잠깐 쉰다
        except Exception as e:
            failed.append(cd)  # 실패한 영화는 기록만 하고 다음 영화로 넘어간다
            print(f"실패: {cd} - {e}")

    if i % 50 == 0:   # 50편마다 진행 상황 출력
        print(f"진행 중... {i}/{len(movie_codes)} (새로 받음 {downloaded}, 건너뜀 {skipped})")

print(f"\n완료: 새로 받음 {downloaded}, 건너뜀 {skipped}, 실패 {len(failed)}")
if failed:
    print("실패한 영화코드:", failed)
    print("다시 실행하면 실패한 영화만 다시 받아요.")
