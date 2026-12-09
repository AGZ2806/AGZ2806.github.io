#!/usr/bin/env python3
"""Aggregate open-source IPTV playlists into Media Station X JSON and Web catalog."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://agz2806.github.io"
ROOT_DIR = Path(__file__).resolve().parent.parent
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

UPSTREAM_SOURCES = [
    ("free_tv", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8", None),
    ("iptv_az", "https://iptv-org.github.io/iptv/countries/az.m3u", "Azerbaijan"),
    ("iptv_tr", "https://iptv-org.github.io/iptv/countries/tr.m3u", "Turkey"),
    ("iptv_ru", "https://iptv-org.github.io/iptv/countries/ru.m3u", "Russia"),
    ("iptv_es", "https://iptv-org.github.io/iptv/countries/es.m3u", "Spain"),
    ("iptv_sports", "https://iptv-org.github.io/iptv/categories/sports.m3u", "Sports"),
]

# Baku-verified working direct HLS feeds placed first and protected from broken upstream URLs.
PRIORITY_CHANNELS = [
    {
        "title": "CBC Sport HD",
        "country": "Azerbaijan",
        "lang": "AZ",
        "badge": "Champions League • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "https://i.imgur.com/3mEdjuq.png",
        "url": "https://cbcsports-live.lg.mncdn.com/cbcsports_live/cbcsports/playlist.m3u8",
    },
    {
        "title": "TRT 1 HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "Champions League • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "https://i.imgur.com/j786OLG.png",
        "url": "https://tv-trt1.medya.trt.com.tr/master.m3u8",
    },
    {
        "title": "TRT Spor HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "UEFA & Football • HD",
        "category": "Sports",
        "sports": True,
        "logo": "https://i.imgur.com/N2wGZyf.png",
        "url": "https://trt.daioncdn.net/trtspor/master.m3u8?app=web&platform=trtspor",
    },
    {
        "title": "TRT Spor Yildiz HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "Live Sports • 1440p",
        "category": "Sports",
        "sports": True,
        "logo": "https://i.imgur.com/ysKteM8.png",
        "url": "https://trt.daioncdn.net/trtspor-yildiz/master.m3u8?app=web&platform=trtspor",
    },
    {
        "title": "A Spor HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "Turkish Football • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "https://i.imgur.com/Z9vX5wG.png",
        "url": "https://rnttwmjcin.turknet.ercdn.net/lcpmvefbyo/aspor/aspor.m3u8",
    },
    {
        "title": "HTSpor HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "Football & Sports • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://ciner.daioncdn.net/ht-spor/ht-spor.m3u8?app=web",
    },
    {
        "title": "FB TV",
        "country": "Turkey",
        "lang": "TR",
        "badge": "Fenerbahce TV • 720p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "http://1hskrdto.rocketcdn.com/fenerbahcetv.smil/playlist.m3u8",
    },
    {
        "title": "viju+ Sport HD",
        "country": "Russia",
        "lang": "RU",
        "badge": "Russian Sports • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://stream8.cinerama.uz/1229/tracks-v1a1/mono.m3u8",
    },
    {
        "title": "TOP Barca 1080p",
        "country": "United Kingdom",
        "lang": "EN",
        "badge": "FC Barcelona • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "https://images-2.rakuten.tv/storage/global-live-channel/translation/artwork/7c59e962-086b-4d64-afb3-7f83ca8c3377-width200-quality90.jpeg",
        "url": "https://amg17560-fcb-amg17560c1-rakuten-uk-4891.playouts.now.amagi.tv/playlist/amg17560-fcbarcelona-topbarcaenglish-rakutenuk/playlist.m3u8",
    },
    {
        "title": "AzTV",
        "country": "Azerbaijan",
        "lang": "AZ",
        "badge": "National • HD",
        "category": "General",
        "sports": False,
        "logo": "https://i.imgur.com/snBMMeH.png",
        "url": "https://str.yodacdn.net/azertv/index.m3u8",
    },
    {
        "title": "Baku TV",
        "country": "Azerbaijan",
        "lang": "AZ",
        "badge": "Baku News • HD",
        "category": "News",
        "sports": False,
        "logo": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3b/Baku_TV_%282018%29.png/500px-Baku_TV_%282018%29.png",
        "url": "https://rtmp.baku.tv/hls/bakutv.m3u8",
    },
]

ENGLISH_COUNTRIES = {
    "United Kingdom",
    "United States",
    "Canada",
    "Australia",
    "Ireland",
    "New Zealand",
}

SPANISH_COUNTRIES = {
    "Spain",
    "Argentina",
    "Mexico",
    "Colombia",
    "Chile",
    "Peru",
    "Uruguay",
    "Ecuador",
    "Venezuela",
    "Dominican Republic",
    "Costa Rica",
    "Panama",
    "Paraguay",
    "Bolivia",
    "Guatemala",
    "Honduras",
    "El Salvador",
    "Nicaragua",
    "Puerto Rico",
    "Cuba",
}

COUNTRY_ALIASES = {
    "AZ": "Azerbaijan",
    "TR": "Turkey",
    "RU": "Russia",
    "ES": "Spain",
    "GB": "United Kingdom",
    "UK": "United Kingdom",
    "US": "United States",
    "USA": "United States",
    "CA": "Canada",
    "AU": "Australia",
    "DE": "Germany",
    "FR": "France",
    "IT": "Italy",
    "PT": "Portugal",
    "BR": "Brazil",
    "AR": "Argentina",
    "MX": "Mexico",
    "PL": "Poland",
    "NL": "Netherlands",
    "UA": "Ukraine",
    "GE": "Georgia",
    "KZ": "Kazakhstan",
    "UZ": "Uzbekistan",
    "AE": "United Arab Emirates",
    "SA": "Saudi Arabia",
    "QA": "Qatar",
    "JP": "Japan",
    "KR": "South Korea",
    "IN": "India",
    "CN": "China",
    "CH": "Switzerland",
    "AT": "Austria",
    "BE": "Belgium",
    "SE": "Sweden",
    "NO": "Norway",
    "DK": "Denmark",
    "FI": "Finland",
    "GR": "Greece",
    "RO": "Romania",
    "BG": "Bulgaria",
    "RS": "Serbia",
    "HR": "Croatia",
    "CZ": "Czechia",
    "SK": "Slovakia",
    "HU": "Hungary",
    "IE": "Ireland",
    "NZ": "New Zealand",
    "IL": "Israel",
    "CO": "Colombia",
    "CL": "Chile",
    "PE": "Peru",
    "Turkiye": "Turkey",
    "Türkiye": "Turkey",
    "Russian Federation": "Russia",
    "United States of America": "United States",
}

NON_COUNTRY_GROUPS = {
    "",
    "news",
    "sports",
    "sport",
    "music",
    "movies",
    "movie",
    "kids",
    "entertainment",
    "documentary",
    "general",
    "religious",
    "education",
    "lifestyle",
    "business",
    "culture",
    "shop",
    "weather",
    "comedy",
    "classic",
    "cooking",
    "auto",
    "travel",
    "animation",
    "legislative",
    "outdoor",
    "science",
    "series",
    "family",
    "undefined",
}

SPORTS_RE = re.compile(
    r"\b(?:sports?|spor|futbol|football|soccer|match!|match\s*tv|матч|гол|golazo|"
    r"barca|real\s*madrid|uefa|fifa|eurosport|espn|fox\s*sports|cbs\s*sports|tnt\s*sports|"
    r"bein|dazn|arena\s*sport|viju\+\s*sport|htspor|fb\s*tv|bjk|gs\s*tv|tivibu\s*spor|"
    r"fenerbahce|galatasaray|khl|nba|nhl|ufc|boxing|boks|tennis|golf|cricket|willow|motorsport|racing)\b",
    re.IGNORECASE,
)

ATTR_RE = re.compile(r'([a-zA-Z0-9_-]+)="([^"]*)"')
MARKER_RE = re.compile(r"(?:\[(?:Geo-blocked|Not 24/7)\]|[ⓈⒼⓎ])", re.IGNORECASE)
DISALLOWED_STREAM_RE = re.compile(r"(youtube\.com|youtu\.be|twitch\.tv|dailymotion\.com|^udp://|/udp/)", re.IGNORECASE)


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_title(raw_title: str) -> tuple[str, bool, bool]:
    geo = "[geo-blocked]" in raw_title.lower() or "Ⓖ" in raw_title
    not_247 = "[not 24/7]" in raw_title.lower()
    cleaned = MARKER_RE.sub("", raw_title)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -|\t\r\n")
    return cleaned, geo, not_247


def norm_key(title: str) -> str:
    s = re.sub(r"\((?:1080p|720p|576p|480p|360p|4k|uhd|hd|sd)\)", "", title, flags=re.IGNORECASE)
    s = re.sub(r"\b(?:hd|sd|fhd|uhd|4k)\b", "", s, flags=re.IGNORECASE)
    return re.sub(r"[^a-z0-9а-яёəğıöüşç]+", "", s.lower())


def resolve_country(tvg_country: str, group_title: str, default_group: str | None) -> str:
    if default_group and default_group != "Sports":
        return COUNTRY_ALIASES.get(default_group, default_group)
    if tvg_country:
        code = tvg_country.split(";")[0].strip().upper()
        if code in COUNTRY_ALIASES:
            return COUNTRY_ALIASES[code]
    gt = (group_title or "").strip()
    if gt in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[gt]
    if gt and gt.lower() not in NON_COUNTRY_GROUPS:
        return gt
    return "International"


def infer_lang(country: str, title: str, source_tag: str) -> str:
    if country == "Azerbaijan" or source_tag == "iptv_az":
        return "AZ"
    if country == "Turkey" or source_tag == "iptv_tr":
        return "TR"
    if country == "Russia" or source_tag == "iptv_ru":
        return "RU"
    if country in SPANISH_COUNTRIES or source_tag == "iptv_es":
        return "ES"
    if country in ENGLISH_COUNTRIES:
        return "EN"
    if re.search(r"[а-яА-ЯёЁ]", title):
        return "RU"
    if re.search(r"[əƏ]", title):
        return "AZ"
    if re.search(r"[ğĞşŞıİ]", title):
        return "TR"
    return "INTL"


def is_sports_channel(title: str, category: str, source_tag: str) -> bool:
    if "radio" in f"{title} {category}".lower():
        return False
    if source_tag == "iptv_sports":
        return True
    return bool(SPORTS_RE.search(f"{title} {category}"))


def parse_m3u(text: str, default_group: str | None, source_tag: str) -> list[dict]:
    channels: list[dict] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line.startswith("#EXTINF"):
            i += 1
            continue

        attrs = {k.lower(): v.strip() for k, v in ATTR_RE.findall(line)}
        raw_title = line.split(",", 1)[1].strip() if "," in line else attrs.get("tvg-name", "Channel")
        has_referrer = bool(attrs.get("http-referrer"))
        has_ua = bool(attrs.get("http-user-agent"))

        stream_url = ""
        j = i + 1
        while j < len(lines):
            nxt = lines[j].strip()
            if not nxt:
                j += 1
                continue
            if nxt.startswith("#EXTINF"):
                break
            if nxt.startswith("#EXTVLCOPT:"):
                opt = nxt[len("#EXTVLCOPT:"):].strip().lower()
                if opt.startswith("http-referrer="):
                    has_referrer = True
                elif opt.startswith("http-user-agent="):
                    has_ua = True
                j += 1
                continue
            if nxt.startswith("#"):
                j += 1
                continue
            if nxt.startswith(("http://", "https://", "udp://")):
                stream_url = nxt
                j += 1
                break
            j += 1

        i = j
        if not stream_url or has_referrer or DISALLOWED_STREAM_RE.search(stream_url):
            continue

        title, geo, not_247 = clean_title(raw_title or attrs.get("tvg-name", ""))
        if not title:
            continue

        group_title = attrs.get("group-title", "")
        country = resolve_country(attrs.get("tvg-country", ""), group_title, default_group)
        category = group_title if group_title and group_title.lower() != country.lower() else ("Sports" if source_tag == "iptv_sports" else "Live TV")
        logo = attrs.get("tvg-logo", "")
        if not logo.startswith("https://"):
            logo = ""

        channels.append(
            {
                "title": title,
                "country": country,
                "lang": infer_lang(country, title, source_tag),
                "category": category or "Live TV",
                "sports": is_sports_channel(title, category, source_tag),
                "logo": logo,
                "url": stream_url,
                "badge": "",
                "priority": False,
                "geo": geo,
                "not_247": not_247,
                "has_ua": has_ua,
                "verified": False,
                "source": source_tag,
            }
        )
    return channels


def probe_stream(url: str, timeout: float = 4.0) -> bool:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            if resp.status != 200:
                return False
            ctype = (resp.headers.get("Content-Type") or "").lower()
            head = resp.read(256).decode("utf-8", errors="ignore")
            return "#extm3u" in head.lower() or "mpegurl" in ctype or "video/" in ctype or "octet-stream" in ctype
    except Exception:
        return False


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "international"


def build_channel_catalog(probe_local: bool) -> dict:
    all_channels: list[dict] = []
    seen_urls: set[str] = set()
    seen_name_country: set[tuple[str, str]] = set()
    priority_keys: set[tuple[str, str]] = set()

    for idx, p in enumerate(PRIORITY_CHANNELS):
        item = {
            **p,
            "priority": True,
            "geo": False,
            "not_247": False,
            "has_ua": False,
            "verified": True,
            "source": "priority",
            "priority_order": idx,
        }
        all_channels.append(item)
        seen_urls.add(item["url"])
        key = (item["country"].lower(), norm_key(item["title"]))
        seen_name_country.add(key)
        priority_keys.add(key)

    for source_tag, url, default_group in UPSTREAM_SOURCES:
        try:
            raw = fetch_text(url, timeout=20)
        except Exception as exc:
            print(f"[warn] failed to fetch {source_tag} ({url}): {exc}")
            continue
        parsed = parse_m3u(raw, default_group, source_tag)
        print(f"[fetch] {source_tag}: parsed {len(parsed)} usable streams")
        for ch in parsed:
            if ch["url"] in seen_urls:
                continue
            key = (ch["country"].lower(), norm_key(ch["title"]))
            if key in priority_keys or key in seen_name_country:
                continue
            seen_urls.add(ch["url"])
            seen_name_country.add(key)
            all_channels.append(ch)

    if probe_local:
        candidates = [
            ch
            for ch in all_channels
            if not ch["priority"]
            and (
                ch["sports"]
                or ch["country"] in {"Azerbaijan", "Turkey", "Russia"}
            )
        ]
        # Probe ALL sports candidates first, then Azerbaijan, Turkey, and Russia channels.
        candidates.sort(
            key=lambda c: (
                0 if c["sports"] else 1,
                0 if c["country"] == "Azerbaijan" else 1 if c["lang"] in {"TR", "RU", "EN", "ES"} else 2,
                0 if c["url"].startswith("https://") else 1,
                0 if c["source"] == "free_tv" else 1,
            )
        )
        probe_pool = candidates[:800]
        print(f"[probe] checking {len(probe_pool)} Baku candidate streams...")
        t0 = time.time()
        hard_failed: set[str] = set()
        with ThreadPoolExecutor(max_workers=32) as pool:
            futs = {pool.submit(probe_stream, ch["url"], 3.5): ch for ch in probe_pool}
            for fut in as_completed(futs):
                ch = futs[fut]
                ok = fut.result()
                ch["verified"] = ok
                if not ok:
                    hard_failed.add(ch["url"])
        live_count = sum(1 for ch in probe_pool if ch["verified"])
        print(f"[probe] {live_count}/{len(probe_pool)} verified LIVE from Baku in {time.time() - t0:.1f}s")
    else:
        hard_failed = set()

    def rank_key(ch: dict) -> tuple:
        lang_pref = {"AZ": 0, "TR": 1, "RU": 2, "EN": 3, "ES": 4}.get(ch["lang"], 5)
        return (
            0 if ch["priority"] else 1,
            ch.get("priority_order", 999),
            0 if ch["verified"] else 1,
            lang_pref,
            0 if ch["source"] == "free_tv" else 1,
            0 if ch["url"].startswith("https://") else 1,
            1 if ch["geo"] or ch["not_247"] else 0,
            ch["title"].lower(),
        )

    # Football & Sports list
    sports_candidates = [ch for ch in all_channels if ch["sports"]]
    if probe_local:
        sports_channels = [
            ch for ch in sports_candidates
            if ch["priority"] or (ch["verified"] and ch["url"] not in hard_failed)
        ]
    else:
        sports_channels = [
            ch for ch in sports_candidates
            if ch["priority"] or ch["source"] == "free_tv" or (ch["url"].startswith("https://") and not ch["not_247"])
        ]
    sports_channels.sort(key=rank_key)
    sports_channels = sports_channels[:120]

    def build_tab(predicate, limit: int = 200) -> list[dict]:
        items = [ch for ch in all_channels if predicate(ch)]
        if probe_local:
            # Keep verified items + unprobed Free-TV fallbacks; exclude probed hard failures.
            items = [ch for ch in items if ch["priority"] or ch["url"] not in hard_failed]
        items.sort(key=rank_key)
        return items[:limit]

    az_channels = build_tab(lambda c: c["country"] == "Azerbaijan" or c["lang"] == "AZ", 120)
    tr_channels = build_tab(lambda c: c["country"] == "Turkey" or c["lang"] == "TR", 200)
    ru_channels = build_tab(lambda c: c["country"] == "Russia" or c["lang"] == "RU", 200)
    en_channels = build_tab(lambda c: c["country"] in ENGLISH_COUNTRIES or c["lang"] == "EN", 200)
    es_channels = build_tab(lambda c: c["country"] in SPANISH_COUNTRIES or c["lang"] == "ES", 200)

    # Countries A-Z from Free-TV + merged AZ/TR/RU/ES
    by_country: dict[str, list[dict]] = {}
    for ch in all_channels:
        c_name = ch["country"]
        if not c_name or c_name == "International":
            continue
        if ch["source"] != "free_tv" and not ch["priority"] and c_name not in {"Azerbaijan", "Turkey", "Russia", "Spain"}:
            continue
        if probe_local and not ch["priority"] and ch["url"] in hard_failed:
            continue
        by_country.setdefault(c_name, []).append(ch)

    countries_sorted: dict[str, list[dict]] = {}
    for c_name in sorted(by_country.keys(), key=lambda s: s.lower()):
        clist = sorted(by_country[c_name], key=rank_key)[:200]
        if clist:
            countries_sorted[c_name] = clist

    return {
        "sports": sports_channels,
        "az": az_channels,
        "tr": tr_channels,
        "ru": ru_channels,
        "en": en_channels,
        "es": es_channels,
        "countries": countries_sorted,
    }


def channel_to_msx_item(ch: dict) -> dict:
    if ch["priority"] and ch["badge"]:
        header = f"{{txt:msx-green:{ch['badge']}}}"
    elif ch["verified"]:
        header = f"{{txt:msx-green:LIVE}} • {ch['country']}"
    else:
        header = ch["country"]

    item = {
        "title": ch["title"],
        "titleHeader": header,
        "titleFooter": ch["category"] or "Live TV",
        "playerLabel": f"{ch['title']} ({ch['country']})",
        "action": f"video:{ch['url']}",
    }
    if ch["logo"].startswith("https://"):
        item["image"] = ch["logo"]
    return item


def make_msx_list_page(headline: str, channels: list[dict]) -> dict:
    return {
        "type": "list",
        "headline": headline,
        "template": {
            "type": "separate",
            "layout": "0,0,3,3",
            "color": "msx-glass",
            "icon": "msx-white-soft:live-tv",
            "imageFiller": "default",
            "live": {
                "type": "playback",
                "action": "player:show",
            },
            "properties": {
                "label:duration": "LIVE",
                "label:extension": "{ico:msx-red:fiber-manual-record}",
            },
        },
        "items": [channel_to_msx_item(ch) for ch in channels],
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build MSX & Web IPTV portal files.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--probe-local", action="store_true", help="Probe streams locally from Baku")
    group.add_argument("--ci", action="store_true", help="Build without geo-sensitive HTTP probing")
    args = parser.parse_args()

    catalog = build_channel_catalog(probe_local=args.probe_local)

    # .nojekyll so GitHub Pages serves everything cleanly
    (ROOT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # MSX entry points (root + /msx/)
    start_payload = {
        "name": "Baku Global TV",
        "version": "1.0.0",
        "parameter": f"menu:{BASE_URL}/msx/menu.json",
    }
    write_json(ROOT_DIR / "start.json", start_payload)
    write_json(ROOT_DIR / "msx" / "start.json", start_payload)

    menu_payload = {
        "headline": "Baku Global TV",
        "menu": [
            {"icon": "sports-soccer", "label": "Football & Sports", "data": f"{BASE_URL}/msx/pages/football_sports.json"},
            {"icon": "live-tv", "label": "Azerbaijan", "data": f"{BASE_URL}/msx/pages/az.json"},
            {"icon": "live-tv", "label": "Turkey", "data": f"{BASE_URL}/msx/pages/tr.json"},
            {"icon": "live-tv", "label": "Russian", "data": f"{BASE_URL}/msx/pages/ru.json"},
            {"icon": "live-tv", "label": "English (UK & US)", "data": f"{BASE_URL}/msx/pages/en.json"},
            {"icon": "live-tv", "label": "Spanish", "data": f"{BASE_URL}/msx/pages/es.json"},
            {"icon": "public", "label": "All Countries (A-Z)", "data": f"{BASE_URL}/msx/pages/countries.json"},
        ],
    }
    write_json(ROOT_DIR / "msx" / "menu.json", menu_payload)

    pages = [
        ("football_sports.json", "Football & Champions League", catalog["sports"]),
        ("az.json", "Azerbaijan Live TV", catalog["az"]),
        ("tr.json", "Turkey Live TV", catalog["tr"]),
        ("ru.json", "Russian Live TV", catalog["ru"]),
        ("en.json", "English (UK, US & Global)", catalog["en"]),
        ("es.json", "Spanish Live TV", catalog["es"]),
    ]
    for filename, headline, items in pages:
        write_json(ROOT_DIR / "msx" / "pages" / filename, make_msx_list_page(headline, items))

    # Clean stale country JSON files
    countries_dir = ROOT_DIR / "msx" / "countries"
    if countries_dir.exists():
        for old_file in countries_dir.glob("*.json"):
            old_file.unlink()

    country_index_items = []
    used_slugs: set[str] = set()
    country_slug_map: dict[str, str] = {}

    for c_name, clist in catalog["countries"].items():
        slug = slugify(c_name)
        while slug in used_slugs:
            slug += "-2"
        used_slugs.add(slug)
        country_slug_map[c_name] = slug

        write_json(countries_dir / f"{slug}.json", make_msx_list_page(f"{c_name} ({len(clist)})", clist))
        country_index_items.append(
            {
                "title": c_name,
                "titleFooter": f"{len(clist)} Channels",
                "action": f"content:{BASE_URL}/msx/countries/{slug}.json",
            }
        )

    countries_page = {
        "type": "list",
        "headline": f"All Countries ({len(country_index_items)})",
        "template": {
            "type": "separate",
            "layout": "0,0,3,2",
            "color": "msx-glass",
            "icon": "msx-white-soft:public",
        },
        "items": country_index_items,
    }
    write_json(ROOT_DIR / "msx" / "pages" / "countries.json", countries_page)

    # Compact catalog for Web Smart-TV Player (index.html)
    def web_entry(ch: dict) -> dict:
        return {
            "t": ch["title"],
            "c": ch["country"],
            "l": ch["lang"],
            "g": ch["badge"] or ch["category"],
            "i": ch["logo"],
            "u": ch["url"],
            "v": ch["verified"],
        }

    web_catalog = {
        "updated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "tabs": {
            "sports": [web_entry(c) for c in catalog["sports"]],
            "az": [web_entry(c) for c in catalog["az"]],
            "tr": [web_entry(c) for c in catalog["tr"]],
            "ru": [web_entry(c) for c in catalog["ru"]],
            "en": [web_entry(c) for c in catalog["en"]],
            "es": [web_entry(c) for c in catalog["es"]],
        },
        "countries": {
            c_name: [web_entry(c) for c in clist]
            for c_name, clist in catalog["countries"].items()
        },
    }
    write_json(ROOT_DIR / "data" / "catalog.json", web_catalog)
    print(
        f"[done] sports={len(catalog['sports'])}, az={len(catalog['az'])}, tr={len(catalog['tr'])}, "
        f"ru={len(catalog['ru'])}, en={len(catalog['en'])}, es={len(catalog['es'])}, countries={len(catalog['countries'])}"
    )


if __name__ == "__main__":
    main()
