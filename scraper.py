import time
import random
import logging
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime, format_datetime
from ddgs import DDGS

logging.getLogger("ddgs").setLevel(logging.ERROR)

# ВАШИ ПОИСКОВЫЕ ЗАПРОСЫ (можно вписать 2, 3 или больше тем через запятую)
QUERIES = [
    "вдц океан",
    "детский центр океан"
    "цвт маяк"
]

# Полный список исключений (включая ЖЖ, БезФормата и др.)
BLOCKED_DOMAINS = [
    "www.ria.ru", "www.tass.ru", "www.rbc.ru", "www.lenta.ru", "www.gazeta.ru",
    "www.kommersant.ru", "www.iz.ru", "www.kp.ru", "www.aif.ru", "www.mk.ru",
    "www.vedomosti.ru", "www.interfax.ru", "www.rg.ru", "www.rambler.ru",
    "bezformata.com", "bezformata.ru", "okean.org",
    "2gis.ru", "drom.ru", "farpost.ru", "e1.ru", "ngs.ru",
    "vk.com", "vkvideo.ru", "myseldon.com", "cyberleninka.ru", "elibrary.ru",
    "livejournal.com"
]

minus_query = " ".join([f"-site:{s}" for s in BLOCKED_DOMAINS])
minus_web = "-site:ria.ru -site:tass.ru -site:rbc.ru -site:lenta.ru -site:bezformata.com -site:okean.org -site:livejournal.com"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
results = []

def fetch_ddg(q_str, label, topic, backend="yahoo", max_res=40):
    time.sleep(random.uniform(1.0, 2.0))
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(q_str, region="ru-ru", timelimit="w", max_results=max_res, backend=backend):
                results.append({
                    "title": f"[{topic} | {label}] {item.get('title', '')}",
                    "url": item.get("href", ""),
                    "date": datetime.now(timezone.utc),
                    "meta": ""
                })
    except Exception:
        pass

g_url = "https://" + "news." + "google.com" + "/rss/search"

# Прогоняем цикл по каждому вашему запросу из списка QUERIES
for q in QUERIES:
    clean_q = q.strip()
    if not clean_q:
        continue

    # 1. Мультистрановой Google News RSS (RU, BY, KZ, DE)
    for gl in ["RU", "BY", "KZ", "DE"]:
        time.sleep(random.uniform(0.8, 1.5))
        try:
            params = {"q": f"{clean_q} {minus_query}", "hl": "ru", "gl": gl, "ceid": f"{gl}:ru"}
            res = requests.get(g_url, params=params, headers=headers, timeout=10)
            root = ET.fromstring(res.content)
            for item in root.findall(".//item"):
                dt = parsedate_to_datetime(item.find("pubDate").text)
                src = item.find("source")
                meta = f"{src.get('url', '')} {src.text}" if src is not None else ""
                results.append({
                    "title": f"[{clean_q} | Google {gl}] {item.find('title').text or ''}",
                    "url": item.find("link").text,
                    "date": dt,
                    "meta": meta
                })
        except Exception:
            pass

    # 2. Базовый веб-поиск: Startpage и Yahoo
    fetch_ddg(f"{clean_q} {minus_web}", "Google Web", clean_q, backend="startpage", max_res=40)
    fetch_ddg(f"{clean_q} {minus_web}", "Yahoo", clean_q, backend="yahoo", max_res=40)

    # 3. Региональная сетка «Лента новостей...», репостеры, Telegram и Дзен
    fetch_ddg(f'{clean_q} ("Лента новостей" OR site:t.me/s/ OR site:dzen.ru/a/ OR site:monavista.ru OR site:123ru.net OR site:smi2.ru)', "Репостеры/TG/Дзен", clean_q, backend="yahoo", max_res=40)

    # 4. Вирусные агрегаторы (MediaMetrics + МирТесен)
    fetch_ddg(f"{clean_q} (site:mediametrics.ru OR site:mirtesen.ru)", "MediaMetrics/МирТесен", clean_q, backend="startpage", max_res=30)

    # 5. Региональные соцсети и форумы (ОК, Пикабу, ЯП — без ЖЖ)
    fetch_ddg(f"{clean_q} (site:ok.ru OR site:pikabu.ru OR site:yaplakal.com)", "ОК/Пикабу/ЯП", clean_q, backend="yahoo", max_res=40)

    # 6. Видеосюжеты и официальные первоисточники (Rutube, .gov.ru, .edu.ru)
    fetch_ddg(f"{clean_q} (site:rutube.ru/video/ OR site:.gov.ru OR site:.edu.ru)", "Rutube/Госсайты", clean_q, backend="startpage", max_res=30)

    # 7. Пресс-релизы, деловые платформы и региональные ленты агентств
    fetch_ddg(f"{clean_q} (site:press-release.ru OR site:b2blogger.com OR site:timepad.ru OR site:tenchat.ru OR site:setka.ru OR site:max.ru OR site:interfax-russia.ru)", "Пресс-релизы/TenChat/Interfax", clean_q, backend="yahoo", max_res=40)

# Очистка дублей, стоп-доменов и старых годов (2026/2025)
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
ET.SubElement(channel, "title").text = f"Мониторинг: {', '.join(QUERIES)}"
ET.SubElement(channel, "link").text = "https://github.com"
ET.SubElement(channel, "description").text = "Автоматическая лента по нескольким запросам"

for item in clean_items:
    entry = ET.SubElement(channel, "item")
    ET.SubElement(entry, "title").text = item["title"]
    ET.SubElement(entry, "link").text = item["url"]
    ET.SubElement(entry, "guid").text = item["url"]
    ET.SubElement(entry, "pubDate").text = format_datetime(item["date"])

tree = ET.ElementTree(rss)
ET.indent(tree, space="  ")
tree.write("feed.xml", encoding="utf-8", xml_declaration=True)
