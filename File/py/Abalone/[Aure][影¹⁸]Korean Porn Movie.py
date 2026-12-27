# -*- coding: utf-8 -*-
# [Korean Porn Movie¹⁸  更新于:2026-12-23 20:00]
import json
import re
import time
from html import unescape
import threading
import base64
import ssl
import urllib.request
import urllib.error
import http.cookiejar
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "Korean Porn Movie"
HOSTS = ["https://koreanpornmovie.com"]
UA = "Mozilla/5.0 (Linux; Android 13; Pixel) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 30
DEBUG = False
VOD_ID_PREFIX = ""
STYLE = {"type": "rect", "ratio": 1.78}

_CATEGORY_SLUGS = [
    "amateur", "babe", "babysitter", "bbw", "big-ass", "big-natural-tits",
    "big-tits", "blowjob", "brunette", "bukkake", "celebrity", "chinese",
    "college", "creampie", "cumshot", "erotic", "female-orgasm", "fetish",
    "glasses", "group", "handjob", "hardcore", "homemade", "kissing",
    "korean", "lingerie", "masturbation", "milf", "petite",
    "popular-with-women", "pov", "public", "reality", "role-play",
    "romantic", "small-tits", "solo-female", "teen", "threesome",
    "uncategorized", "webcam",
]

_SORT_OPTS = [
    {"n": "最新", "v": "latest"},
    {"n": "随机", "v": "random"},
    {"n": "最长", "v": "longest"},
    {"n": "最短", "v": "shortest"},
]


def _class_name(slug):
    return slug.replace("-", " ").title()


def _extend_val(extend, key, default):
    if not isinstance(extend, dict):
        return default
    v = extend.get(key)
    if v is None or v == "" or v == "all":
        return default
    return v

