# -*- coding: utf-8 -*-
# [Javrate¹⁸ 更新于:2026-11-10 13:00]
import base64
import gzip
import json
import re
import threading
import time
import urllib.request
import zlib
from urllib.parse import quote, unquote, urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        pass

NAME = "Javrate"
HOST = "https://www.javrate.com"
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 26
CACHE_TTL = 60
DEBUG = False
VOD_ID_PREFIX = ""

CATS = [
    ("latest", "最新更新", "/movie/new", "path"),
    ("uncensored", "無碼A片", "/menu/uncensored", "path"),
    ("censored", "日本A片", "/menu/censored", "path"),
    ("chinese", "國產AV", "/menu/chinese", "path"),
    ("subtitle", "中文字幕", "/movie/subtitle", "path"),
    ("demosaic", "無碼破解", "/movie/demosaic", "path"),
    ("best", "熱門", "/best", "query"),
]
DEFAULT_SORT = {"latest": 2, "uncensored": 5, "censored": 5, "chinese": 5, "subtitle": 1, "demosaic": 1}
FOLDERS = [
    ("actor", "💃女優"),
    ("issuer", "🎬A片廠商"),
    ("movieset", "🗂️專輯"),
    ("keyword", "🏷️分類找片"),
]
PIC_CDN = "picture.avking.xyz"


