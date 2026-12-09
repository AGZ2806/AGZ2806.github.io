# Baku Global TV — Free Open-Source Smart TV IPTV Portal

Serverless custom Smart TV portal tailored for **720p HD & 1080p+ Full HD** official broadcaster CDNs from Baku, Azerbaijan. Aggregates [Free-TV/IPTV](https://github.com/Free-TV/IPTV), [TDTChannels](https://github.com/LaQuay/TDTChannels), [qazim/IPTV](https://github.com/qazim/IPTV), [ngrch/iptv](https://github.com/ngrch/iptv), and [iptv-org/iptv](https://github.com/iptv-org/iptv) (`az`, `tr`, `us`, `uk`, `es`).

## Key Features (v2)

* **Official HTTPS CDNs Only:** Rejects raw IPs, non-HTTPS ports, unofficial proxies, and `<720p` SD streams.
* **3-Stage Real Video Verification (`--probe-local`):** Verifies `master.m3u8` → highest HD/Full-HD variant `.m3u8` → actual live `.ts`/`.m4s` video segment download (`>= 4096` bytes) directly from Baku while rejecting DRM and `#EXT-X-ENDLIST` geo-block bumper slates.
* **Scoped Languages & Sports:** Football & Sports tab strictly includes Azerbaijani, Turkish, Russian, English (UK/US), and Spanish (Spain) feeds.

## Samsung Smart TV Setup (Media Station X)

1. On your Samsung Smart TV, open **Apps** and install **Media Station X** *(free)*.
2. Open **Media Station X** and go to **Settings → Start Parameter → Setup**.
3. Turn **Security Lock ON (HTTPS)** *(lock icon on the on-screen keyboard)*.
4. Type **`agz2806.github.io`** and confirm.

## Web Smart-TV / Browser Player

Open **https://agz2806.github.io** in any browser for **Football & Sports**, **Azerbaijan**, **Turkey**, **Russian**, **English**, **Spanish**, and **All Countries**.

## Daily Auto-Update

GitHub Actions automatically runs `python scripts/build_portal.py --ci` daily at `03:17 UTC`, reusing [data/baku_probe_cache.json](data/baku_probe_cache.json) so Baku-blocked feeds are never re-added by US runners.
