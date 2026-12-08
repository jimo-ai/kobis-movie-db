"""
[1단계] 일별 박스오피스 수집

KOBIS 오픈 API의 '일별 박스오피스'를 최근 730일(약 2년) 동안 하루에 한 번씩 호출해서
날짜별 JSON 파일(data/boxoffice/YYYYMMDD.json)로 저장한다.

- 실행 전 준비: 같은 폴더에 kobis_key.txt(발급받은 API 키 한 줄)가 있어야 한다.
- 이미 받은 날짜는 건너뛰므로, 중간에 끊겨도 다시 실행하면 이어서 받는다.
- 결과: 730개 파일, 파일마다 그날의 TOP10 영화 정보가 들어 있다.
"""
import json                              # 응답(JSON)을 파일로 저장할 때 사용
import time                              # 요청 사이에 잠깐 쉬기 위해 사용
from datetime import date, timedelta     # 날짜 계산(어제, 730일 전 등)
from pathlib import Path                 # 폴더·파일 경로를 다루기 위해 사용

import requests                          # 인터넷으로 API를 호출하는 라이브러리

# API 키는 코드에 직접 쓰지 않고 별도 파일에서 읽는다 (키가 코드와 함께 공유되지 않도록)
with open("kobis_key.txt") as f:
    KEY = f.read().strip()

BASE = "http://www.kobis.or.kr/kobisopenapi/webservice/rest"   # KOBIS API 기본 주소
OUT_DIR = Path("data/boxoffice")  # 날짜별 JSON을 모아둘 폴더
OUT_DIR.mkdir(parents=True, exist_ok=True)   # 폴더가 없으면 만든다


def fetch_daily(date_str):
    """날짜(YYYYMMDD)의 일별 박스오피스를 받아 반환"""
    url = f"{BASE}/boxoffice/searchDailyBoxOfficeList.json"
    # key(API 키)와 targetDt(조회 날짜)를 함께 보내 요청한다. 10초 안에 응답이 없으면 실패로 처리
    res = requests.get(url, params={"key": KEY, "targetDt": date_str}, timeout=10)
    res.raise_for_status()   # 접속 자체가 실패하면(404, 500 등) 여기서 오류를 낸다
    data = res.json()        # 응답 글자(JSON)를 파이썬 사전(dict)으로 바꾼다
    if "faultInfo" in data:  # KOBIS가 에러를 JSON으로 돌려주는 경우
        raise RuntimeError(data["faultInfo"])
    return data


# 수집 기간: 어제부터 거꾸로 730일(약 2년)
end = date.today() - timedelta(days=1)
start = end - timedelta(days=729)

downloaded, skipped, failed = 0, 0, []   # 새로 받은 수, 건너뛴 수, 실패한 날짜 목록
d = start
while d <= end:                          # 시작일부터 하루씩 늘려가며 반복
    date_str = d.strftime("%Y%m%d")      # 예: 2026-05-01 → '20260501'
    path = OUT_DIR / f"{date_str}.json"

    if path.exists():  # 이미 받은 날짜는 건너뜀 (호출 횟수 절약)
        skipped += 1
    else:
        try:
            data = fetch_daily(date_str)
            # 한글이 깨지지 않도록 utf-8, ensure_ascii=False로 저장
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            downloaded += 1
            time.sleep(0.1)  # 서버에 부담 주지 않도록 약간 쉬기
        except Exception as e:
            # 한 날짜가 실패해도 멈추지 않고 기록만 해 두고 다음 날짜로 넘어간다
            failed.append(date_str)
            print(f"실패: {date_str} - {e}")

    if (downloaded + skipped) % 50 == 0:   # 50일마다 진행 상황 출력
        print(f"진행 중... {d} (새로 받음 {downloaded}, 건너뜀 {skipped})")
    d += timedelta(days=1)

print(f"\n완료: 새로 받음 {downloaded}, 건너뜀 {skipped}, 실패 {len(failed)}")
if failed:
    print("실패한 날짜:", failed)
    print("다시 실행하면 실패한 날짜만 다시 받아요.")