class Spider(BaseSpider):

    def __init__(self):
        self.host = HOST
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self._tok = None
        self._master_url = ""
        self._cat_sort = {}
        self._cat_pagecount = {}
        self._actor_video_cache = {}  # {internal_actorId: set(vod_ids)}

    def init(self, extend=""):
        self.options = extend if isinstance(extend, dict) else {}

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

    def homeContent(self, filter):
        classes = []
        for tid, nm, base, kind in CATS:
            classes.append({"type_id": tid, "type_name": nm})
        for ftype, fnm in FOLDERS:
            classes.append({"type_id": "folder/%s/_" % ftype, "type_name": fnm})
        result = {"class": classes}
        html = self._get_html(HOST + "/")
        items = self._parse_cards(html or "") if html else []
        result["list"] = [self._vod(x) for x in items[:30]]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend=None):
        pg = self._int(pg, 1)
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        extend = extend or {}
        if tid.startswith("actor/") or tid.startswith("director/"):
            name = unquote(tid.split("/", 1)[1])
            items = self._fetch_search(name, pg)
            return self._page([self._vod(x) for x in items], pg, self._search_pagecount(name))
        if tid.startswith("tag/"):
            name = unquote(tid.replace("tag/", "", 1))
            items = self._fetch_search(name, pg)
            return self._page([self._vod(x) for x in items], pg, self._search_pagecount(name))
        if tid.startswith("folder/"):
            parts = tid.split("/", 2)
            if len(parts) == 3:
                ftype, fval = parts[1], unquote(parts[2])
                if not fval or fval == "_":
                    # 列表页支持分页（仅 actor）
                    if ftype == "actor":
                        items = self._fetch_folder_entries(ftype, pg)
                        pagecount = self._cat_pagecount.get("folder_actor_list", 9999 if len(items) >= PAGE_SIZE else pg)
                    else:
                        items = self._fetch_folder_entries(ftype)
                        pagecount = 9999 if len(items) >= PAGE_SIZE else pg
                    return {"list": items, "page": pg, "pagecount": pagecount, "limit": PAGE_SIZE, "total": 999999}
                items = self._fetch_folder(ftype, fval, pg)
                return self._page([self._vod(x) for x in items], pg, self._folder_pagecount(ftype, fval))
        items = self._fetch_list(tid, pg, extend)
        return self._page([self._vod(x) for x in items], pg, self._cat_pagecount.get(tid))

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for response in responses for item in (response.get("list") or [])]
        return merged

    def _detail(self, vid):
        vid = str(vid or "").strip()
        if not vid or not re.match(r"^[0-9a-f-]+$", vid):
            return {"list": []}
        html = self._get_html(HOST + "/movie/detail/%s.html" % vid)
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        d = self._parse_detail(html)
        if not d.get("url"):
            return {"list": [], "msg": "未找到播放地址"}
        content = self._detail_content(d)
        vod = {
            "vod_id": vid,
            "vod_name": d.get("name") or vid,
            "vod_pic": self._pic_url(d.get("pic") or ""),
            "type_name": d.get("category") or "",
            "vod_year": str(d.get("year") or ""),
            "vod_area": "",
            "vod_remarks": d.get("remarks") or "",
            "vod_director": "",
            "vod_actor": "、".join(self._clickable("actor", a) for a in d.get("actors") or []),
            "vod_content": content,
            "vod_play_from": "正片",
            "vod_play_url": "正片$%s" % d.get("url"),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        key = str(key or "").strip()
        items = self._fetch_search(key, pg)
        return self._page([self._vod(x) for x in items], pg, self._search_pagecount(key))

    def playerContent(self, flag, id, vipFlags=None):
        raw = str(id or "").strip()
        if not raw.startswith("http"):
            return {"parse": 0, "msg": "无法获取播放地址"}
        self._master_url = raw
        return {
            "parse": 0,
            "jx": 0,
            "url": self._proxy_url({"type": "hls", "url": self._e64(raw), "ext": ".m3u8"}),
            "header": self._string_map({"User-Agent": UA, "Referer": HOST + "/"}),
        }

    def liveContent(self, url):
        return "[]"

    def action(self, action):
        return {"msg": "不支持此操作"}

    def proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        ptype = params.get("type")
        if ptype in ("hls", "seg"):
            raw = self._d64(params.get("url") or "")
            if not raw:
                return [404, "text/plain", ""]
            signed = self._get_signed(raw)
            if not signed:
                return [404, "text/plain", "sign fail"]
            data = self._download_bytes(signed)
            if not data:
                return [502, "text/plain", "fetch fail"]
            if ptype == "hls":
                text = data.decode("utf-8", "replace")
                if "#EXTM3U" not in text:
                    return [404, "text/plain", "bad m3u8"]
                base_dir = raw.rsplit("/", 1)[0]
                out = self._rewrite_m3u8(text, base_dir)
                return [200, "application/vnd.apple.mpegurl", self._img_stream(out.encode("utf-8")), {}]
            return [200, "video/mp2t", self._img_stream(data), {}]
        if ptype == "pic":
            real = self._d64(params.get("url") or "")
            raw = self._download_bytes(real)
            if not raw:
                return [404, "text/plain", ""]
            return [200, self._mime(raw), self._img_stream(raw), {}]
        return [404, "text/plain", ""]

    localProxy = proxy

    def _img_stream(self, data):
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "stream"):
            try:
                def _gen():
                    yield data
                return net.stream(_gen())["stream"]
            except Exception:
                pass
        return data

    def _req(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                if isinstance(resp, dict):
                    return resp
                if isinstance(resp, str) and resp.strip():
                    return {"code": 200, "content": resp, "headers": {}, "error": None}
                if isinstance(resp, (bytes, bytearray)):
                    return {"code": 200, "content": resp.decode("utf-8", "replace"), "headers": {}, "error": None}
                if isinstance(resp, str) and not resp.strip():
                    raise ValueError("empty string response")
                return {"code": 0, "content": "", "headers": {}, "error": "bad resp"}
            except Exception:
                pass
            try:
                resp = net.req(url, json.dumps(opts, ensure_ascii=False))
                if isinstance(resp, dict):
                    return resp
                if isinstance(resp, str):
                    return {"code": 200, "content": resp, "headers": {}, "error": None}
                if isinstance(resp, (bytes, bytearray)):
                    return {"code": 200, "content": resp.decode("utf-8", "replace"), "headers": {}, "error": None}
            except Exception:
                pass
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            data = None
            method = (kw.get("method") or "GET").upper()
            params = kw.get("params")
            if params:
                sep = "&" if "?" in url else "?"
                url = url + sep + "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            if method == "POST":
                body = kw.get("data") or kw.get("body") or {}
                if isinstance(body, dict):
                    data = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in body.items()).encode()
                elif isinstance(body, str):
                    data = body.encode()
                else:
                    data = body
                headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _get_html(self, url, **kw):
        resp = self._req(url, **kw)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return resp.get("content", "")

    def _download_bytes(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"buffer": 3, "timeout": kw.get("timeout", 20000)}
                if kw.get("headers"):
                    opts["headers"] = kw["headers"]
                if hasattr(net, "reqParts"):
                    return net.reqParts(url, opts)[1]
                r = net.req(url, opts)
                if isinstance(r, dict):
                    c = r.get("content") or b""
                    return c.encode("utf-8", "replace") if isinstance(c, str) else c
                if isinstance(r, str):
                    return r.encode("utf-8", "replace")
                if isinstance(r, (bytes, bytearray)):
                    return r
                return b""
            except Exception:
                pass
            try:
                opts = {"buffer": 3, "timeout": kw.get("timeout", 20000)}
                if kw.get("headers"):
                    opts["headers"] = kw["headers"]
                sopts = json.dumps(opts, ensure_ascii=False)
                if hasattr(net, "reqParts"):
                    return net.reqParts(url, sopts)[1]
                r = net.req(url, sopts)
                if isinstance(r, dict):
                    c = r.get("content") or b""
                    return c.encode("utf-8", "replace") if isinstance(c, str) else c
                if isinstance(r, str):
                    return r.encode("utf-8", "replace")
                if isinstance(r, (bytes, bytearray)):
                    return r
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, headers=kw.get("headers") or {"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=(kw.get("timeout") or 20000) / 1000.0) as resp:
                return resp.read()
        except Exception:
            return b""

    def _req_json(self, url, data=None, **kw):
        net = getattr(self, "net", None)
        headers = kw.get("headers") or {}
        headers = dict(headers)
        headers.setdefault("Content-Type", "application/json")
        result = None
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000), "method": "POST", "postType": "json", "data": data or {}, "headers": headers}
                resp = net.req(url, opts)
                if isinstance(resp, dict):
                    if not resp.get("error") and 200 <= (resp.get("code") or 0) < 300:
                        result = json.loads(resp.get("content") or "{}")
                    elif isinstance(resp.get("content"), str) and resp.get("content").strip():
                        result = json.loads(resp["content"])
                elif isinstance(resp, str):
                    if resp.strip():
                        result = json.loads(resp)
            except Exception:
                pass
            if result is None:
                try:
                    resp = net.req(url, json.dumps(opts, ensure_ascii=False))
                    if isinstance(resp, str):
                        if resp.strip():
                            result = json.loads(resp)
                    elif isinstance(resp, dict):
                        if not resp.get("error") and 200 <= (resp.get("code") or 0) < 300:
                            result = json.loads(resp.get("content") or "{}")
                except Exception:
                    pass
        if result is None:
            try:
                h = dict(headers or {})
                h.setdefault("User-Agent", UA)
                h.setdefault("Referer", HOST + "/")
                h.setdefault("Content-Type", "application/json")
                req = urllib.request.Request(url, data=json.dumps(data or {}).encode(), headers=h, method="POST")
                with urllib.request.urlopen(req, timeout=(kw.get("timeout") or 15000) / 1000.0) as resp:
                    result = json.loads(resp.read().decode("utf-8", "replace"))
            except Exception:
                result = {}
        return result

    def _get_signed(self, raw, tries=3):
        try:
            p = urlsplit(raw).path
            segs = [s for s in p.split("/") if s]
            root = "/" + segs[0] + "/" if segs else ""
        except Exception:
            root = raw.rsplit("/", 1)[0]
        cache = self._token_cache if hasattr(self, "_token_cache") else None
        if cache is None:
            self._token_cache = {}
            cache = self._token_cache
        now = int(time.time())
        ent = cache.get(root)
        if ent and ent[1] > now:
            return raw + ("&" if "?" in raw else "?") + ent[0]
        for i in range(tries):
            try:
                d = self._req_json(HOST + "/api/bunnytoken/generate", {"m3u8Url": raw}, timeout=8000)
                su = (d.get("data") or {}).get("signedUrl") or ""
                if su:
                    q = su.split("?", 1)[1] if "?" in su else ""
                    ex = 0
                    for part in q.split("&"):
                        if part.startswith("expires="):
                            try:
                                ex = int(part.split("=", 1)[1])
                            except Exception:
                                ex = 0
                    cache[root] = (q, ex)
                    return su
            except Exception:
                pass
            if i < tries - 1:
                time.sleep(0.4)
        return ""

    def _rewrite_m3u8(self, text, base_dir):
        out = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("#"):
                if 'URI="' in s and ("EXT-X-KEY" in s or "EXT-X-MAP" in s):
                    def _rep(m):
                        u = m.group(2)
                        if u.startswith("http"):
                            return m.group(1) + self._proxy_url({"type": "seg", "url": self._e64(u), "ext": ".ts"}) + m.group(3)
                        return m.group(1) + self._proxy_url({"type": "seg", "url": self._e64(base_dir + "/" + u), "ext": ".ts"}) + m.group(3)
                    s = re.sub(r'(URI=")([^"]+)(")', _rep, s)
                out.append(s)
                continue
            absu = s if s.startswith("http") else base_dir + "/" + s
            if ".m3u8" in absu:
                out.append(self._proxy_url({"type": "hls", "url": self._e64(absu), "ext": ".m3u8"}))
            else:
                out.append(self._proxy_url({"type": "seg", "url": self._e64(absu), "ext": ".ts"}))
        return "\n".join(out) + "\n"

    def _parse_cards(self, html):
        items = []
        seen = set()
        for m in re.finditer(r'<a[^>]*href="(/movie/detail/([0-9a-f-]+)\.html)"[^>]*>', html):
            vid = m.group(2)
            if vid in seen:
                continue
            # 过滤固定推荐位：检查 window 内是否有 mgn-picture/mg-picture 或 mgn-title/mg-title
            window = html[m.start():m.start() + 4000]
            if not ("mgn-picture" in window or "mg-picture" in window or "mgn-title" in window or "mg-title" in window):
                continue
            window = html[m.start():m.start() + 4000]
            title = ""
            tm = re.search(r'title="([^"]*)"', window)
            if tm:
                title = self._unescape(tm.group(1))
            pic = ""
            pm = re.search(r'<img[^>]*src="([^"]+)"[^>]*class="(?:mg-cover|mgn-cover|mgn-picture[^"]*)"', window)
            if not pm:
                pm = re.search(r'<img[^>]*src="([^"]+)"', window)
            if pm:
                pic = pm.group(1)
            remarks = ""
            rm = re.search(r'mg-badge[^>]*>([^<]*)</span>', window)
            if rm:
                remarks = self._unescape(rm.group(1)).strip()
            dm = re.search(r'mg-badge--duration[^>]*>([^<]*)</span>', window)
            if dm:
                remarks = self._unescape(dm.group(1)).strip()
            code = ""
            cm = re.search(r'data-movie-code="([^"]*)"', window)
            if cm:
                code = cm.group(1)
            if not title:
                continue
            seen.add(vid)
            items.append({"id": vid, "name": title, "pic": pic, "remarks": remarks, "code": code})
        return items

    def _parse_detail(self, html):
        d = {}
        name = ""
        pic = ""
        url = ""
        desc = ""
        code = ""
        duration = ""
        actors = []
        upload = ""
        views = ""
        m = re.search(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
        if m:
            try:
                jd = json.loads(m.group(1))
                if isinstance(jd, list):
                    jd = jd[0] if jd else {}
                if jd.get("@type") == "Movie" or "contentUrl" in str(jd):
                    name = jd.get("name") or ""
                    pic = jd.get("thumbnailUrl") or jd.get("image") or ""
                    url = jd.get("contentUrl") or ""
                    desc = jd.get("description") or ""
                    duration = jd.get("duration") or ""
                    upload = jd.get("uploadDate") or ""
                    views = ""
                    ist = jd.get("interactionStatistic")
                    if isinstance(ist, list):
                        for it in ist:
                            views = it.get("userInteractionCount") or views
                    elif isinstance(ist, dict):
                        views = ist.get("userInteractionCount") or ""
                    views = str(views)
                    for a in jd.get("actor") or []:
                        if isinstance(a, dict):
                            actors.append(a.get("name") or "")
                        else:
                            actors.append(str(a))
                    iv = jd.get("identifier") or {}
                    code = iv.get("value") if isinstance(iv, dict) else iv
            except Exception:
                pass
        if not url:
            um = re.search(r'"contentUrl":\s*"([^"]+)"', html)
            if um:
                url = um.group(1)
        if not name:
            nm = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
            if nm:
                name = re.sub(r"<[^>]+>", "", nm.group(1)).strip()
                name = self._unescape(name)
        tags = []
        for m in re.finditer(r'<a[^>]*href="/keywords/movie/[^"]*"[^>]*data-keyword-name="([^"]*)"', html):
            t = self._unescape(m.group(1))
            if t and t not in tags:
                tags.append(t)
        issuer = ""
        im = re.search(r'<meta name="keywords" content="([^"]*)"', html)
        if im:
            kws = [k.strip() for k in self._unescape(im.group(1)).split(",")]
            if len(kws) > 1:
                issuer = kws[1]
        rating = ""
        rm = re.search(r'aria-label="評分\s*([0-9.]+)"', html)
        if rm:
            rating = rm.group(1)
        remarks = ""
        dm = re.search(r'>\s*(\d{2})\s*:\s*(\d{2})\s*:\s*(\d{2})\s*<', html)
        if dm:
            remarks = "%s:%s:%s" % (dm.group(1), dm.group(2), dm.group(3))
        else:
            dm2 = re.search(r'badge[^>]*>\s*(\d{2}:\d{2}:\d{2})\s*<', html)
            if dm2:
                remarks = dm2.group(1)
        year = ""
        if upload:
            ym = re.search(r"(\d{4})", upload)
            if ym:
                year = ym.group(1)
        return {
            "name": name, "pic": pic, "url": url, "desc": desc, "code": code,
            "duration": duration, "actors": actors, "tags": tags, "issuer": issuer,
            "rating": rating, "year": year, "remarks": remarks, "views": views,
            "category": issuer,
        }

    def _detail_content(self, d):
        lines = []
        if d.get("code"):
            lines.append("番号：" + d["code"])
        if d.get("issuer"):
            lines.append("片商：" + d["issuer"])
        if d.get("year"):
            lines.append("年份：" + d["year"])
        if d.get("rating"):
            lines.append("评分：" + d["rating"])
        if d.get("views"):
            lines.append("观看：" + d["views"])
        if d.get("actors"):
            lines.append("演员：" + "、".join(self._clickable("actor", a) for a in d["actors"]))
        if d.get("tags"):
            lines.append("标签：" + " ".join(self._clickable("tag", t) for t in d["tags"]))
        if d.get("desc"):
            lines.append(d["desc"])
        return "\n".join(lines)

    def _fetch_list(self, tid, pg, extend):
        base, kind = "", ""
        sort = DEFAULT_SORT.get(tid, 1)
        for cid, nm, b, k in CATS:
            if cid == tid:
                base, kind = b, k
                break
        if not base:
            return []
        if kind == "path":
            url = "%s/%d-2-%d" % (HOST + base, sort, pg)
        else:
            url = "%s%s?page=%d" % (HOST + base, "", pg)
        html = self._get_html(url)
        if not html:
            return []
        items = self._parse_cards(html)
        pc = self._parse_pagecount(html)
        if pc:
            self._cat_pagecount[tid] = pc
        return items[:PAGE_SIZE]

    def _fetch_search(self, keyword, pg):
        pg = self._int(pg, 1)
        enc = quote(keyword, safe="")
        url = f"{HOST}/search/A%E7%89%87/{enc}?tab=movie&page={pg}"
        html = self._get_html(url)
        if not html:
            return []
        items = self._parse_cards(html)
        pc = self._parse_pagecount(html)
        if pc:
            self._cat_pagecount["search_" + keyword] = pc
        return items[:PAGE_SIZE]

    def _search_pagecount(self, keyword):
        return self._cat_pagecount.get("search_" + keyword)

    def _parse_pagecount(self, html):
        m = re.search(r'data-page-info="[^"]*共\s*(\d+)\s*頁', html)
        if m:
            return self._int(m.group(1), 0)
        m = re.search(r'共\s*(\d+)\s*頁', html)
        if m:
            return self._int(m.group(1), 0)
        return 0

    def _fetch_folder_entries(self, ftype, pg=1):
        if ftype == "actor":
            # 女优列表分页: /actor/list/1-1-{pg}.html
            url = "%s/actor/list/1-1-%d.html" % (HOST, pg)
        else:
            url_map = {"actor": "/actor/list/1-1-1.html", "issuer": "/issuer", "movieset": "/moviesets", "keyword": "/keywords/movie"}
            url = HOST + url_map.get(ftype, "/issuer")
        html = self._get_html(url)
        if not html:
            return []
        items = []
        seen = set()
        if ftype == "actor":
            for m in re.finditer(r'<a[^>]*href="(/actor/detail/([0-9a-f-]+)\.html)"[^>]*title="([^"]*)"[^>]*>', html):
                vid, nm = m.group(2), self._unescape(m.group(3))
                if vid in seen or not nm:
                    continue
                window = html[m.start():m.start() + 1200]
                pm = re.search(r'<img[^>]*src="([^"]+)"', window)
                items.append(self._folder_vod("actor", vid, nm, None, pm.group(1) if pm else ""))
                seen.add(vid)
            # 解析女优列表总页数
            pc = self._parse_pagecount(html)
            if pc:
                self._cat_pagecount["folder_actor_list"] = pc
        elif ftype == "issuer":
            for m in re.finditer(r'<a[^>]*href="(/issuer/[^"]*)"[^>]*data-issuer-name="([^"]*)"[^>]*>', html):
                href, nm = self._unescape(m.group(1)), self._unescape(m.group(2))
                if not nm or href in seen:
                    continue
                window = html[m.start():m.start() + 600]
                cnt = ""
                cm = re.search(r'data-movie-count="([^"]*)"', window)
                if cm:
                    cnt = cm.group(1)
                items.append(self._folder_vod("issuer", href, nm, cnt, self._bg_image(window)))
                seen.add(href)
        elif ftype == "movieset":
            for m in re.finditer(r'<a[^>]*href="(/moviesets/[^"]*)"[^>]*data-movieset-name="([^"]*)"[^>]*>', html):
                href, nm = self._unescape(m.group(1)), self._unescape(m.group(2))
                if not nm or href in seen:
                    continue
                window = html[m.start():m.start() + 600]
                cnt = ""
                cm = re.search(r'data-movie-count="([^"]*)"', window)
                if cm:
                    cnt = cm.group(1)
                items.append(self._folder_vod("movieset", href, nm, cnt, self._bg_image(window)))
                seen.add(href)
        elif ftype == "keyword":
            for m in re.finditer(r'<a[^>]*href="(/keywords/movie/[^"]*)"[^>]*data-keyword-name="([^"]*)"[^>]*>', html):
                href, nm = self._unescape(m.group(1)), self._unescape(m.group(2))
                if not nm or href in seen:
                    continue
                window = html[m.start():m.start() + 600]
                cnt = ""
                cm = re.search(r'data-keyword-count="([^"]*)"', window)
                if cm:
                    cnt = cm.group(1)
                items.append(self._folder_vod("keyword", href, nm, cnt, self._bg_image(window)))
                seen.add(href)
        return items

    def _fetch_folder(self, ftype, fval, pg):
        if ftype == "actor":
            # 女优视频列表用单独页面 /actor/movie/{pg}-0-2-1/{internal_actorId}.html
            # 先从详情页提取内部 actorId
            cache_key = "actor_internal_id_%s" % fval
            internal_id = self._cat_pagecount.get(cache_key)
            if not internal_id:
                url = "%s/actor/detail/%s.html" % (HOST, quote(str(fval or ""), safe=""))
                html = self._get_html(url)
                if not html:
                    return []
                # 提取内部 actorId: 从 window.__SITE_TRACKER_PAGE_CONFIG__ 或 movielist 链接
                m = re.search(r'actorId\s*:\s*"([^"]+)"', html)
                if not m:
                    m = re.search(r'/actor/movie/([0-9a-f-]+)\.html', html)
                if m:
                    internal_id = m.group(1)
                    self._cat_pagecount[cache_key] = internal_id
            if not internal_id:
                return []
            
            # 请求电影列表页
            url = "%s/actor/movie/%d-0-2-1/%s.html" % (HOST, pg, internal_id)
            html = self._get_html(url)
            if not html:
                return []
            items = self._parse_cards(html)
            pc = self._parse_pagecount(html)
            if pc:
                self._cat_pagecount["folder_%s_%s" % (ftype, fval)] = pc
            elif pg == 1:
                pass
            
            # 跨页去重：使用实例缓存
            if internal_id not in self._actor_video_cache:
                self._actor_video_cache[internal_id] = set()
            seen_vids = self._actor_video_cache[internal_id]
            unique_items = []
            new_count = 0
            for item in items:
                vid = item.get("id")
                if vid and vid not in seen_vids:
                    seen_vids.add(vid)
                    unique_items.append(item)
                    new_count += 1
            
            # 记录真实最后一页（去重后仍有内容的最后一页）
            real_end_key = "folder_%s_%s_real_end" % (ftype, fval)
            if new_count > 0:
                self._cat_pagecount[real_end_key] = pg
            else:
                # 本页无新内容：使用记录的真实最后一页作为 pagecount
                real_end = self._cat_pagecount.get(real_end_key, pg)
                self._cat_pagecount["folder_%s_%s" % (ftype, fval)] = real_end
                # 清空缓存以便下次刷新
                self._actor_video_cache[internal_id] = set()
                return []
            return unique_items
        else:
            fval = str(fval or "")
            path = quote(fval, safe="/") if fval else ""
            url = HOST + path + ("?page=%d&sort=5" % pg if "?" not in fval else "&page=%d" % pg)
            html = self._get_html(url)
            if not html:
                return []
            items = self._parse_cards(html)
            pc = self._parse_pagecount(html)
            if pc:
                self._cat_pagecount["folder_%s_%s" % (ftype, fval)] = pc
            elif ftype in ("keyword", "movieset"):
                # 这些类型可能无分页，若解析不到则默认 1
                self._cat_pagecount["folder_%s_%s" % (ftype, fval)] = 1
            return items

    def _folder_pagecount(self, ftype, fval):
        return self._cat_pagecount.get("folder_%s_%s" % (ftype, fval))

    def _bg_image(self, html):
        m = re.search(r"--bg-image:\s*url\(['\"]?([^'\")]+)['\"]?\)", html)
        return m.group(1) if m else ""

    def _folder_vod(self, ftype, value, name, count, pic=""):
        return {
            "vod_id": self._folder_id(ftype, value),
            "vod_name": str(name or ""),
            "vod_pic": self._pic_url(pic) if pic else "",
            "vod_remarks": ("%s部" % count) if count else "",
            "vod_tag": "folder",
        }

    def _folder_id(self, ftype, value):
        return "folder/%s/%s" % (ftype, quote(value, safe=""))

    def _page(self, items, pg, pagecount=None):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        total = len(items)
        if pagecount:
            has_more = page < pagecount
        else:
            has_more = total >= PAGE_SIZE
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount if pagecount else (9999 if has_more else page),
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        return {
            "vod_id": vid,
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": self._pic_url(item.get("pic") or ""),
            "vod_remarks": item.get("remarks") or "",
        }

    def _pic_url(self, u):
        if not u:
            return ""
        return u

    def _proxy_url(self, params):
        if hasattr(self, "proxyUrl"):
            try:
                p = self.proxyUrl(params, True)
                if p:
                    return p
            except Exception:
                pass
        gp = getattr(self, "getProxyUrl", None)
        if gp is None:
            return ""
        try:
            import inspect
            names = list(inspect.signature(gp).parameters.keys())
        except Exception:
            names = ["params", "local"]
        if names and names[0] == "params":
            try:
                return gp(params, True)
            except Exception:
                pass
        base = ""
        for args in ((True,), (False,)):
            try:
                base = gp(*args)
                if base:
                    break
            except Exception:
                continue
        if not base:
            return ""
        if isinstance(params, dict) and params:
            qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
            return base + ("&" + qs if "?" in base else "?" + qs)
        return base

    @staticmethod
    def _e64(s):
        return base64.b64encode(str(s or "").encode("utf-8")).decode("utf-8")

    @staticmethod
    def _d64(s):
        s = str(s or "")
        if "%" in s:
            try:
                s = unquote(s)
            except Exception:
                pass
        pad = "=" * (-len(s) % 4)
        try:
            return base64.b64decode(s + pad).decode("utf-8", "ignore")
        except Exception:
            return s

    @staticmethod
    def _unescape(s):
        import html as _h
        return _h.unescape(str(s or ""))

    @staticmethod
    def _mime(raw):
        if isinstance(raw, (bytes, bytearray)) and raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if isinstance(raw, (bytes, bytearray)) and raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if isinstance(raw, (bytes, bytearray)) and raw[:4] == b"GIF8":
            return "image/gif"
        if isinstance(raw, (bytes, bytearray)) and raw[:4] == b"RIFF":
            return "image/webp"
        return "image/jpeg"

    @staticmethod
    def _int(x, d=0):
        try:
            return int(x)
        except Exception:
            return d

    @staticmethod
    def _string_map(value, name="headers"):
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            return {}
        return {str(k): str(v) for k, v in value.items() if v is not None}

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"}, ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)
