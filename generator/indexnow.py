# -*- coding: utf-8 -*-
"""把新增文章的 URL 推给 IndexNow（Bing / Yandex / Seznam / Naver）。

用法：
    python3 generator/indexnow.py /tmp/jf_new.json      # 等待新页面上线后推送
"""
import json, sys, time, urllib.request

BASE = "https://jufang.nhpwr.com"
KEY = "fe787c74802a0fe86c1f8f0bca2b09d2"
API = "https://api.indexnow.org/indexnow"


def urls_from(items):
    out = [BASE + "/", BASE + "/news/", BASE + "/en/", BASE + "/en/news/",
           BASE + "/sitemap.xml", BASE + "/en/sitemap.xml"]
    for it in items:
        out.append(f"{BASE}/news/{it['cat']}/{it['slug']}/")
        out.append(f"{BASE}/en/news/{it['cat']}/{it['slug']}/")
    seen, u = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            u.append(x)
    return u


def ok(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def wait_live(urls, limit=180):
    t0 = time.time()
    while time.time() - t0 < limit:
        if all(ok(u) for u in urls):
            return True
        time.sleep(20)
    return False


def submit(urls):
    payload = json.dumps({"host": "jufang.nhpwr.com", "key": KEY,
                          "keyLocation": f"{BASE}/{KEY}.txt", "urlList": urls}).encode()
    req = urllib.request.Request(API, data=payload, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read().decode()[:200]


def main():
    items = json.load(open(sys.argv[1], encoding="utf-8"))
    urls = urls_from(items)
    live = wait_live([f"{BASE}/news/{i['cat']}/{i['slug']}/" for i in items])
    print(f"new urls {len(urls)} live={live}")
    print(submit(urls))


if __name__ == "__main__":
    main()
