"""ニュース候補を各社RSSから集めて tools/candidates.json に書き出す。
使い方:  python tools/fetch_feeds.py [時間数(既定30)]
出力は「候補の見出し一覧」。どれを載せるか・要約は人(Claude)が決めて data/YYYY-MM-DD.json に書く。
"""
import json, re, sys, html, urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).parent
HOURS = int(sys.argv[1]) if len(sys.argv) > 1 else 30

# (キー, 表示名, 想定ジャンル, 地域, URL)
FEEDS = [
    # --- 工学・テック(重点) ---
    ("robotreport", "The Robot Report", "tech", "world", "https://www.therobotreport.com/feed/"),
    ("ieee", "IEEE Spectrum", "tech", "world", "https://spectrum.ieee.org/feeds/feed.rss"),
    ("newatlas", "New Atlas", "tech", "world", "https://newatlas.com/index.rss"),
    ("electrek", "Electrek", "tech", "world", "https://electrek.co/feed/"),
    ("canary", "Canary Media", "tech", "world", "https://www.canarymedia.com/rss.rss"),
    ("techcrunch", "TechCrunch", "tech", "world", "https://techcrunch.com/feed/"),
    ("verge", "The Verge", "tech", "world", "https://www.theverge.com/rss/index.xml"),
    ("monoist", "MONOist", "tech", "jp", "https://rss.itmedia.co.jp/rss/2.0/monoist.xml"),
    ("smartjapan", "スマートジャパン", "tech", "jp", "https://rss.itmedia.co.jp/rss/2.0/smartjapan.xml"),
    ("itmedia", "ITmedia NEWS", "tech", "jp", "https://rss.itmedia.co.jp/rss/2.0/news_bursts.xml"),
    ("pcwatch", "PC Watch", "tech", "jp", "https://pc.watch.impress.co.jp/data/rss/1.0/pcw/feed.rdf"),
    ("gigazine", "GIGAZINE", "tech", "jp", "https://gigazine.net/news/rss_2.0/"),
    ("yahoo_it", "Yahoo!ニュース IT", "tech", "jp", "https://news.yahoo.co.jp/rss/topics/it.xml"),
    ("xtech", "日経クロステック", "tech", "jp", "https://xtech.nikkei.com/rss/index.rdf"),
    ("nhk_sci", "NHK 科学・文化", "science", "jp", "https://www.nhk.or.jp/rss/news/cat3.xml"),
    # --- 科学・発見 ---
    ("phys", "Phys.org", "science", "world", "https://phys.org/rss-feed/"),
    ("sciencedaily", "ScienceDaily", "science", "world", "https://www.sciencedaily.com/rss/top/technology.xml"),
    ("bbc_sci", "BBC Science", "science", "world", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("yahoo_sci", "Yahoo!ニュース 科学", "science", "jp", "https://news.yahoo.co.jp/rss/topics/science.xml"),
    # --- 政治・国際 ---
    ("yahoo_dom", "Yahoo!ニュース 国内", "politics", "jp", "https://news.yahoo.co.jp/rss/topics/domestic.xml"),
    ("yahoo_world", "Yahoo!ニュース 国際", "politics", "world", "https://news.yahoo.co.jp/rss/topics/world.xml"),
    ("nhk", "NHK", "politics", "jp", "https://www.nhk.or.jp/rss/news/cat0.xml"),
    ("nhk_pol", "NHK 政治", "politics", "jp", "https://www.nhk.or.jp/rss/news/cat4.xml"),
    ("nhk_int", "NHK 国際", "politics", "world", "https://www.nhk.or.jp/rss/news/cat6.xml"),
    ("mainichi", "毎日新聞", "politics", "jp", "https://mainichi.jp/rss/etc/mainichi-flash.rss"),
    ("jiji", "時事通信", "politics", "jp", "https://www.jiji.com/rss/ranking.rdf"),
    ("asahi", "朝日新聞", "politics", "jp", "https://www.asahi.com/rss/asahi/newsheadlines.rdf"),
    ("japantimes", "The Japan Times", "politics", "jp", "https://www.japantimes.co.jp/feed/"),
    ("bbc_world", "BBC World", "politics", "world", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("guardian", "The Guardian World", "politics", "world", "https://www.theguardian.com/world/rss"),
    ("aljazeera", "Al Jazeera", "politics", "world", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("npr", "NPR World", "politics", "world", "https://feeds.npr.org/1004/rss.xml"),
    # --- 企業 ---
    ("yahoo_biz", "Yahoo!ニュース 経済", "business", "jp", "https://news.yahoo.co.jp/rss/topics/business.xml"),
    ("nhk_eco", "NHK 経済", "business", "jp", "https://www.nhk.or.jp/rss/news/cat5.xml"),
    ("toyokeizai", "東洋経済オンライン", "business", "jp", "https://toyokeizai.net/list/feed/rss"),
    ("diamond", "ダイヤモンド・オンライン", "business", "jp", "https://diamond.jp/list/feed/rss/dol"),
    ("jt_biz", "The Japan Times Business", "business", "jp", "https://www.japantimes.co.jp/business/feed/"),
    ("itmedia_biz", "ITmedia ビジネス", "business", "jp", "https://rss.itmedia.co.jp/rss/2.0/business.xml"),
    ("bbc_biz", "BBC Business", "business", "world", "https://feeds.bbci.co.uk/news/business/rss.xml"),
]

UA = "Mozilla/5.0 (news-matome personal reader)"


def local(tag):
    return tag.rsplit("}", 1)[-1]


def text_of(el, *names):
    for child in el:
        if local(child.tag) in names:
            if local(child.tag) == "link" and not (child.text or "").strip():
                href = child.get("href")
                if href:
                    return href
            if child.text:
                return child.text.strip()
    return ""


def parse_date(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def clean(s, n=240):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n] + ("…" if len(s) > n else "")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def main():
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=HOURS)
    out, report = [], []
    for key, name, cat, region, url in FEEDS:
        try:
            root = ET.fromstring(fetch(url))
        except Exception as e:
            report.append(f"NG  {key}: {e}")
            continue
        items = [el for el in root.iter() if local(el.tag) in ("item", "entry")]
        kept = 0
        for el in items:
            d = parse_date(text_of(el, "pubDate", "date", "published", "updated"))
            if d is None or d < since:
                continue
            title = clean(text_of(el, "title"), 160)
            link = text_of(el, "link", "guid")
            if not title or not link.startswith("http"):
                continue
            out.append({
                "feed": key, "source": name, "hint": cat, "region": region,
                "time": d.astimezone(timezone(timedelta(hours=9))).strftime("%m/%d %H:%M"),
                "title": title, "url": link,
                "desc": clean(text_of(el, "description", "summary", "encoded")),
            })
            kept += 1
        report.append(f"OK  {key}: {kept}/{len(items)}")
    # 重複URLを除く
    seen, uniq = set(), []
    for c in out:
        if c["url"] not in seen:
            seen.add(c["url"])
            uniq.append(c)
    (HERE / "candidates.json").write_text(json.dumps(uniq, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(report))
    print(f"→ tools/candidates.json に {len(uniq)} 件 (直近{HOURS}時間)")


if __name__ == "__main__":
    main()
