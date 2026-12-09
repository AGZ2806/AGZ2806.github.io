# Baku Global TV — Free Open-Source Smart TV IPTV Portal

Serverless custom Smart TV portal powered by [Free-TV/IPTV](https://github.com/Free-TV/IPTV) and [iptv-org/iptv](https://github.com/iptv-org/iptv), tailored for watching European football, UEFA Champions League, and live global TV from Baku.

## Samsung Smart TV Setup (Media Station X)

1. On your Samsung Smart TV, open **Apps** and install **Media Station X** *(free)*.
2. Open **Media Station X** and go to **Settings → Start Parameter → Setup**.
3. Turn **Security Lock ON (HTTPS)** *(lock icon on the on-screen keyboard)*.
4. Type **`agz2806.github.io`** and confirm.

## Web Smart-TV / Browser Player

Open **https://agz2806.github.io** in any browser (laptop, phone, or Samsung Internet) for tabs across **Football & Sports**, **Azerbaijan**, **Turkey**, **Russian**, **English**, **Spanish**, and **All Countries**.

## Daily Auto-Update

GitHub Actions automatically runs `scripts/build_portal.py --ci` daily while preserving Baku-verified sports streams (`CBC Sport HD`, `TRT 1 HD`, `TRT Spor HD`, `A Spor HD`, `viju+ Sport HD`, etc.).
