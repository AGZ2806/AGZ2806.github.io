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
PROBE_CACHE_PATH = ROOT_DIR / "data" / "baku_probe_cache.json"
USER_AGENT = (
    "Mozilla/5.0 (SMART-TV; LINUX; Tizen 7.0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) 94.0.4606.31/7.0 TV Safari/537.36"
)

UPSTREAM_SOURCES = [
    ("free_tv", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8", None),
    ("tdt_es", "https://www.tdtchannels.com/lists/tv.m3u8", "Spain"),
    ("qazim_tr", "https://qazim.github.io/IPTV/all_channels.m3u", "Turkey"),
    ("ngrch_ru", "https://ngrch.github.io/iptv/ru_full.m3u", "Russia"),
    ("iptv_az", "https://iptv-org.github.io/iptv/countries/az.m3u", "Azerbaijan"),
    ("iptv_tr", "https://iptv-org.github.io/iptv/countries/tr.m3u", "Turkey"),
    ("iptv_us", "https://iptv-org.github.io/iptv/countries/us.m3u", "United States"),
    ("iptv_uk", "https://iptv-org.github.io/iptv/countries/uk.m3u", "United Kingdom"),
    ("iptv_es", "https://iptv-org.github.io/iptv/countries/es.m3u", "Spain"),
]

# Official HTTPS CDN feeds scoped to AZ, TR, RU, UK/US (EN), and Spain (ES),
# all re-verified by 3-stage video segment streaming during --probe-local.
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
        "title": "İctimai TV HD",
        "country": "Azerbaijan",
        "lang": "AZ",
        "badge": "UEFA & National • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "https://upload.wikimedia.org/wikipedia/commons/thumb/4/43/%C4%B0ctimai_TV_%282021%29.png/120px-%C4%B0ctimai_TV_%282021%29.png",
        "url": "https://live.itv.az/itv.m3u8",
        "allow_expired_ssl": True,
    },
    {
        "title": "beIN SPORTS XTRA HD",
        "country": "United States",
        "lang": "EN",
        "badge": "Live Football • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://bein-xtra-bein.amagi.tv/playlist.m3u8",
    },
    {
        "title": "beIN SPORTS XTRA Español",
        "country": "United States",
        "lang": "ES",
        "badge": "Fútbol en Vivo • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://dc1644a9jazgj.cloudfront.net/beIN_Sports_Xtra_Espanol.m3u8",
    },
    {
        "title": "FIFA+ HD",
        "country": "United Kingdom",
        "lang": "EN",
        "badge": "Official FIFA • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://95cedebd.wurl.com/master/f36d25e7e52f1ba8d7e56eb859c636563214f541/Vml6aW9fRklGQVBsdXNFbmdsaXNoX0hMUw/playlist.m3u8",
    },
    {
        "title": "FIFA+ USA HD",
        "country": "United States",
        "lang": "EN",
        "badge": "Official FIFA US • 720p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://d2w9q46ikgrcwx.cloudfront.net/v1/master/3722c60a815c199d9c0ef36c5b73da68a62b09d1/cc-of5cbk3sav3w5/v1/sysdata_s_p_a_fifa_7/samsungheadend_us/latest/main/hls/playlist.m3u8",
    },
    {
        "title": "Real Madrid TV (EN)",
        "country": "Spain",
        "lang": "EN",
        "badge": "Official Club TV • HD",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://rmtv.akamaized.net/hls/live/2043154/rmtv-en-web/master.m3u8",
    },
    {
        "title": "Real Madrid TV (ES)",
        "country": "Spain",
        "lang": "ES",
        "badge": "Official Club TV • HD",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://rmtv.akamaized.net/hls/live/2043153/rmtv-es-web/master.m3u8",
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
        "title": "NBC Sports NOW",
        "country": "United States",
        "lang": "EN",
        "badge": "Official NBC Sports • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://d4whmvwm0rdvi.cloudfront.net/10007/99993008/hls/master.m3u8?ads.xumo_channelId=99993008",
    },
    {
        "title": "Red Bull TV HD",
        "country": "United States",
        "lang": "EN",
        "badge": "Official Red Bull • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://0b73ace69ebb45eaa249bb87837cb958.mediatailor.us-west-2.amazonaws.com/v1/master/ba62fe743df0fe93366eba3a257d792884136c7f/LINEAR-644-WORBUSENFAST-LG_US/644/lgtv/hls/master/playlist.m3u8",
    },
    {
        "title": "Tennis Channel HD",
        "country": "United States",
        "lang": "EN",
        "badge": "Official Tennis • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://cdn-ue1-prod.tsv2.amagi.tv/linear/amg01444-tennischannelth-tennischannelnl-samsungnl/playlist.m3u8",
    },
    {
        "title": "PGA Tour HD",
        "country": "United States",
        "lang": "EN",
        "badge": "Official PGA • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://d11k1mnrgfposz.cloudfront.net/playlist.m3u8",
    },
    {
        "title": "NHL Network HD",
        "country": "United States",
        "lang": "EN",
        "badge": "Official NHL • 1080p",
        "category": "Sports",
        "sports": True,
        "logo": "",
        "url": "https://nhl-firetv.amagi.tv/playlist.m3u8",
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
    {
        "title": "Kanal D HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "National • 1080p",
        "category": "General",
        "sports": False,
        "logo": "https://i.imgur.com/ULv7b06.png",
        "url": "https://demiroren.daioncdn.net/kanald/kanald_1080p.m3u8?app=kanald_web",
    },
    {
        "title": "Show TV HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "National • 1080p",
        "category": "General",
        "sports": False,
        "logo": "",
        "url": "https://ciner.daioncdn.net/showtv/showtv_1080p.m3u8?app=showtv_web",
    },
    {
        "title": "ATV HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "National & Turkish Cup",
        "category": "General",
        "sports": False,
        "logo": "",
        "url": "https://rnttwmjcin.turknet.ercdn.net/lcpmvefbyo/atv/atv.m3u8",
    },
    {
        "title": "Star TV HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "National • HD",
        "category": "General",
        "sports": False,
        "logo": "",
        "url": "https://dogus.daioncdn.net/startv/startv.m3u8?app=a20ac41e-bdc3-4aa1-934d-26b484480ac9",
    },
    {
        "title": "TRT Turk HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "International • 1440p",
        "category": "General",
        "sports": False,
        "logo": "",
        "url": "https://tv-trtturk.medya.trt.com.tr/master.m3u8",
    },
    {
        "title": "TRT Haber HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "News • 1440p",
        "category": "News",
        "sports": False,
        "logo": "",
        "url": "https://tv-trthaber.medya.trt.com.tr/master.m3u8",
    },
    {
        "title": "TRT Avaz HD",
        "country": "Turkey",
        "lang": "TR",
        "badge": "Turkic World • 720p",
        "category": "General",
        "sports": False,
        "logo": "",
        "url": "https://tv-trtavaz.medya.trt.com.tr/master.m3u8",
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
    r"(?:(?:^|[^a-z0-9])\+?tdp\b|\b(?:sports?|spor|futbol|football|soccer|match!|match\s*tv|матч|golazo|"
    r"barca|barça|real\s*madrid|uefa|fifa|eurosport|espn|fox\s*sports|cbs\s*sports|nbc\s*sports|tnt\s*sports|"
    r"bein|dazn|arena\s*sport|htspor|fb\s*tv|bjk|gs\s*tv|tivibu\s*spor|teledeporte|betis|sevilla|"
    r"fenerbahce|galatasaray|khl|nba|nhl|mlb|pga|ufc|boxing|boks|tennis|golf|cricket|willow|motorsport|red\s*bull)\b)",
    re.IGNORECASE,
)

MAINSTREAM_RE = re.compile(
    r"(?:(?:^|[^a-z0-9])\+?tdp\b|\b(?:cbc\s*sport|aztv|az\s*tv|baku\s*tv|mədəniyyət|ictimai|xəzər|xezer|ayaz|"
    r"матч|первый|россия\s*1|россия\s*24|россия\s*к|культура|нтв|стс|тнт|рен\s*тв|пятница|звезда|мир\s*24|мир|муз-тв|карусель|твц|"
    r"bein|fifa|uefa|real\s*madrid|barca|barça|teledeporte|rtve|la\s*1|la\s*2|24h|antena\s*3|lasexta|la\s*sexta|cuatro|telecinco|gol|betis|sevilla|"
    r"trt|atv|kanal\s*d|show\s*tv|show\s*hd|star\s*tv|a\s*spor|htspor|tivibu|habertürk|haberturk|haber\s*global|tgrt|halk\s*tv|beyaz|euro\s*d|teve2|kanal\s*7|"
    r"nbc\s*(?:news|sports|lx)|cbs\s*(?:news|sports)|abc\s*(?:news|australia)|fox\s*(?:news|sports|weather)|pbs|cnn|bbc|sky\s*news|sky\s*sports|euronews|bloomberg|cnbc|al\s*jazeera|france\s*24|dw|red\s*bull|tennis\s*channel|pga|nhl|mlb|motorvision|dazn|"
    r"nhk|cgtn|arirang|trt\s*world)\b)",
    re.IGNORECASE,
)

SKETCHY_HOST_RE = re.compile(
    r"(?:raw\.githubusercontent\.com|github\.io|workers\.dev|alwaysdata\.net|ddns\.net|hopto\.org|zapto\.org|sytes\.net|myftp\.|"
    r"catcast\.tv|vavoo\.to|cinerama\.uz|merlive\.am|televizor-24|thestream\.|iptv-24\.net|"
    r"siteyaptim\.live|aynascope\.net|webcaster\.pro|flussonic\.|bonus-tv\.ru|proofix\.ru|"
    r"otcnet\.ru|vintera\.tv|jmp2\.uk|fonbet\.|smartplaytv\.in|youtube\.com|youtu\.be|twitch\.tv|dailymotion\.com)",
    re.IGNORECASE,
)
SKETCHY_TLD_RE = re.compile(r"\.(?:cyou|xyz|lat|top|click|tk|ml|ga|cf)$", re.IGNORECASE)
SD_TAG_RE = re.compile(r"\((?:576p|540p|480p|360p|240p|180p)\)|_(?:480|360)p?\.m3u8", re.IGNORECASE)
CLUTTER_RE = re.compile(
    r"(?:\s[+-]\d+\b|\bTJK\b|\bFON\s*TV\b|\bCornhole\b|\bPoker\b|\b(?:radio|радио|фм)\b|\bFM\b|azeri-muzik|Catcast)",
    re.IGNORECASE,
)
DUP_SUFFIX_RE = re.compile(r"\s*\([1-9]\)\s*$")

ATTR_RE = re.compile(r'([a-zA-Z0-9_-]+)="([^"]*)"')
MARKER_RE = re.compile(r"(?:\[(?:Geo-blocked|Not 24/7)\]|[ⓈⒼⓎ])", re.IGNORECASE)
PREFERRED_LANGS = {"AZ", "TR", "RU", "EN", "ES"}


def is_legit_stream_url(url: str) -> tuple[bool, str]:
    if url.startswith("http://ciner.daioncdn.net/"):
        url = "https://" + url[len("http://"):]
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or parsed.port not in (None, 443) or not host:
        return False, url
    if re.match(r"^\d+\.\d+\.\d+\.\d+$", host) or ":" in host:
        return False, url
    if SKETCHY_HOST_RE.search(url) or SKETCHY_TLD_RE.search(host):
        return False, url
    return True, url


def format_res(height: int) -> str:
    if height >= 2160:
        return "4K UHD"
    if height >= 1440:
        return "1440p QHD"
    if height >= 1080:
        return "1080p Full HD"
    if height >= 720:
        return "720p HD"
    return "HD Live"


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_title(raw_title: str) -> tuple[str, bool, bool]:
    geo = "[geo-blocked]" in raw_title.lower() or "Ⓖ" in raw_title
    not_247 = "[not 24/7]" in raw_title.lower()
    cleaned = MARKER_RE.sub("", raw_title)
    cleaned = DUP_SUFFIX_RE.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -|\t\r\n")
    return cleaned, geo, not_247


def norm_key(title: str) -> str:
    s = re.sub(r"\((?:1080p|720p|576p|480p|360p|4k|uhd|hd|sd|\d+)\)", "", title, flags=re.IGNORECASE)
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
    if country in {"Russia", "Belarus"} or source_tag == "ngrch_ru":
        return "RU"
    if country in SPANISH_COUNTRIES or source_tag in {"iptv_es", "tdt_es"}:
        return "ES"
    if country in ENGLISH_COUNTRIES or source_tag in {"iptv_us", "iptv_uk"}:
        return "EN"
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
        if not stream_url or has_referrer:
            continue

        ok_url, stream_url = is_legit_stream_url(stream_url)
        if not ok_url:
            continue

        group_title = attrs.get("group-title", "")
        if " | " in raw_title or SD_TAG_RE.search(f"{raw_title} {stream_url}") or CLUTTER_RE.search(f"{raw_title} {group_title}"):
            continue

        title, geo, not_247 = clean_title(raw_title or attrs.get("tvg-name", ""))
        if source_tag == "qazim_tr":
            title = re.sub(r"^TR:\s*", "", title, flags=re.IGNORECASE).strip()
        if not title:
            continue

        if source_tag in {"iptv_us", "iptv_uk", "iptv_es", "iptv_tr", "ngrch_ru"} and not MAINSTREAM_RE.search(title):
            continue

        effective_default = default_group
        if source_tag == "qazim_tr":
            gt_low = group_title.strip().lower()
            if gt_low == "azeri":
                effective_default = "Azerbaijan"
            elif gt_low == "rus":
                effective_default = "Russia"

        country = resolve_country(attrs.get("tvg-country", ""), group_title, effective_default)
        category = group_title if group_title and group_title.lower() != country.lower() else ("Sports" if is_sports_channel(title, group_title, source_tag) else "Live TV")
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
                "height": 0,
                "res_label": "",
                "source": source_tag,
            }
        )
    return channels


