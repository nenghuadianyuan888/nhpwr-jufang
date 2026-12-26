# -*- coding: utf-8 -*-
"""局放电源站生成器：python3 build.py [--out DIR] [--lang both|zh|en]"""
import os, sys, re, json, math, datetime, shutil
from jinja2 import Environment, FileSystemLoader, select_autoescape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from jf_data import COMPANY, SITE, SERIES, IND, ART_CATS, TITLE_TAIL
import jf_products as JP
import jf_cases as JC
import jf_articles as JA

ROOT = os.path.dirname(HERE)
TPL = os.path.join(HERE, "templates")
ASSETS = os.path.join(HERE, "assets")
OUT = os.environ.get("JF_OUT") or os.path.join(ROOT, "site")
TODAY = datetime.date(2026, 12, 26)
BASE_URL = "https://jufang.nhpwr.com"

CATS = []
for _s in SERIES:
    CATS.append(dict(slug=_s["slug"], name=_s["cn"], en=_s["en"], code=_s["code"],
                     desc=_s["desc"], desc_en=_s["desc_en"], u0=None, count=0))
CAT_BY_CODE = {c["code"]: c for c in CATS}

IMG = json.load(open(os.path.join(ASSETS, "imgmap.json"))) if os.path.exists(os.path.join(ASSETS, "imgmap.json")) else {}


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def img_for(p):
    pool = IMG.get(p["series"]["code"]) or IMG.get("PF") or ["pf-1"]
    return pool[p["id"] % len(pool)]