class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self._cj = http.cookiejar.CookieJar()
            self._opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(self._cj),
                urllib.request.HTTPSHandler(context=ctx))
        except Exception:
            self._opener = None

    def init(self, extend=""):
        if isinstance(extend, dict):
            cfg = extend
        elif extend:
            try:
                cfg = json.loads(extend)
            except Exception:
                cfg = {}
        else:
            cfg = {}
        if not isinstance(cfg, dict):
            return
        site = (cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
        if site:
            with self._lock:
                self.hosts = [site] + [h for h in self.hosts if h != site]
                self.host = self.hosts[0]
        self.options = cfg
        self._seen = {}

    def getDependence(self):
        return []

    def destroy(self):
        with self._lock:
            self._cache.clear()
            self._cache_time.clear()
        self.options = {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        if action == "toast":
            return {"msg": "这是测试 Toast"}
        return {"msg": "不支持此操作"}

    def _classes(self):
        classes = [
            {"type_id": "home_latest", "type_name": "最新"},
            {"type_id": "category_korean", "type_name": "韩国"},
        ]
        for slug in _CATEGORY_SLUGS:
            if slug == "korean":
                continue
            classes.append({"type_id": "cat_" + slug, "type_name": _class_name(slug)})
        return classes

    def _filters(self, classes):
        filters = {}
        for c in classes:
            tid = c["type_id"]
            if tid == "category_korean" or tid.startswith("cat_"):
                filters[tid] = [
                    {
                        "key": "sort",
                        "name": "排序",
                        "init": "latest",
                        "value": _SORT_OPTS,
                    }
                ]
        return filters

    def _hosts_ready(self):
        return True

    @staticmethod
    def _to_str(c):
        if c is None:
            return ""
        if isinstance(c, str):
            return c
        if isinstance(c, (bytes, bytearray)):
            return bytes(c).decode("utf-8", "replace")
        if isinstance(c, (list, tuple)):
            parts = []
            for p in c:
                if isinstance(p, (bytes, bytearray)):
                    parts.append(bytes(p))
                elif isinstance(p, str):
                    parts.append(p.encode("utf-8"))
                else:
                    parts.append(str(p).encode("utf-8"))
            try:
                return b"".join(parts).decode("utf-8", "replace")
            except Exception:
                return ""
        try:
            return str(c)
        except Exception:
            return ""

    def _fetch(self, url, headers=None, timeout=10000):
        if DEBUG:
            print("[KPM] fetch:", url)
        hdrs = {"User-Agent": UA, "Referer": self.host + "/"}
        if headers:
            hdrs.update(headers)
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"headers": hdrs, "timeout": timeout}
                r = net.req(url, opts)
                if isinstance(r, dict):
                    if r.get("error"):
                        raise Exception(str(r.get("error")))
                    code = r.get("code", 200)
                    try:
                        code = int(code)
                    except Exception:
                        code = 200
                    if not (200 <= code < 300):
                        raise Exception("HTTP %s" % code)
                    c = self._to_str(r.get("content", ""))
                    if c:
                        return c
                    raise Exception("empty content")
                c = self._to_str(r)
                if c:
                    return c
            except Exception:
                pass
        fetch = getattr(self, "fetch", None)
        if callable(fetch):
            try:
                rsp = fetch(url, headers=hdrs, timeout=(timeout or 10000) / 1000)
                c = ""
                if hasattr(rsp, "content"):
                    c = self._to_str(rsp.content)
                elif hasattr(rsp, "text"):
                    c = self._to_str(rsp.text)
                else:
                    c = self._to_str(rsp)
                if c:
                    return c
            except Exception:
                pass
        if self._opener is not None:
            req = urllib.request.Request(url, headers=hdrs)
            resp = self._opener.open(req, timeout=(timeout or 10000) / 1000)
            c = self._to_str(resp.read())
            if c:
                return c
        raise Exception("no network layer available")

    def _req_json(self, url, headers=None):
        txt = self._fetch(url, headers)
        try:
            return json.loads(txt)
        except Exception:
            return {}

    def _parse_list(self, html):
        items = []
        seen = set()
        for m in re.finditer(r'<article\s+[^>]*data-video-id="[^"]*"[^>]*>.*?</article>', html, re.S):
            block = m.group(0)
            hrefm = re.search(r'href="(https?://[^"]+)"', block)
            if not hrefm:
                continue
            raw = hrefm.group(1).strip()
            if any(x in raw for x in ("/actor/", "/tag/", "/category/", "/author/", "/feed/", "/wp-", "/page/", "theporndude.com")):
                continue
            tm = re.search(r'title="([^"]+)"', block)
            if not tm:
                tm = re.search(r'<span>([^<]+)</span>', block)
            img = re.search(r'src="(https?://[^"]+wp-content/uploads/[^"]+)"', block)
            dur = re.search(r'<span class="duration"><i class="fa fa-clock-o"></i>([^<]+)</span>', block)
            vod_id = raw.rstrip("/")
            if vod_id in seen:
                continue
            seen.add(vod_id)
            items.append({
                "vod_id": vod_id,
                "vod_name": unescape(tm.group(1)).strip() if tm else "",
                "vod_pic": unescape(img.group(1)).strip() if img else "",
                "vod_remarks": unescape(dur.group(1)).strip() if dur else "",
            })
        return items

    def _home_items(self):
        url = f"{self.host}/?filter=latest"
        try:
            html = self._fetch(url)
        except Exception:
            return []
        return self._parse_list(html)

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": [self._vod(x) for x in self._home_items()]}

    @staticmethod
    def _int(v, d):
        try:
            return int(v)
        except Exception:
            try:
                return int(str(v).strip())
            except Exception:
                return d

    def _build_category_url(self, tid, pg, extend):
        pg = self._int(pg, 1)
        if tid == "home_latest":
            if pg <= 1:
                return f"{self.host}/?filter=latest"
            return f"{self.host}/?filter=latest&paged={pg}"
        if tid == "category_korean":
            sort = _extend_val(extend, "sort", "latest")
            if pg <= 1:
                return f"{self.host}/category/korean/?filter={sort}"
            return f"{self.host}/category/korean/page/{pg}/?filter={sort}"
        if tid.startswith("cat_"):
            slug = tid[4:]
            sort = _extend_val(extend, "sort", "latest")
            return f"{self.host}/category/{slug}/?filter={sort}"
        return ""

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        if tid.startswith("cat_"):
            pg = 1
        sort = _extend_val(extend, "sort", "latest")
        url = self._build_category_url(tid, pg, extend)
        if not url:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        try:
            html = self._fetch(url)
        except Exception:
            html = ""
        items = self._parse_list(html)
        key = (tid, sort)
        seen = self._seen.setdefault(key, set())
        new_items = []
        for x in items:
            vid = x["vod_id"]
            if vid not in seen:
                seen.add(vid)
                new_items.append(x)
        if tid.startswith("cat_"):
            pagecount = pg
        elif sort == "random":
            pagecount = 9999
        else:
            pagecount = pg if len(new_items) < PAGE_SIZE else 9999
        return {
            "list": [self._vod(x) for x in new_items],
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def _extract_mp4_from_post(self, html):
        cands = []
        for m in re.finditer(r'<iframe[^>]*srcdoc="([^"]*)"', html):
            doc = unescape(m.group(1))
            cands.extend(re.findall(r'<source src="([^"]+)"', doc))
        cands.extend(re.findall(r'<source src="([^"]+)"', html))
        cands.extend(re.findall(r'https?://[^\s"\'<>]+?\.mp4[^\s"\'<>]*', html))
        for s in cands:
            s = unescape(s).strip()
            if s.endswith(".mp4") or ".mp4?" in s:
                return s
        return ""

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        out = []
        for vod_id in ids:
            if not vod_id.startswith("http"):
                vod_id = self.host.rstrip("/") + "/" + vod_id.lstrip("/")
            try:
                html = self._fetch(vod_id)
            except Exception:
                html = ""
            title_m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
            title = unescape(re.sub("<[^>]+>", "", title_m.group(1)).strip()) if title_m else ""
            og_img_m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
            og_img = unescape(og_img_m.group(1)).strip() if og_img_m else ""
            if not og_img:
                pm = re.search(r'src="(https?://[^"]+wp-content/uploads/[^"]+\.(?:jpg|jpeg|png|webp))"', html)
                og_img = unescape(pm.group(1)).strip() if pm else ""
            mp4 = self._extract_mp4_from_post(html)
            tags = []
            for m in re.finditer(r'class="[^"]*(?:category|tag|actors)-([a-z0-9\-]+)"', html):
                t = m.group(1)
                if t not in tags:
                    tags.append(t)
            desc_parts = []
            if title:
                desc_parts.append(title)
            if tags:
                desc_parts.append("\n".join("· " + t for t in tags[:30]))
            vod = {
                "vod_id": vod_id,
                "vod_name": title,
                "vod_pic": og_img,
                "vod_content": "\n".join(desc_parts),
                "vod_play_from": "正片" if mp4 else "",
                "vod_play_url": ("%s$%s" % (title, mp4)) if mp4 else "",
            }
            out.append(vod)
        return {"list": out}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        url = f"{self.host}/?s={quote(key)}&paged={pg}"
        try:
            html = self._fetch(url)
        except Exception:
            html = ""
        items = self._parse_list(html)
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pg if len(items) < PAGE_SIZE else 9999,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        headers = {"User-Agent": UA, "Referer": self.host + "/"}
        return {
            "parse": 0,
            "url": id,
            "header": headers,
        }

    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, params):
        return [404, "text/plain", ""]

    def _vod(self, item):
        vod = {
            "vod_id": item.get("vod_id", ""),
            "vod_name": item.get("vod_name", ""),
            "vod_pic": item.get("vod_pic", ""),
            "vod_remarks": item.get("vod_remarks", ""),
        }
        return vod