def probe_real_stream(url: str, title: str = "", timeout: float = 4.5, allow_expired_ssl: bool = False) -> tuple[bool, int, str]:
    ctx = ssl._create_unverified_context() if allow_expired_ssl else ssl.create_default_context()
    headers = {"User-Agent": USER_AGENT}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            if resp.status != 200:
                return False, 0, ""
            raw = resp.read(16384)
        if raw[:1] == b"\x47" and len(raw) >= 4096:
            return True, 720, "720p HD"

        text = raw.decode("utf-8", errors="ignore")
        if "#EXTM3U" not in text or "#EXT-X-ENDLIST" in text:
            return False, 0, ""

        lines = text.splitlines()
        variants: list[tuple[int, int, str]] = []
        for idx, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF"):
                res_m = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
                bw_m = re.search(r"BANDWIDTH=(\d+)", line)
                h = int(res_m.group(2)) if res_m else 0
                bw = int(bw_m.group(1)) if bw_m else 0
                for j in range(idx + 1, len(lines)):
                    cand = lines[j].strip()
                    if cand and not cand.startswith("#"):
                        variants.append((h, bw, cand))
                        break

        if variants:
            best_h, best_bw, best_uri = max(variants, key=lambda x: (x[0], x[1]))
            if 0 < best_h < 720:
                return False, best_h, "SD"
            if best_h == 0 and 0 < best_bw < 1_500_000:
                return False, 480, "low-bw"
            variant_url = urllib.parse.urljoin(url, best_uri)
            with urllib.request.urlopen(urllib.request.Request(variant_url, headers=headers), timeout=timeout, context=ctx) as r2:
                if r2.status != 200:
                    return False, 0, ""
                raw2 = r2.read(16384)
            if raw2[:1] == b"\x47" and len(raw2) >= 4096:
                h_eff = best_h or 720
                return True, h_eff, format_res(h_eff)
            sm = raw2.decode("utf-8", errors="ignore")
            if "#EXT-X-ENDLIST" in sm or "block" in sm.lower():
                return False, 0, ""
            if "#EXT-X-KEY" in sm and "METHOD=NONE" not in sm:
                return False, 0, ""
            segs = [l.strip() for l in sm.splitlines() if l.strip() and not l.strip().startswith("#")]
            if not segs:
                return False, 0, ""
            seg_url = urllib.parse.urljoin(variant_url, segs[0])
        else:
            if "block" in text.lower() or ("#EXT-X-KEY" in text and "METHOD=NONE" not in text):
                return False, 0, ""
            segs = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
            if not segs:
                return False, 0, ""
            seg_url = urllib.parse.urljoin(url, segs[0])
            hint = f"{title} {url}".lower()
            best_h = 1080 if "1080" in hint else 720

        if "block" in seg_url.lower():
            return False, 0, ""

        with urllib.request.urlopen(urllib.request.Request(seg_url, headers=headers), timeout=timeout, context=ctx) as r3:
            if r3.status != 200:
                return False, 0, ""
            seg_bytes = r3.read(16384)
        if len(seg_bytes) < 4096 or seg_bytes.lstrip().startswith(b"<"):
            return False, 0, ""

        h_eff = best_h or 720
        return True, h_eff, format_res(h_eff)
    except Exception:
        return False, 0, ""