class Builder:
    def __init__(self, lang="zh"):
        self.lang = lang
        self.base = "" if lang == "zh" else "/en"
        self.out = OUT if lang == "zh" else os.path.join(OUT, "en")
        self.env = Environment(loader=FileSystemLoader(TPL), autoescape=select_autoescape(["html"]),
                               trim_blocks=True, lstrip_blocks=True)
        self.css = ""
        self.products = JP.build_products()
        self.cases = JC.build_cases()
        self.plan = JA.plan(self.lang)
        self.urls = []

    # ---------- utils ----------
    def stat(self):
        return dict(updated=TODAY.strftime("%Y-%m-%d"), pages="@@PAGES@@", sitemap_files=5,
                    sitemap_date=TODAY.strftime("%Y-%m-%d"), schema_types=7,
                    indexnow=TODAY.strftime("%Y-%m-%d %H:%M"),
                    llms="已发布" if self.lang == "zh" else "published",
                    content_date=TODAY.strftime("%Y-%m-%d"),
                    products=f"{len(self.products):,}", cases=f"{len(self.cases):,}",
                    news=f"{len(self.plan):,}", rss="已启用" if self.lang == "zh" else "enabled")

    def date_of(self, i, total=1000):
        d = TODAY - datetime.timedelta(days=int(i * 2.2))
        return d.strftime("%Y-%m-%d")

    def render(self, tpl, path, **ctx):
        nav_cats = [dict(slug=c["slug"], name=(c["name"] if self.lang == "zh" else c["en"]), count=c["count"]) for c in CATS]
        nav_inds = [dict(slug=a["slug"], name=(a["name"] if self.lang == "zh" else a["en"]))
                    for a in self.inds_simple()]
        base_ctx = dict(site=SITE, co=COMPANY, base=self.base, site_url=(BASE_URL + self.base),
                        lang=self.lang, css=self.css, nav_cats=nav_cats, nav_inds=nav_inds,
                        cats=[dict(slug=c["slug"], name=(c["name"] if self.lang == "zh" else c["en"]),
                                   desc=(c["desc"] if self.lang == "zh" else c["desc_en"]),
                                   img="b/" + IMG.get(c["code"], ["pf-1"])[0], count=c["count"]) for c in CATS],
                        news_cats=[dict(slug=k["slug"], name=(k["name"] if self.lang == "zh" else k["en"]),
                                        count=sum(1 for a in self.plan if a["cat"] == k["slug"])) for k in ART_CATS],
                        year=TODAY.year, stat=self.stat(), keywords="",
                        cur_path=("/" + path.lstrip("/")).replace("index.html", ""))
        base_ctx.update(ctx)
        rel = "/" + path.lstrip("/")
        if rel.endswith("index.html"):
            rel = rel[:-len("index.html")]
        if rel.startswith("/en/"):
            rel = rel[3:]
        base_ctx.setdefault("alt_zh", BASE_URL + rel)
        base_ctx.setdefault("alt_en", BASE_URL + "/en" + rel)
        html = self.env.get_template(tpl).render(**base_ctx)
        if self.lang == "en":
            html = self._prefix(html)
        html = self._minify(html)
        full = os.path.join(self.out, path.lstrip("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(html)
        return html

    def _prefix(self, html):
        def rep(m):
            q, path = m.group(1), m.group(2)
            if path.startswith(("/en", "//", "http", "mailto:", "tel:", "/assets")):
                return m.group(0)
            return "=" + q + "/en" + path
        return re.sub(r'=(["\'])(/[^"\']*)', rep, html)

    @staticmethod
    def _minify(html):
        html = re.sub(r"<!--(?!\[if).*?-->", "", html, flags=re.S)
        html = re.sub(r"\n[ \t]+", "\n", html)
        html = re.sub(r"\n{2,}", "\n", html)
        html = re.sub(r">\n<", "><", html)
        return html

    def inds_simple(self):
        out = []
        for a in IND:
            out.append(dict(a, count=sum(1 for c in self.cases if c["ind"]["key"] == a["key"])))
        return out

    def pager(self, basepath, cur, pages):
        def u(n):
            return basepath if n == 1 else f"{basepath}page-{n}.html"
        rng = list(range(max(1, cur - 2), min(pages, cur + 2) + 1))
        return dict(prev=(u(cur - 1) if cur > 1 else None), next=(u(cur + 1) if cur < pages else None),
                    pages=[dict(n=n, url=u(n), cur=(n == cur)) for n in rng])

    def add(self, loc, pri=0.5, freq="weekly"):
        self.urls.append((loc, TODAY.strftime("%Y-%m-%d"), pri, freq))

    # ---------- cards ----------
    def pcard(self, p):
        s = p["series"]
        return dict(model=p["model"], url=f"/products/{s['slug']}/{p['slug']}", img=f"p/{img_for(p)}",
                    cap=p["cap"], kv=p["kv"], amp=p["amp"], pd=s["pd"],
                    series_name=(s["cn"] if self.lang == "zh" else s["en"]),
                    title_short=(f"{p['cap']:g}kVA/{p['kv']:g}kV {s['cn']}" if self.lang == "zh"
                                 else f"{p['cap']:g} kVA / {p['kv']:g} kV {s['en']}"))

    def ncard(self, a, i):
        ex = self.excerpt(a)
        return dict(title=a["title"], url=f"/news/{a['cat']}/{a['slug']}",
                    cat_name=(a["cat_name"] if self.lang == "zh" else dict((k['slug'], k['en']) for k in ART_CATS)[a["cat"]]),
                    cat_slug=a["cat"], date=(a.get("date") or self.date_of(a["id"])), excerpt=ex, read=max(4, len(ex) // 55))

    def excerpt(self, a):
        s = a["ind"]
        if self.lang == "zh":
            return (f"{a['title']}：围绕 {s['name']} 的局放试验，按试品电容量与试验电压核算电源容量，"
                    f"给出频率选择、接线要点与现场判据，可作为选型与验收参考。")
        return (f"{a['title']}: capacity sizing, frequency choice and acceptance criteria for "
                f"{s['en'].lower()} partial discharge tests.")

    # ---------- build ----------
    def build(self):
        if os.path.exists(self.out):
            import glob as _g
            tmp = self.out + "__keep"
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp)
            for name in (".git", ".github", "CNAME", ".nojekyll"):
                src = os.path.join(self.out, name)
                if os.path.exists(src):
                    shutil.move(src, os.path.join(tmp, name))
            shutil.rmtree(self.out)
            os.makedirs(self.out)
            for name in os.listdir(tmp):
                shutil.move(os.path.join(tmp, name), os.path.join(self.out, name))
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            os.makedirs(self.out)
        if self.lang == "zh":
            shutil.copytree(os.path.join(ASSETS, "img"), os.path.join(self.out, "assets", "img"))
            shutil.copy2(os.path.join(ASSETS, "style.css"), os.path.join(self.out, "assets", "style.css"))
            shutil.copy2(os.path.join(ASSETS, "logo.svg"), os.path.join(self.out, "assets", "logo.svg"))
        else:
            os.makedirs(os.path.join(self.out, "assets"), exist_ok=True)
        self.by_series = {}
        for p in self.products:
            self.by_series.setdefault(p["series"]["code"], []).append(p)
        for c in CATS:
            c["count"] = len(self.by_series.get(c["code"], []))
        self.cards = [self.ncard(a, i) for i, a in enumerate(self.plan)]
        self.by_cat = {}
        for i, a in enumerate(self.plan):
            self.by_cat.setdefault(a["cat"], []).append(i)
        self.build_home()
        self.build_products()
        self.build_cases()
        self.build_news()
        self.build_static()
        self.build_seo()
        # 回填页数
        val = str(len(self.urls) + 8).encode()
        for root, _, files in os.walk(self.out):
            for fn in files:
                if fn.endswith(".html"):
                    fp = os.path.join(root, fn)
                    b = open(fp, "rb").read()
                    if b"@@PAGES@@" in b:
                        open(fp, "wb").write(b.replace(b"@@PAGES@@", val))
        return len(self.urls)

    def build_home(self):
        kw = SITE["title_kw"]
        title = "_".join(kw) + " - " + COMPANY["name"]
        if self.lang == "en":
            title = "PD-Free Test Power Supply | Series Resonant | Cable PD Test System - " + COMPANY["en"]
        featured = [self.pcard(p) for p in self.products if p["cap"] in (100, 200, 300, 500)][:8]
        latest = self.cards[:6]
        ld = [self.ld_org(), self.ld_web()]
        apps = [dict(slug=a["slug"], name=(a["name"] if self.lang == "zh" else a["en"]),
                     u0=f"{a['u0'][0]:g}–{a['u0'][-1]:g} kV", short=(a["pains"][0] if self.lang == "zh" else a["en"] + " PD testing"))
                for a in IND[:9]]
        self.render("home.html", "index.html", title=title, desc=SITE["intro"] if self.lang == "zh" else SITE["intro_en"],
                    canonical=BASE_URL + self.base + "/", og_type="website", og_image="/assets/img/hero-hall.webp",
                    jsonld=ld, nav_on="home",
                    hero_h1=("无局放电源，" + "<em>按试品电容定容量</em>" if self.lang == "zh" else
                             "PD-free test power, <em>sized to your capacitance</em>"),
                    hero_sub=(SITE["intro"] + f" 提供 {len(self.products)} 个预配置型号，背景局放 ≤5 pC。" if self.lang == "zh"
                              else SITE["intro_en"] + f" {len(self.products)} pre-configured models."),
                    featured=featured, latest_news=latest, apps=apps)
        self.add("/", 1.0)

    def build_products(self):
        items = [self.pcard(p) for p in self.products]
        self.render("list_products.html", "products/index.html",
                    title=(f"产品中心：{SITE['title_kw'][0]}全系列 - {COMPANY['name']}" if self.lang == "zh"
                           else f"Products: PD-free test power supplies - {COMPANY['en']}"),
                    desc=(f"{len(self.products)} 个无局放电源预配置型号，容量 3–2000 kVA、电压 0.22–400 kV，背景局放 ≤5 pC，按容量与电压档位排列。"
                          if self.lang == "zh" else f"{len(self.products)} PD-free models from 3 to 2000 kVA."),
                    canonical=BASE_URL + self.base + "/products/", nav_on="products",
                    jsonld=[self.ld_bc([dict(name="产品中心" if self.lang == "zh" else "Products", url="/products/")], "/products/"),
                            self.ld_col("无局放电源产品中心" if self.lang == "zh" else "PD-free power supplies", "/products/", items)],
                    items=items, total=len(items), crumb=[dict(name="产品中心" if self.lang == "zh" else "Products", url="/products/")],
                    banner_title=("产品中心：无局放电源全系列" if self.lang == "zh" else "PD-free test power supplies"),
                    banner_sub=(f"{len(self.products)} 个型号，容量 3–2000 kVA，电压 0.22–400 kV，背景局放 ≤5 pC。"
                                if self.lang == "zh" else f"{len(self.products)} models, 3–2000 kVA."),
                    h1=("无局放电源产品中心" if self.lang == "zh" else "PD-free test power supplies"),
                    intro_text=(SITE["intro"] if self.lang == "zh" else SITE["intro_en"]),
                    pager=self.pager("/products/", 1, max(1, math.ceil(len(items)/48))))
        self.add("/products/", 0.9)

        for c in CATS:
            sub = [p for p in self.products if p["series"]["code"] == c["code"]]
            cards = [self.pcard(p) for p in sub]
            per = 48
            pages = max(1, math.ceil(len(cards)/per))
            for pg in range(1, pages + 1):
                path = f"products/{c['slug']}/index.html" if pg == 1 else f"products/{c['slug']}/page-{pg}.html"
                basepath = f"/products/{c['slug']}/"
                self.render("list_products.html", path,
                            title=((f"{c['name']}（{len(sub)} 个型号）- {COMPANY['name']}" if pg == 1 else
                                    f"{c['name']} 第{pg}页 - {COMPANY['name']}") if self.lang == "zh" else
                                   f"{c['en']} - {COMPANY['en']}"),
                            desc=(c["desc"] + f"。共 {len(sub)} 个型号，参数逐台标注，含容量核算与验收要点。" if self.lang == "zh"
                                  else c["desc_en"] + f". {len(sub)} models."),
                            canonical=BASE_URL + self.base + basepath,
                            nav_on="products",
                            jsonld=[self.ld_bc([dict(name="产品中心" if self.lang == "zh" else "Products", url="/products/"),
                                                dict(name=c["name"] if self.lang == "zh" else c["en"], url=basepath)], basepath)],
                            items=cards[(pg-1)*per:pg*per], total=len(sub),
                            crumb=[dict(name="产品中心" if self.lang == "zh" else "Products", url="/products/"),
                                   dict(name=c["name"] if self.lang == "zh" else c["en"], url=basepath)],
                            banner_title=((f"{c['name']}（{len(sub)} 个型号）" if pg == 1 else f"{c['name']}（第 {pg} 页）")
                                          if self.lang == "zh" else c["en"]),
                            banner_sub=(c["desc"] + "。" if self.lang == "zh" else c["desc_en"] + "."),
                            h1=(c["name"] if pg == 1 else f"{c['name']}（第 {pg} 页）") if self.lang == "zh" else c["en"],
                            intro_text=(c["desc"] + "。" if self.lang == "zh" else c["desc_en"]),
                            cat=dict(c, img="b/" + IMG.get(c["code"], ["pf-1"])[0]), pager=None if pages == 1 else self.pager(basepath, pg, pages))
                if pg == 1:
                    self.add(basepath, 0.8)

        # detail
        for p in self.products:
            s = p["series"]
            c = CAT_BY_CODE[s["code"]]
            d = JP.detail(p, self.lang)
            url = f"/products/{s['slug']}/{p['slug']}"
            kw = SITE["title_kw"]
            if self.lang == "zh":
                title = f"{p['model']} {p['cap']:g}kVA/{p['kv']:g}kV {s['cn']} - {kw[0]} - {COMPANY['short']}"
                desc = (f"{p['model']} {s['cn']}：容量 {p['cap']:g} kVA，电压 0–{p['kv']:g} kV，电流 {d['i_rated']:g} A，"
                        f"背景局放 ≤{s['pd']} pC，{s['cool']}。含参数表、容量核算与验收要点。")[:155]
                h1 = f"{p['cap']:g}kVA/{p['kv']:g}kV {s['cn']}（{p['model']}）"
                key = (f"{p['model']} 为 {p['cap']:g} kVA / 0–{p['kv']:g} kV 的{s['cn']}，额定电流 {d['i_rated']:g} A，"
                       f"{s['freq'][0]:g}–{s['freq'][1]:g} Hz 可调，背景局放 ≤{s['pd']} pC。按 Q=2πfCU² 核算，"
                       f"50 Hz 下可带约 {d['c_max_nf']:,.0f} nF 试品（约 {d['km']:g} km 电缆）。")
            else:
                title = f"{p['model']} {p['cap']:g} kVA {s['en']} - {COMPANY['en']}"
                desc = f"{p['model']}: {p['cap']:g} kVA, 0–{p['kv']:g} kV, {d['i_rated']:g} A, PD ≤{s['pd']} pC."[:155]
                h1 = f"{p['cap']:g} kVA / {p['kv']:g} kV {s['en']} ({p['model']})"
                key = (f"{p['model']} delivers {p['cap']:g} kVA at 0–{p['kv']:g} kV, {d['i_rated']:g} A, "
                       f"{s['freq'][0]:g}–{s['freq'][1]:g} Hz, PD ≤{s['pd']} pC; it covers about {d['c_max_nf']:,.0f} nF "
                       f"({d['km']:g} km of cable) at 50 Hz.")
            lst = self.by_series[s["code"]]
            k0 = lst.index(p)
            nb = [self.pcard(x) for x in lst[k0+1:k0+4] + lst[:k0 % 3]]
            ld = [self.ld_product(p, d, url),
                  self.ld_bc([dict(name="产品中心" if self.lang == "zh" else "Products", url="/products/"),
                              dict(name=c["name"] if self.lang == "zh" else c["en"], url=f"/products/{c['slug']}/"),
                              dict(name=p["model"], url=url)], url),
                  self.ld_faq(d["faqs"])]
            rel_news = [self.cards[i] for i in range(3)]
            self.render("product.html", url.lstrip("/") + "/index.html",
                        title=title, desc=desc, canonical=BASE_URL + self.base + url,
                        og_type="product", og_image=f"/assets/img/b/{img_for(p)}.webp",
                        jsonld=ld, nav_on="products",
                        p=dict(p, cat_slug=c["slug"], series_name=(s["cn"] if self.lang == "zh" else s["en"]),
                               img=f"p/{img_for(p)}", img_ban=f"b/{img_for(p)}",
                               structure=("落地式机柜" if p["cap"] <= 100 else "落地式动力柜"), pd=s["pd"]),
                        h1=h1, c=dict(d, freq=f"{s['freq'][0]:g}–{s['freq'][1]:g} Hz", pd=s["pd"]),
                        key_summary=key, related_products=nb, same_series=[self.pcard(x) for x in lst[:6]],
                        related_news=rel_news)
            self.add(url + "/", 0.7)

    def build_cases(self):
        inds = self.inds_simple()
        cards = []
        for i, k in enumerate(self.cases):
            cards.append(dict(url=f"/cases/{k['ind']['slug']}/{k['slug']}", title=self.case_title(k),
                              excerpt=self.case_excerpt(k), ind_name=(k["ind"]["name"] if self.lang == "zh" else k["ind"]["en"]),
                              u0=f"{k['u0']:g}", s_kva=f"{k['s_kva']:g}", date=self.date_of(i, len(self.cases))))
        self.render("list_cases.html", "cases/index.html",
                    title=(f"应用案例：{SITE['title_kw'][0]}行业应用 - {COMPANY['name']}" if self.lang == "zh"
                           else f"Cases - {COMPANY['en']}"),
                    desc=("按行业整理的 1000 个局放试验案例：电缆、GIS、变压器、互感器、开关柜、发电机等，含电压等级、电容量、配置容量与实测局放。"
                          if self.lang == "zh" else "1000 PD test cases by industry with voltage class, capacitance and measured PD."),
                    canonical=BASE_URL + self.base + "/cases/", nav_on="cases",
                    jsonld=[self.ld_bc([dict(name="应用案例" if self.lang == "zh" else "Cases", url="/cases/")], "/cases/")],
                    items=cards[:48], total=len(cards), inds=inds, pager=self.pager("/cases/", 1, math.ceil(len(cards)/48)),
                    banner_title=("应用案例：1000 个局放试验现场" if self.lang == "zh" else "1000 PD test cases"),
                    banner_sub=("按行业自动分类，含电压等级、试品电容、试验频率、配置容量与实测局放。" if self.lang == "zh"
                                else "Grouped by industry with voltage class, capacitance, frequency and measured PD."),
                    h1=("应用案例" if self.lang == "zh" else "Cases"))
        self.add("/cases/", 0.9)

        # per industry lists
        for a in IND:
            sub = [c for c in cards if c["ind_name"] == (a["name"] if self.lang == "zh" else a["en"])]
            per = 48
            pages = max(1, math.ceil(len(sub)/per))
            for pg in range(1, pages+1):
                path = f"cases/{a['slug']}/index.html" if pg == 1 else f"cases/{a['slug']}/page-{pg}.html"
                basepath = f"/cases/{a['slug']}/"
                self.render("list_cases.html", path,
                            title=((f"{a['name']}局放试验案例（{len(sub)} 个）- {COMPANY['name']}" if pg == 1 else
                                    f"{a['name']}局放试验案例 第{pg}页 - {COMPANY['name']}") if self.lang == "zh" else
                                   f"{a['en']} PD test cases - {COMPANY['en']}"),
                            desc=((f"{a['name']}局放试验案例 {len(sub)} 个，覆盖 {a['u0'][0]:g}–{a['u0'][-1]:g} kV，"
                                   f"含试验电压、频率、配置容量与实测局放，依据 {a['std']}。") if self.lang == "zh"
                                  else f"{a['en']} PD test cases."),
                            canonical=BASE_URL + self.base + basepath, nav_on="cases",
                            jsonld=[self.ld_bc([dict(name="应用案例" if self.lang == "zh" else "Cases", url="/cases/"),
                                                dict(name=a["name"] if self.lang == "zh" else a["en"], url=basepath)], basepath)],
                            items=sub[(pg-1)*per:pg*per], total=len(sub), inds=inds,
                            pager=None if pages == 1 else self.pager(basepath, pg, pages),
                            banner_title=(f"{a['name']}局放试验案例" if self.lang == "zh" else f"{a['en']} cases"),
                            banner_sub=(f"覆盖 {a['u0'][0]:g}–{a['u0'][-1]:g} kV，依据 {a['std']}。" if self.lang == "zh"
                                        else f"{a['u0'][0]:g}–{a['u0'][-1]:g} kV"),
                            h1=(f"{a['name']}局放试验案例" if self.lang == "zh" else f"{a['en']} cases"))
                if pg == 1:
                    self.add(basepath, 0.8)

        # detail
        for i, k in enumerate(self.cases):
            ind = k["ind"]
            d = JC.detail(k, self.lang)
            url = f"/cases/{ind['slug']}/{k['slug']}"
            title = (f"{ind['name']}{k['u0']:g}kV局放试验案例 - {COMPANY['short']}" if self.lang == "zh"
                     else f"{ind['en']} {k['u0']:g} kV PD test case - {COMPANY['en']}")
            desc = (f"{k['region']}{ind['name']}{k['u0']:g}kV 项目：试品电容 {k['c_pf']:,} pF，试验电压 {k['test_u']:g} kV，"
                    f"频率 {k['f']:g} Hz，配置 {k['s_kva']:g} kVA 无局放电源，实测局放 {k['pd_max']:g} pC。")[:155] if self.lang == "zh" else \
                   (f"{ind['en']} {k['u0']:g} kV: {k['c_pf']:,} pF, {k['test_u']:g} kV at {k['f']:g} Hz, "
                    f"{k['s_kva']:g} kVA supply, {k['pd_max']:g} pC measured.")
            h1 = (f"{ind['name']}{k['u0']:g}kV 局放试验：{k['s_kva']:g}kVA 电源配置" if self.lang == "zh"
                  else f"{ind['en']} {k['u0']:g} kV PD test with {k['s_kva']:g} kVA supply")
            ngb = [self.cases[(i + j) % len(self.cases)] for j in (1, 2, 3)]
            related = [dict(url=f"/cases/{x['ind']['slug']}/{x['slug']}", title=self.case_title(x)) for x in ngb]
            prods = [self.pcard(p) for p in self.products if p["series"]["code"] in ("PF", "SR")][:3]
            ld = [self.ld_case(k, d, url),
                  self.ld_bc([dict(name="应用案例" if self.lang == "zh" else "Cases", url="/cases/"),
                              dict(name=ind["name"] if self.lang == "zh" else ind["en"], url=f"/cases/{ind['slug']}/"),
                              dict(name=self.case_title(k), url=url)], url)]
            self.render("case.html", url.lstrip("/") + "/index.html",
                        title=title, desc=desc, canonical=BASE_URL + self.base + url,
                        og_type="article", og_image=f"/assets/img/b/{IMG.get('CS', ['pf-1'])[0]}.webp",
                        jsonld=ld, nav_on="cases", k=dict(k, date=self.date_of(i, len(self.cases))),
                        d=d, ind=ind, ind_name=(ind["name"] if self.lang == "zh" else ind["en"]),
                        img="b/" + IMG.get("CS", ["pf-1"])[0], related=related, prods=prods,
                        h1=h1, banner_sub=(f"{k['region']} · {k['owner']} · {k['phase']} · {k['scene']}" if self.lang == "zh"
                                           else f"{k['region']} · {k['phase']}"),
                        inds=inds)
            self.add(url + "/", 0.6)

    def case_title(self, k):
        ind = k["ind"]
        if self.lang == "zh":
            return f"{ind['name']}{k['u0']:g}kV局放试验：{k['s_kva']:g}kVA 电源配置与实测数据"
        return f"{ind['en']} {k['u0']:g} kV PD test: {k['s_kva']:g} kVA configuration"

    def case_excerpt(self, k):
        if self.lang == "zh":
            return (f"{k['region']}{k['owner']}{k['phase']}：试品 {k['c_pf']:,} pF"
                    + (f"（{k['length']:g} km 电缆）" if k["length"] else "") +
                    f"，{k['test_u']:g} kV / {k['f']:g} Hz，配置 {k['s_kva']:g} kVA 无局放电源，"
                    f"背景 {k['pd_bg']} pC，实测局放 {k['pd_max']:g} pC。")
        return f"{k['c_pf']:,} pF at {k['test_u']:g} kV, {k['s_kva']:g} kVA supply, {k['pd_max']:g} pC measured."

    def build_news(self):
        cards = list(self.cards)
        self.render("list_news.html", "news/index.html",
                    title=(f"技术文章：{SITE['title_kw'][1]}方法与选型 - {COMPANY['name']}" if self.lang == "zh"
                           else f"Technical articles - {COMPANY['en']}"),
                    desc=("1000 篇局放试验技术文章：选型核算、测量回路、标准判据、现场故障与验收，按栏目归档。" if self.lang == "zh"
                          else "1000 PD test articles."),
                    canonical=BASE_URL + self.base + "/news/", nav_on="news",
                    jsonld=[self.ld_bc([dict(name="技术文章" if self.lang == "zh" else "Articles", url="/news/")], "/news/")],
                    items=cards[:40], total=len(cards), pager=self.pager("/news/", 1, math.ceil(len(cards)/40)),
                    banner_title=("技术文章：局放试验方法与选型笔记" if self.lang == "zh" else "Technical articles"),
                    banner_sub=("按栏目整理：选型核算、试验方法、故障诊断、采购验收与运维安全。" if self.lang == "zh"
                                else "Selection, methods, diagnostics, procurement and safety."),
                    h1=("技术文章" if self.lang == "zh" else "Articles"))
        self.add("/news/", 0.9)

        for k in ART_CATS:
            sub = [self.cards[i] for i in self.by_cat.get(k["slug"], [])]
            per = 40
            pages = max(1, math.ceil(len(sub)/per))
            for pg in range(1, pages+1):
                path = f"news/{k['slug']}/index.html" if pg == 1 else f"news/{k['slug']}/page-{pg}.html"
                basepath = f"/news/{k['slug']}/"
                self.render("list_news.html", path,
                            title=((f"{k['name']}（{len(sub)} 篇）- {COMPANY['name']}" if pg == 1 else
                                    f"{k['name']} 第{pg}页 - {COMPANY['name']}") if self.lang == "zh" else f"{k['en']} - {COMPANY['en']}"),
                            desc=((f"{k['name']}栏目 {len(sub)} 篇局放试验文章，含核算示例、参数表与现场判据。") if self.lang == "zh"
                                  else f"{k['en']} articles."),
                            canonical=BASE_URL + self.base + basepath, nav_on="news",
                            jsonld=[self.ld_bc([dict(name="技术文章" if self.lang == "zh" else "Articles", url="/news/"),
                                                dict(name=k["name"] if self.lang == "zh" else k["en"], url=basepath)], basepath)],
                            items=sub[(pg-1)*per:pg*per], total=len(sub),
                            pager=None if pages == 1 else self.pager(basepath, pg, pages),
                            banner_title=(k["name"] if self.lang == "zh" else k["en"]),
                            banner_sub=("按栏目归档的局放试验技术文章。" if self.lang == "zh" else "PD test notes."),
                            h1=(k["name"] if self.lang == "zh" else k["en"]))
                if pg == 1:
                    self.add(basepath, 0.7)

        for i, a in enumerate(self.plan):
            card = self.cards[i]
            body = JA.body(a, self.lang)
            faqs = self.article_faqs(a)
            ind = a["ind"]
            cand = [p for p in self.products if p["series"]["code"] in ("PF", "SR")]
            c = JA._calc(a["seed"], ind, a["u0"])
            cand.sort(key=lambda p: abs(p["cap"] - c["s"]))
            related = [self.pcard(p) for p in cand[:4]]
            same, _seen = [], {card["url"]}
            for j in self.by_cat.get(a["cat"], []) + list(range(len(self.cards))):
                if j == i or len(same) >= 4:
                    continue
                if self.cards[j]["url"] in _seen:
                    continue
                same.append(self.cards[j])
                _seen.add(self.cards[j]["url"])
            other = ([self.cards[j] for j in self.by_cat.get(a["cat"], []) if j != i]
                     + [self.cards[j] for j in range(len(self.cards)) if j != i])[:3]
            seen, uniq = set(), []
            for x in other:
                if x["url"] not in seen:
                    uniq.append(x)
                    seen.add(x["url"])
            other = uniq
            url = card["url"]
            title = card["title"] + (" - " + SITE["head"] if len(card["title"]) < 40 else "")
            ld = [self.ld_article(card, a, url),
                  self.ld_bc([dict(name="技术文章" if self.lang == "zh" else "Articles", url="/news/"),
                              dict(name=card["cat_name"], url=f"/news/{a['cat']}/"),
                              dict(name=card["title"], url=url)], url),
                  self.ld_faq(faqs)]
            self.render("article.html", url.lstrip("/") + "/index.html",
                        title=title, desc=card["excerpt"][:150], canonical=BASE_URL + self.base + url,
                        og_type="article", og_image="/assets/img/hall-line.webp", jsonld=ld, nav_on="news",
                        n=card, body=body, faqs=faqs, ind_name=(ind["name"] if self.lang == "zh" else ind["en"]),
                        related_products=related, related_news=other, same_cat=same)
            self.add(url + "/", 0.55)

    def article_faqs(self, a):
        ind, u0 = a["ind"], a["u0"]
        c = JA._calc(a["seed"], ind, u0)
        if self.lang == "en":
            return [("What capacity is required?", f"About {c['q']:,.0f} kvar at {c['tu']:g} kV and {c['f']:g} Hz."),
                    ("Which standard applies?", ind["std"]),
                    ("How is background PD verified?", "With a 50 pC calibration pulse before and after the test.")]
        return [
            (f"{u0:g} kV 试品需要多大容量？",
             f"按 Q=2πfCU²：{c['f']} Hz、{c['c']:,} pF、{c['tu']:g} kV 得 {c['q']:,.0f} kvar，"
             f"串联谐振配置 {c['s']:g} kVA 励磁即可；直出式需 {math.ceil(c['q']/10)*10:,.0f} kVA 以上。"),
            ("试验频率超出 20–300 Hz 怎么办？",
             "调整电抗器串并联档位，把谐振点挪回标准区间；频率偏离时需在报告中注明并与出厂数据同频率对比。"),
            ("背景局放怎么确认？",
             f"试验前后各注入一次 50 pC 校准脉冲，本机背景应稳定在 {c['pd']} pC 以下，否则先查接地与引线。"),
            ("局放量多少算合格？",
             f"{ind['name']}按 {ind['std'].split('、')[0]} 判定，常规限值 5–20 pC，长时加压下还应观察趋势是否上升。"),
            ("现场没有屏蔽厅能做吗？",
             "可以，选干扰低的时段并加装有源滤波与屏蔽引线，实测背景通常可压到 5 pC 左右。"),
        ]

    # ---------- static ----------
    def build_static(self):
        if self.lang != "zh":
            return self.build_static_en()
        body = f"""
<h2>{COMPANY['name']}</h2>
<p>公司位于{COMPANY['addr']}，专注无局放电源、局放试验装置与高压试验系统的研发、制造与系统集成。产品覆盖 3–2000 kVA、0.22–400 kV，背景局放 ≤5 pC，服务电缆、GIS、变压器、互感器、开关柜、发电机与新能源等行业的交接、出厂与预防性试验。</p>
<p><img src="/assets/img/hall-line.webp" alt="能华机电无局放电源整柜产线实拍" width="1600" height="1200" style="border-radius:5px;border:1px solid #e3e9f1"></p>
<h2>制造与质量</h2>
<p>整机在厂内完成装配、屏蔽、老化与带载测试：每台设备出厂前在屏蔽厅内测量背景局放并留存波形；高压回路逐台做 1.5 倍额定电压工频耐压；成套系统出厂前完成谐振标定与刻度系数校验，随货提供校验记录。</p>
<ul>
<li>来料：IGBT、电容、套管与分压器按批次抽检，关键件留批次号</li>
<li>过程：铜排力矩、绝缘距离、接地连续性逐台记录</li>
<li>出厂：空载升压、额定负载 60 min、背景局放、保护动作四项必测</li>
</ul>
<h2>服务方式</h2>
<p>选型阶段提供 Q=2πfCU² 容量核算与配置建议；交付阶段提供接线图、参数表、调谐指导与首次现场试验支持；运行阶段提供备件、年检与远程支持。</p>
<h2>联系</h2>
<p>{COMPANY['addr']}<br>电话 {COMPANY['tel']}　手机/微信 {COMPANY['mobile']}<br>邮箱 {COMPANY['email']}</p>
"""
        self.render("page.html", "about/index.html",
                    title=f"关于我们 - {COMPANY['name']}", desc=f"{COMPANY['name']}简介：无局放电源研发制造能力、屏蔽与老化流程、容量核算与现场服务方式。",
                    canonical=BASE_URL + "/about/", nav_on="about",
                    jsonld=[self.ld_bc([dict(name="关于我们", url="/about/")], "/about/"), self.ld_org()],
                    banner_title="关于能华机电", banner_sub="无局放电源研发、制造与系统集成，按试品电容交付。",
                    crumb=[dict(name="关于我们", url="/about/")], body=body)
        self.add("/about/", 0.5)

        body = f"""
<h2>联系方式</h2>
<div class="table-wrap"><table class="spec-table">
<tr><th>公司</th><td>{COMPANY['name']}</td></tr>
<tr><th>地址</th><td>{COMPANY['addr']}</td></tr>
<tr><th>电话</th><td>{COMPANY['tel']}</td></tr>
<tr><th>手机 / 微信</th><td>{COMPANY['mobile']}</td></tr>
<tr><th>WhatsApp</th><td>{COMPANY['whatsapp']}</td></tr>
<tr><th>邮箱</th><td>{COMPANY['email']}</td></tr>
<tr><th>工作时间</th><td>{COMPANY['hours']}</td></tr>
</table></div>
<h2>配置与报价需要提供的信息</h2>
<ol>
<li>被试品类型：电缆 / GIS / 变压器 / 互感器 / 开关柜 / 发电机 / 其他</li>
<li>电压等级与试验电压，或直接给出 Um / U0</li>
<li>试品电容量（pF）或电缆截面积与长度（km）</li>
<li>试验频率范围与试验时长要求</li>
<li>现场条件：供电容量、接地条件、屏蔽厅有无、环境温湿度</li>
</ol>
<h2>微信扫码</h2>
<p><img src="/assets/img/wechat-qr.png" alt="微信二维码" width="180" height="180" style="border:1px solid #e3e9f1;padding:6px;background:#fff"></p>
<p>扫码添加微信，发送试品参数，工作日 30 分钟内给出容量核算与配置建议。</p>
<h2>到厂路线</h2>
<p>{COMPANY['addr']}，来访请提前电话预约。</p>
"""
        self.render("page.html", "contact/index.html",
                    title=f"联系我们 - {COMPANY['name']}", desc=f"{COMPANY['name']}联系方式：{COMPANY['tel']}，{COMPANY['addr']}，提供局放试验电源选型与报价。",
                    canonical=BASE_URL + "/contact/", nav_on="contact",
                    jsonld=[self.ld_bc([dict(name="联系我们", url="/contact/")], "/contact/"), self.ld_org()],
                    banner_title="联系我们 / 获取配置方案", banner_sub="电话、微信、邮箱均可，提供试品参数即可获得容量核算与型号建议。",
                    crumb=[dict(name="联系我们", url="/contact/")], body=body)
        self.add("/contact/", 0.6)

        faqs = [
            ("无局放电源和普通变频电源的区别是什么？", "普通变频电源输出含开关谐波，背景局放往往在 50–200 pC 以上；无局放电源在隔离、滤波、屏蔽与均压上做专门设计，屏蔽室内可做到 ≤5 pC。"),
            ("直出式局放试验电源和串联谐振怎么选？", "被试电容量小（GIS 间隔、互感器、绝缘子）选直出式，接线简单；电容量大（长电缆、发电机）选串联谐振，容量省一个数量级。"),
            ("容量怎么核算？", "先按 Q=2πfCU² 算试品无功，再按回路 Q 值（30–80）折算励磁容量，留 15%–30% 余量。"),
            ("试验频率为什么不用 50 Hz 固定？", "长电缆电容量随长度变化，谐振频率随之漂移；标准允许 20–300 Hz，调频可以把谐振点拉回可测区间。"),
            ("背景局放指标怎么验收？", "屏蔽室内、1.0 倍额定电压、测量系统本底 ≤1 pC 的条件下测量；现场验收需扣除环境干扰并记录接地方式。"),
            ("设备能否户外使用？", "可配防雨罩、升高座与加热器，套管爬距按现场污秽等级选择。"),
            ("交付周期多久？", "标准型号 25–35 天；含定制套管或成套系统的项目 45–60 天。"),
            ("是否提供现场调试？", "成套系统含首次现场调谐与试验陪试，单机提供远程指导与接线图。"),
        ]
        body = "<h2>常见问题</h2><div class='faq'>" + "".join(
            f"<details><summary>{q}</summary><div class='ans'>{a}</div></details>" for q, a in faqs) + "</div>"
        body += f"<h2>没有找到答案？</h2><p>把试品参数发到 {COMPANY['email']} 或致电 {COMPANY['tel']}，工程师会给出针对性答复。</p>"
        self.render("page.html", "faq/index.html",
                    title=f"常见问题 - {COMPANY['name']}", desc="无局放电源选型、容量核算、频率选择、背景局放验收与交付周期的常见问题解答。",
                    canonical=BASE_URL + "/faq/", nav_on="support",
                    jsonld=[self.ld_bc([dict(name="常见问题", url="/faq/")], "/faq/"), self.ld_faq(faqs)],
                    banner_title="常见问题", banner_sub="选型、容量核算、频率选择与验收口径。",
                    crumb=[dict(name="常见问题", url="/faq/")], body=body)
        self.add("/faq/", 0.5)

        body = """
<h2>站点结构</h2>
<p>本站按“产品中心—应用案例—技术文章—关于我们—联系我们”组织，英文站位于 /en 目录，内容与中文站一一对应。</p>
<h2>产品中心</h2><ul>""" + "".join(
            f"<li><a href='/products/{c['slug']}/'>{c['name']}</a>（{c['count']} 个型号）</li>" for c in CATS) + """</ul>
<h2>应用案例</h2><ul>""" + "".join(
            f"<li><a href='/cases/{a['slug']}/'>{a['name']}</a></li>" for a in IND) + """</ul>
<h2>技术文章</h2><ul>""" + "".join(
            f"<li><a href='/news/{k['slug']}/'>{k['name']}</a></li>" for k in ART_CATS) + """</ul>
"""
        self.render("page.html", "sitemap/index.html",
                    title=f"网站地图 - {COMPANY['name']}", desc="网站栏目与页面结构索引。",
                    canonical=BASE_URL + "/sitemap/", nav_on="",
                    jsonld=[self.ld_bc([dict(name="网站地图", url="/sitemap/")], "/sitemap/")],
                    banner_title="网站地图", banner_sub="栏目、产品线、行业案例与技术文章索引。",
                    crumb=[dict(name="网站地图", url="/sitemap/")], body=body)
        self.add("/sitemap/", 0.3)

    def build_static_en(self):
        body = f"""
<h2>{COMPANY['en']}</h2>
<p>Based in Jinan, Shandong, Nenghua designs and manufactures PD-free test power supplies, series-resonant systems and cable PD test sets covering 3–2000 kVA and 0.22–400 kV, with background partial discharge ≤5 pC.</p>
<h2>Manufacturing and quality</h2>
<p>Every unit is assembled, shielded and burn-in tested in house; background PD is measured in a shielded hall and the waveform is archived with the unit. High-voltage circuits are power-frequency tested at 1.5× rated voltage.</p>
<h2>Service</h2>
<p>Sizing support based on Q = 2πfCU², commissioning and first-test assistance, spare modules and annual calibration.</p>
<h2>Contact</h2>
<p>{COMPANY['addr_en']}<br>Tel {COMPANY['tel']}　Mobile/WeChat {COMPANY['mobile']}<br>{COMPANY['email']}</p>
"""
        self.render("page.html", "about/index.html", title=f"About - {COMPANY['en']}",
                    desc="PD-free test power supply manufacturer in Jinan, China.", canonical=BASE_URL + "/en/about/",
                    nav_on="about", jsonld=[self.ld_org()], banner_title="About Nenghua",
                    banner_sub="PD-free test power, built to your capacitance.", crumb=[dict(name="About", url="/about/")], body=body)
        self.add("/about/", 0.5)

        body = f"""
<h2>Contact</h2>
<div class="table-wrap"><table class="spec-table">
<tr><th>Company</th><td>{COMPANY['en']}</td></tr>
<tr><th>Address</th><td>{COMPANY['addr_en']}</td></tr>
<tr><th>Tel</th><td>{COMPANY['tel']}</td></tr>
<tr><th>Mobile / WeChat</th><td>{COMPANY['mobile']}</td></tr>
<tr><th>WhatsApp</th><td>{COMPANY['whatsapp']}</td></tr>
<tr><th>Email</th><td>{COMPANY['email']}</td></tr>
<tr><th>Hours</th><td>{COMPANY['hours_en']}</td></tr>
</table></div>
<h2>What to send</h2>
<ol><li>Test object: cable, GIS, transformer, instrument transformer, switchgear, generator</li>
<li>Voltage class and test voltage</li><li>Capacitance (pF) or cable section and length</li>
<li>Test frequency range and duration</li><li>Site power, earthing and shielding conditions</li></ol>
<h2>WeChat</h2>
<p><img src="/assets/img/wechat-qr.png" alt="WeChat QR" width="180" height="180" style="border:1px solid #e3e9f1;padding:6px;background:#fff"></p>
"""
        self.render("page.html", "contact/index.html", title=f"Contact - {COMPANY['en']}",
                    desc="Contact Nenghua for PD-free test power supply sizing.", canonical=BASE_URL + "/en/contact/",
                    nav_on="contact", jsonld=[self.ld_org()], banner_title="Contact / Get a configuration",
                    banner_sub="Send the test object data for a sizing sheet within one working day.",
                    crumb=[dict(name="Contact", url="/contact/")], body=body)
        self.add("/contact/", 0.6)

        faqs = [("How is capacity calculated?", "Q = 2πfCU², then divide by the circuit Q (30–80) for the excitation rating."),
                ("Which standards apply?", "GB/T 7354 and IEC 60270 for PD measurement; GB 50150 for acceptance testing."),
                ("Can it be used outdoors?", "Yes, with rain hoods, raised bushings and heaters.")]
        body = "<h2>FAQ</h2><div class='faq'>" + "".join(
            f"<details><summary>{q}</summary><div class='ans'>{a}</div></details>" for q, a in faqs) + "</div>"
        self.render("page.html", "faq/index.html", title=f"FAQ - {COMPANY['en']}", desc="PD test power supply FAQ.",
                    canonical=BASE_URL + "/en/faq/", nav_on="support", jsonld=[self.ld_faq(faqs)],
                    banner_title="FAQ", banner_sub="Sizing, frequency and acceptance.", crumb=[dict(name="FAQ", url="/faq/")], body=body)
        self.add("/faq/", 0.5)

    # ---------- JSON-LD ----------
    def ld_org(self):
        d = {"@context": "https://schema.org", "@type": "Organization", "name": COMPANY["name"],
             "url": BASE_URL, "telephone": COMPANY["tel"], "email": COMPANY["email"],
             "address": {"@type": "PostalAddress", "streetAddress": COMPANY["addr"], "addressCountry": "CN"},
             "contactPoint": [{"@type": "ContactPoint", "telephone": COMPANY["mobile"], "contactType": "sales"}]}
        return json.dumps(d, ensure_ascii=False)

    def ld_web(self):
        d = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["cn_name"], "url": BASE_URL,
             "potentialAction": {"@type": "SearchAction", "target": BASE_URL + "/products/?q={search_term_string}",
                                 "query-input": "required name=search_term_string"}}
        return json.dumps(d, ensure_ascii=False)

    def ld_bc(self, items, path):
        d = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": x["name"],
             "item": BASE_URL + self.base + x["url"]} for i, x in enumerate(items)]}
        return json.dumps(d, ensure_ascii=False)

    def ld_col(self, name, path, items):
        d = {"@context": "https://schema.org", "@type": "CollectionPage", "name": name,
             "url": BASE_URL + self.base + path, "hasPart": [
                 {"@type": "Product", "name": x["model"], "url": BASE_URL + self.base + x["url"]} for x in items[:20]]}
        return json.dumps(d, ensure_ascii=False)

    def ld_product(self, p, d, url):
        s = p["series"]
        d2 = {"@context": "https://schema.org", "@type": "Product", "name": p["model"],
              "sku": p["model"], "description": f"{p['cap']:g} kVA {s['cn']}, 0–{p['kv']:g} kV, PD ≤{s['pd']} pC",
              "brand": {"@type": "Brand", "name": COMPANY["short"]},
              "manufacturer": {"@type": "Organization", "name": COMPANY["name"]},
              "url": BASE_URL + self.base + url,
              "additionalProperty": [{"@type": "PropertyValue", "name": k, "value": v} for k, v in d["params"][:8]],
              "offers": {"@type": "Offer", "priceCurrency": "CNY", "availability": "https://schema.org/InStock",
                         "url": BASE_URL + self.base + url}}
        return json.dumps(d2, ensure_ascii=False)

    def ld_article(self, card, a, url):
        d = {"@context": "https://schema.org", "@type": "TechArticle", "headline": card["title"],
             "datePublished": card["date"], "dateModified": card["date"],
             "author": {"@type": "Organization", "name": COMPANY["name"]},
             "publisher": {"@type": "Organization", "name": COMPANY["name"]},
             "mainEntityOfPage": BASE_URL + self.base + url,
             "about": {"@type": "Thing", "name": a["ind"]["name"]}}
        return json.dumps(d, ensure_ascii=False)

    def ld_case(self, k, d, url):
        d2 = {"@context": "https://schema.org", "@type": "Article", "headline": self.case_title(k),
              "datePublished": self.date_of(k["id"], len(self.cases)),
              "author": {"@type": "Organization", "name": COMPANY["name"]},
              "publisher": {"@type": "Organization", "name": COMPANY["name"]},
              "mainEntityOfPage": BASE_URL + self.base + url}
        return json.dumps(d2, ensure_ascii=False)

    def ld_faq(self, faqs):
        d = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
        return json.dumps(d, ensure_ascii=False)

    # ---------- seo ----------
    def build_seo(self):
        now = TODAY.strftime("%Y-%m-%d")
        if self.lang == "zh":
            groups = {"pages": [u for u in self.urls if not u[0].startswith(("/products", "/cases", "/news"))],
                      "products": [u for u in self.urls if u[0].startswith("/products")],
                      "cases": [u for u in self.urls if u[0].startswith("/cases")],
                      "news": [u for u in self.urls if u[0].startswith("/news")]}
            for name, urls in groups.items():
                self.write_sitemap(f"sitemap-{name}.xml", urls)
            idx = ('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                   + "".join(f"<sitemap><loc>{BASE_URL}/sitemap-{n}.xml</loc><lastmod>{now}</lastmod></sitemap>" for n in groups)
                   + "</sitemapindex>")
            open(os.path.join(self.out, "sitemap.xml"), "w", encoding="utf-8").write(idx)
            # Bing Webmaster verification file (kept across rebuilds)
            open(os.path.join(self.out, "BingSiteAuth.xml"), "w", encoding="utf-8").write(
                '<?xml version="1.0"?>\n<users>\n  <user>6AD877B328987A6992A62F83A4A03260</user>\n</users>\n')
            # IndexNow key file (kept across rebuilds)
            key = "fe787c74802a0fe86c1f8f0bca2b09d2"
            open(os.path.join(self.out, key + ".txt"), "w", encoding="utf-8").write(key)
            # robots
            open(os.path.join(self.out, "robots.txt"), "w", encoding="utf-8").write(
                "User-agent: *\nAllow: /\n\n"
                "User-agent: GPTBot\nAllow: /\n\nUser-agent: ClaudeBot\nAllow: /\n\n"
                "User-agent: PerplexityBot\nAllow: /\n\nUser-agent: Bytespider\nAllow: /\n\n"
                f"Sitemap: {BASE_URL}/sitemap.xml\n")
            # llms.txt
            lines = [f"# {COMPANY['name']} · 无局放电源", "",
                     f"> {SITE['intro']}", "",
                     "## 产品中心"]
            for c in CATS:
                lines.append(f"- [{c['name']}]({BASE_URL}/products/{c['slug']}/)：{c['desc']}（{c['count']} 个型号）")
            lines += ["", "## 应用案例"]
            for a in IND:
                lines.append(f"- [{a['name']}]({BASE_URL}/cases/{a['slug']}/)：{a['std']}")
            lines += ["", "## 技术文章"]
            for k in ART_CATS:
                lines.append(f"- [{k['name']}]({BASE_URL}/news/{k['slug']}/)")
            lines += ["", "## 联系", f"- 电话 {COMPANY['tel']}，手机/微信 {COMPANY['mobile']}，{COMPANY['addr']}"]
            open(os.path.join(self.out, "llms.txt"), "w", encoding="utf-8").write("\n".join(lines))
            # ai-index.json
            ai = {"site": BASE_URL, "name": SITE["cn_name"], "company": COMPANY["name"],
                  "updated": now, "pages": len(self.urls) + 8,
                  "products": len(self.products), "cases": len(self.cases), "articles": len(self.plan),
                  "keywords": SITE["title_kw"],
                  "sections": [{"name": c["name"], "url": f"{BASE_URL}/products/{c['slug']}/"} for c in CATS]
                              + [{"name": a["name"], "url": f"{BASE_URL}/cases/{a['slug']}/"} for a in IND]
                              + [{"name": k["name"], "url": f"{BASE_URL}/news/{k['slug']}/"} for k in ART_CATS],
                  "contact": {"tel": COMPANY["tel"], "mobile": COMPANY["mobile"], "email": COMPANY["email"]}}
            json.dump(ai, open(os.path.join(self.out, "ai-index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            # rss
            items = "".join(f"<item><title>{esc(c['title'])}</title><link>{BASE_URL}{c['url']}/</link>"
                            f"<guid>{BASE_URL}{c['url']}/</guid><pubDate>{c['date']}</pubDate>"
                            f"<description>{esc(c['excerpt'])}</description></item>" for c in self.cards[:50])
            open(os.path.join(self.out, "rss.xml"), "w", encoding="utf-8").write(
                '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
                f"<title>{esc(SITE['cn_name'])} - {esc(COMPANY['name'])}</title><link>{BASE_URL}/</link>"
                f"<description>{esc(SITE['intro'])}</description>{items}</channel></rss>")
            open(os.path.join(self.out, "CNAME"), "w").write("jufang.nhpwr.com\n")
            open(os.path.join(self.out, ".nojekyll"), "w").write("")
            self.write_404()
        else:
            self.write_sitemap("sitemap.xml", self.urls)
            # 英文新闻 sitemap（Google/Bing 均可单独提交）
            self.write_sitemap("sitemap-news.xml", [u for u in self.urls if u[0].startswith("/news")])
            open(os.path.join(self.out, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/en/sitemap.xml\n")
            open(os.path.join(self.out, "CNAME"), "w").write("jufang.nhpwr.com\n")
            open(os.path.join(self.out, ".nojekyll"), "w").write("")

    def write_sitemap(self, name, urls):
        head = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        rows = "".join(f"<url><loc>{BASE_URL}{self.base}{u[0]}</loc><lastmod>{u[1]}</lastmod>"
                       f"<changefreq>{u[3]}</changefreq><priority>{u[2]:.1f}</priority></url>" for u in urls)
        open(os.path.join(self.out, name), "w", encoding="utf-8").write(head + rows + "</urlset>")

    def write_404(self):
        html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>页面不存在 - {COMPANY['name']}</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="/assets/style.css"></head><body>
<div class="wrap" style="padding:120px 0;text-align:center">
<h1 style="font-size:40px">404</h1><p>页面不存在或已迁移。</p>
<p><a class="btn btn-pri" href="/">返回首页</a> <a class="btn btn-ghost" href="/products/">产品中心</a></p>
</div></body></html>"""
        open(os.path.join(self.out, "404.html"), "w", encoding="utf-8").write(html)


def main():
    lang = os.environ.get("JF_LANG", "both")
    if lang in ("both", "zh"):
        b = Builder("zh")
        n = b.build()
        print("zh urls", n)
    if lang in ("both", "en"):
        b = Builder("en")
        n = b.build()
        for root, _, files in os.walk(b.out):
            for f in files:
                if f.endswith(".html") or f.endswith(".xml"):
                    p = os.path.join(root, f)
                    t = open(p, encoding="utf-8").read()
                    t2 = t.replace('"/en/assets/', '"/assets/').replace(BASE_URL + "/en/assets/", BASE_URL + "/assets/")
                    if t2 != t:
                        open(p, "w", encoding="utf-8").write(t2)
        shutil.rmtree(os.path.join(b.out, "assets"), ignore_errors=True)
        print("en urls", n)


if __name__ == "__main__":
    main()
