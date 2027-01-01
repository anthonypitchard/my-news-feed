import time
import random
import logging
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime, format_datetime
from ddgs import DDGS

logging.getLogger("ddgs").setLevel(logging.ERROR)

# ВАШИ НАСТРОЙКИ ПОИСКА
QUERY = "вдц океан"

BLOCKED_DOMAINS = [
    "www.ria.ru", "www.tass.ru", "www.rbc.ru", "www.lenta.ru", "www.gazeta.ru",
    "www.kommersant.ru", "www.iz.ru", "www.kp.ru", "www.aif.ru", "www.mk.ru",
    "www.vedomosti.ru", "www.interfax.ru", "www.rg.ru", "www.rambler.ru",
    "bezformata.com", "bezformata.ru", "okean.org", "2gis.ru", "drom.ru",
    "farpost.ru", "e1.ru", "ngs.ru", "vk.com", "vkvideo.ru", "myseldon.com"
]

minus_query = " ".join([f"-site:{s}" for s in BLOCKED_DOMAINS])
minus_web = "-site:ria.ru -site:tass.ru -site:rbc.ru -site:lenta.ru -site:bezformata.com -site:okean.org"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
results = []

# 1. Google News RSS (RU, BY, KZ, DE)
g_url = "https://" + "news." + "google.com" + "/rss/search"
for gl in ["RU", "BY", "KZ", "DE"]:
    time.sleep(random.uniform(1.0, 2.0))
    try:
        params = {"q": f"{QUERY} {minus_query}", "hl": "ru", "gl": gl, "ceid": f"{gl}:ru"}
        res = requests.get(g_url, params=params, headers=headers, timeout=10)
        root = ET.fromstring(res.content)
        for item in root.findall(".//item"):
            dt = parsedate_to_datetime(item.find("pubDate").text)
            src = item.find("source")
            meta = f"{src.get('url', '')} {src.text}" if src is not None else ""
            results.append({
                "title": f"[Google {gl}] {item.find('title').text or ''}",
                "url": item.find("link").text,
                "date": dt,
                "meta": meta
            })
    except Exception:
        pass

# 2. Startpage (основной веб-индекс Google) и Yahoo
for backend_name, label in [("startpage", "Google Web"), ("yahoo", "Yahoo")]:
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(f"{QUERY} {minus_web}", region="ru-ru", timelimit="w", max_results=50, backend=backend_name):
                results.append({
                    "title": f"[{label}] {item.get('title', '')}",
                    "url": item.get("href", ""),
                    "date": datetime.now(timezone.utc),
                    "meta": ""
                })
    except Exception:
        pass

# Очистка дублей, стоп-доменов и 2026/2025 годов
seen = set()
clean_items = []
for r in results:
    url = r["url"]
    check = f"{url} {r['title']} {r['meta']}".lower()
    is_bad = any(b in check for b in BLOCKED_DOMAINS) or ("безформата" in check)
    if url and url not in seen and not is_bad and "2026" not in check and "2025" not in check:
        seen.add(url)
        clean_items.append(r)

# Формируем валидный RSS 2.0 файл
rss = ET.Element("rss", version="2.0")
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = f"Мониторинг: {QUERY}"
ET.SubElement(channel, "link").text = "https://github.com"
ET.SubElement(channel, "description").text = "Автоматическая лента по нишевым и региональным источникам"

for item in clean_items:
    entry = ET.SubElement(channel, "item")
    ET.SubElement(entry, "title").text = item["title"]
    ET.SubElement(entry, "link").text = item["url"]
    ET.SubElement(entry, "guid").text = item["url"]
    ET.SubElement(entry, "pubDate").text = format_datetime(item["date"])

tree = ET.ElementTree(rss)
ET.indent(tree, space="  ")
tree.write("feed.xml", encoding="utf-8", xml_declaration=True)
