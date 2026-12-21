"""公开数据源。网络错误由 MCP 服务统一处理。"""

from datetime import datetime, timezone
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx


def search_web(query: str, client: httpx.Client):
    params = {"q": query, "format": "rss", "setlang": "zh-Hans", "mkt": "zh-CN"}
    response = client.get("https://www.bing.com/search", params=params)
    response.raise_for_status()
    if len(response.content) > 1_000_000 or b"<!DOCTYPE" in response.content.upper():
        raise ValueError("搜索响应异常")
    channel = ElementTree.fromstring(response.content).find("channel")
    if channel is None:
        raise ValueError("搜索结果不是 RSS")
    hits = []
    for item in channel.findall("item"):
        url = (item.findtext("link") or "").strip()
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            continue
        hits.append(
            {
                "title": (item.findtext("title") or parts.hostname)[:100],
                "summary": (item.findtext("description") or "")[:150],
                "source": url,
            }
        )
        if len(hits) == 3:
            break
    return {
        "provider": "Bing",
        "query": query,
        "hits": hits,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def condition(code):
    for codes, label in [
        ((0,), "晴"),
        ((1,), "大部晴朗"),
        ((2,), "局部多云"),
        ((3,), "阴"),
        ((45, 48), "雾"),
        ((51, 53, 55), "毛毛雨"),
        ((56, 57, 66, 67), "冻雨"),
        ((61,), "小雨"),
        ((63,), "中雨"),
        ((65,), "大雨"),
        ((71, 73, 75, 77), "降雪"),
        ((80, 81, 82), "阵雨"),
        ((85, 86), "阵雪"),
        ((95, 96, 99), "雷暴"),
    ]:
        if code in codes:
            return label
    return f"天气代码 {code}"


def forecast(city: str, day: str, client: httpx.Client):
    params = {
        "name": city.removesuffix("市") if len(city) > 2 else city,
        "language": "zh",
        "count": 3,
        "format": "json",
    }
    places = (
        client.get("https://geocoding-api.open-meteo.com/v1/search", params=params)
        .raise_for_status()
        .json()
        .get("results")
    )
    if not places:
        return {"error": "没有找到该城市，请提供城市全名或英文名。"}
    place = places[0]
    args = {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "timezone": "auto",
        "forecast_days": 3,
        "current": "temperature_2m,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    }
    data = (
        client.get("https://api.open-meteo.com/v1/forecast", params=args).raise_for_status().json()
    )
    daily = data["daily"]
    i = ("今天", "明天", "后天").index(day)
    item = {
        "provider": "Open-Meteo",
        "source": "https://open-meteo.com/",
        "city": place["name"],
        "region": place.get("admin1", ""),
        "country": place.get("country", ""),
        "day": day,
        "date": daily["time"][i],
        "timezone": data["timezone"],
        "condition": condition(daily["weather_code"][i]),
        "low_c": daily["temperature_2m_min"][i],
        "high_c": daily["temperature_2m_max"][i],
        "rain_probability_percent": daily["precipitation_probability_max"][i],
    }
    if i == 0:
        current = data["current"]
        item.update(
            current_c=current["temperature_2m"],
            current_time=current["time"],
            current_condition=condition(current["weather_code"]),
        )
    return item
