import os
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from urllib.parse import quote

import requests

KST = ZoneInfo("Asia/Seoul")


def fetch_subway_arrivals(station: str) -> list[dict]:
    api_key = os.environ.get("SEOUL_SUBWAY_API_KEY")
    if not api_key or api_key == "PUT_YOUR_SEOUL_OPEN_DATA_API_KEY_HERE":
        return sample_arrivals(station)

    encoded_station = quote(station)
    url = (
        "http://swopenAPI.seoul.go.kr/api/subway/"
        f"{api_key}/json/realtimeStationArrival/0/20/{encoded_station}"
    )
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    payload = response.json()
    return payload.get("realtimeArrivalList", [])


def normalize_arrivals(rows: list[dict]) -> list[dict]:
    received_at = datetime.now(timezone.utc).isoformat()
    collected_at_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
    events = []
    for row in rows:
        station = row.get("statnNm") or row.get("stationName") or "unknown"
        line = row.get("subwayId") or row.get("lineName") or "unknown"
        direction = row.get("trainLineNm") or row.get("direction") or "unknown"
        message = row.get("arvlMsg2") or row.get("arrivalMessage") or "정보 없음"
        status = row.get("arvlCd") or row.get("trainStatus") or "unknown"
        events.append(
            {
                "id": str(uuid.uuid4()),
                "stationName": station,
                "lineName": normalize_line_name(line),
                "direction": direction,
                "arrivalMessage": message,
                "trainStatus": normalize_status(status),
                "receivedAt": received_at,
                "collectedAtKst": collected_at_kst,
                "source": "seoul-open-data"
            }
        )
    return events


def normalize_line_name(value: str) -> str:
    line_map = {
        "1001": "1호선",
        "1002": "2호선",
        "1003": "3호선",
        "1004": "4호선",
        "1005": "5호선",
        "1006": "6호선",
        "1007": "7호선",
        "1008": "8호선",
        "1009": "9호선"
    }
    return line_map.get(str(value), str(value))


def normalize_status(value: str) -> str:
    status_map = {
        "0": "진입",
        "1": "도착",
        "2": "출발",
        "3": "전역출발",
        "4": "전역진입",
        "5": "전역도착",
        "99": "운행중"
    }
    return status_map.get(str(value), str(value))


def sample_arrivals(station: str) -> list[dict]:
    return [
        {
            "statnNm": station,
            "subwayId": "1002",
            "trainLineNm": "성수행 - 역삼방면",
            "arvlMsg2": "전역 출발",
            "arvlCd": "3"
        },
        {
            "statnNm": station,
            "subwayId": "1002",
            "trainLineNm": "신도림행 - 교대방면",
            "arvlMsg2": "5분 후 도착",
            "arvlCd": "99"
        }
    ]