def is_mainstream_brand(title: str) -> bool:
    return bool(MAINSTREAM_RE.search(title))


def is_real_country(name: str) -> bool:
    if not name or name == "International" or "(" in name:
        return False
    low = name.lower()
    return not low.startswith(("news", "music", "doc", "vod"))


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "international"


def build_channel_catalog(probe_local: bool, probe_new: bool = False) -> dict:
    all_channels: list[dict] = []
    seen_urls: set[str] = set()
    name_counts: dict[tuple[str, str], int] = {}
    priority_keys: set[tuple[str, str]] = set()

    for idx, p in enumerate(PRIORITY_CHANNELS):
        ok_url, clean_u = is_legit_stream_url(p["url"])
        if not ok_url:
            continue
        item = {
            **p,
            "url": clean_u,
            "priority": True,
            "geo": False,
            "not_247": False,
            "has_ua": False,
            "verified": not (probe_local or probe_new),
            "height": 1080 if "1080" in p.get("badge", "") else 720,
            "res_label": "1080p Full HD" if "1080" in p.get("badge", "") else "720p HD",
            "source": "priority",
            "priority_order": idx,
        }
        all_channels.append(item)
        seen_urls.add(item["url"])
        key = (item["country"].lower(), norm_key(item["title"]))
        name_counts[key] = name_counts.get(key, 0) + 1
        priority_keys.add(key)

    for source_tag, url, default_group in UPSTREAM_SOURCES:
        try:
            raw = fetch_text(url, timeout=20)
        except Exception as exc:
            print(f"[warn] failed to fetch {source_tag} ({url}): {exc}")
            continue
        parsed = parse_m3u(raw, default_group, source_tag)
        print(f"[fetch] {source_tag}: parsed {len(parsed)} official-CDN HD candidate streams")
        for ch in parsed:
            if ch["url"] in seen_urls:
                continue
            key = (ch["country"].lower(), norm_key(ch["title"]))
            if key in priority_keys or name_counts.get(key, 0) >= 3:
                continue
            seen_urls.add(ch["url"])
            name_counts[key] = name_counts.get(key, 0) + 1
            all_channels.append(ch)

    cache = {}
    if not probe_local and PROBE_CACHE_PATH.exists():
        try:
            cache = json.loads(PROBE_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    verified_map: dict[str, dict] = {} if probe_local else dict(cache.get("verified", {}))
    hard_failed: set[str] = set() if probe_local else set(cache.get("blocked", []))

    if not probe_local:
        for ch in all_channels:
            if ch["url"] in verified_map:
                ch["verified"] = True
                ch["height"] = verified_map[ch["url"]].get("height", 720)
                ch["res_label"] = verified_map[ch["url"]].get("res", "720p HD")
            elif ch["url"] in hard_failed:
                ch["verified"] = False

    if probe_local or probe_new:
        def probe_order(c: dict) -> tuple:
            in_pref = c["lang"] in PREFERRED_LANGS
            return (
                0 if c["priority"] else 1,
                0 if (c["sports"] and in_pref) else 1,
                0 if c["country"] == "Azerbaijan" else 1 if in_pref else 2,
                0 if is_mainstream_brand(c["title"]) else 1,
                0 if c["source"] in {"free_tv", "tdt_es", "qazim_tr"} else 1,
                c.get("priority_order", 999),
            )

        if probe_new:
            candidates = [
                ch for ch in all_channels
                if (
                    ch.get("allow_expired_ssl")
                    or ((ch["priority"] or ch["lang"] in PREFERRED_LANGS) and ch["url"] not in verified_map and ch["url"] not in hard_failed)
                )
            ]
        else:
            candidates = [
                ch for ch in all_channels
                if ch["priority"] or ch["lang"] in PREFERRED_LANGS or is_real_country(ch["country"])
            ]
        candidates.sort(key=probe_order)
        probe_pool = candidates[:1400]
        print(f"[probe] running 3-stage HD segment check on {len(probe_pool)} Baku streams...")
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=48) as pool:
            futs = {
                pool.submit(probe_real_stream, ch["url"], ch["title"], 4.5, bool(ch.get("allow_expired_ssl"))): ch
                for ch in probe_pool
            }
            for fut in as_completed(futs):
                ch = futs[fut]
                ok, height, res_label = fut.result()
                ch["verified"] = ok
                ch["height"] = height
                ch["res_label"] = res_label
                if ok:
                    verified_map[ch["url"]] = {"height": height, "res": res_label}
                    hard_failed.discard(ch["url"])
                else:
                    hard_failed.add(ch["url"])
        live_count = sum(1 for ch in probe_pool if ch["verified"])
        print(f"[probe] {live_count}/{len(probe_pool)} passed 3-stage HD video check in {time.time() - t0:.1f}s")
        write_json(
            PROBE_CACHE_PATH,
            {
                "updated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
                "verified": verified_map,
                "blocked": sorted(hard_failed),
            },
        )

    def rank_key(ch: dict) -> tuple:
        lang_pref = {"AZ": 0, "TR": 1, "EN": 2, "ES": 3, "RU": 4}.get(ch["lang"], 5)
        return (
            0 if ch["priority"] else 1,
            ch.get("priority_order", 999),
            0 if ch["verified"] else 1,
            0 if is_mainstream_brand(ch["title"]) else 1,
            -ch.get("height", 0),
            lang_pref,
            0 if ch["source"] in {"free_tv", "tdt_es", "qazim_tr"} else 1,
            ch["title"].lower(),
        )

    def dedupe_sorted(items: list[dict], limit: int) -> list[dict]:
        ordered = sorted(items, key=rank_key)
        out: list[dict] = []
        seen_keys: set[tuple[str, str]] = set()
        for ch in ordered:
            k = (ch["country"].lower(), norm_key(ch["title"]))
            if k in seen_keys:
                continue
            seen_keys.add(k)
            out.append(ch)
            if len(out) >= limit:
                break
        return out

    # Football & Sports list — strictly AZ, TR, RU, EN (UK/US), ES (Spain) verified HD streams
    sports_candidates = [
        ch for ch in all_channels
        if ch["sports"] and ch["lang"] in PREFERRED_LANGS and ch["verified"] and ch["url"] not in hard_failed
    ]
    sports_channels = dedupe_sorted(sports_candidates, 120)

    def build_tab(predicate, limit: int = 200) -> list[dict]:
        items = [
            ch for ch in all_channels
            if predicate(ch) and ch["verified"] and ch["url"] not in hard_failed
        ]
        return dedupe_sorted(items, limit)

    az_channels = build_tab(lambda c: c["country"] == "Azerbaijan" or c["lang"] == "AZ", 120)
    tr_channels = build_tab(lambda c: c["country"] == "Turkey" or c["lang"] == "TR", 200)
    ru_channels = build_tab(lambda c: c["country"] == "Russia" or c["lang"] == "RU", 200)
    en_channels = build_tab(lambda c: c["lang"] == "EN", 200)
    es_channels = build_tab(lambda c: c["lang"] == "ES", 200)

    # Countries A-Z (clean real countries only, free of probed dead/geo-blocked feeds)
    by_country: dict[str, list[dict]] = {}
    for ch in all_channels:
        c_name = ch["country"]
        if not is_real_country(c_name):
            continue
        if ch["url"] in hard_failed:
            continue
        if ch["source"] not in {"free_tv", "tdt_es", "qazim_tr", "priority"} and not ch["verified"]:
            continue
        by_country.setdefault(c_name, []).append(ch)

    countries_sorted: dict[str, list[dict]] = {}
    for c_name in sorted(by_country.keys(), key=lambda s: s.lower()):
        clist = dedupe_sorted(by_country[c_name], 200)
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

    res_str = ch.get("res_label") or format_res(ch.get("height", 720))
    cat = ch.get("category") or "Live TV"
    footer = f"{res_str} • {cat}" if cat != "Live TV" else res_str

    item = {
        "title": ch["title"],
        "titleHeader": header,
        "titleFooter": footer,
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
    group.add_argument("--probe-new", action="store_true", help="Probe only uncached streams locally using Baku cache")
    group.add_argument("--ci", action="store_true", help="Build without geo-sensitive HTTP probing")
    args = parser.parse_args()

    catalog = build_channel_catalog(probe_local=args.probe_local, probe_new=args.probe_new)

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
            "g": ch["badge"] or ch.get("res_label") or ch["category"],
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
