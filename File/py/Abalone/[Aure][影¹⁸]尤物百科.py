# -*- coding: utf-8 -*-
import json
import re
import time
import threading
import base64
import ssl
import gzip
import zlib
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

NAME = "尤物百科"
HOSTS = ["https://u5book.com"]
PERMANENT_HOSTS = ["https://u5book.com"]
RELEASE_PAGES = []
TRANSFER_PAGES = ["https://u5book11.com"]
DYNAMIC_BASES = ("cloudfront.net",)
DYNAMIC_SUBS = ()
HOST_TTL = 6 * 3600
UA = "Mozilla/5.0 (Linux; Android 13; Pixel) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 30
DEBUG = False
VOD_ID_PREFIX = ""

CLASSES = [
    ("twitter", "推特"),
    ("onlyfans", "onlyfans"),
    ("tangxin", "糖心vlog"),
    ("madou", "麻豆"),
    ("duanju", "短剧"),
    ("chigua", "吃瓜"),
]


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._good_host = None
        self._hosts = []
        self._hosts_ts = 0
        self._lock = threading.Lock()
        self.options = {}
        self._last_page = None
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
        return {"msg": "不支持此操作"}

    def homeContent(self, filter):
        result = {"class": self._classes()}
        if filter:
            result["filters"] = self._filters()
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        items = self._fetch_list(str(tid), pg, extend)
        pagecount = self._last_page
        if pagecount is None:
            pagecount = pg if len(items) < PAGE_SIZE else 9999
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(video_id)) for video_id in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for response in responses for item in (response.get("list") or [])]
        return merged

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items = self._fetch_search(str(key or "").strip(), pg)
        pagecount = self._last_page
        if pagecount is None:
            pagecount = pg if len(items) < PAGE_SIZE else 9999
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        url = self._fetch_play(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA, "Referer": self.host + "/"}),
        }

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, params):
        return [404, "text/plain", ""]

    def _classes(self):
        return [{"type_id": tid, "type_name": name} for tid, name in CLASSES]

    def _filters(self):
        return {}

    def _home_items(self):
        html = self._site_get("/")
        items = self._parse_cards(html)
        seen = set()
        out = []
        for it in items:
            vid = it.get("id") or ""
            if vid and vid not in seen:
                seen.add(vid)
                out.append(it)
        return out[:PAGE_SIZE * 3]

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        cards = self._xpath(html, '//li[contains(concat(" ", normalize-space(@class), " "), " post-list-item ")]')
        for card in cards:
            try:
                links = self._xpath(card, './/a[contains(@href, "/archives/")]')
                if not links:
                    continue
                href = ""
                title = ""
                for lk in links:
                    hh = lk.get("href") or ""
                    if re.search(r"/archives/\d+/", hh):
                        href = hh
                        t = self._xpath(lk, './/h2 | .//h3')
                        if t:
                            title = "".join(t[0].itertext()).strip() if hasattr(t[0], 'itertext') else ""
                        if not title:
                            title = "".join(lk.itertext()).strip() if hasattr(lk, 'itertext') else ""
                        break
                m = re.search(r"/archives/(\d+)/", href)
                if not m:
                    continue
                vid = m.group(1)
                pic = ""
                imgs = self._xpath(card, './/img')
                for im in imgs:
                    for k in ("data-src", "data-original", "src"):
                        v = im.get(k) or ""
                        if v and "loading" not in v:
                            pic = v
                            break
                    if pic:
                        break
                items.append({"id": vid, "name": title or vid, "pic": pic})
            except Exception:
                continue
        return items

    def _fetch_list(self, tid, pg, extend):
        if pg <= 1:
            path = "/category/" + quote(tid, safe="") + "/"
        else:
            path = "/category/" + quote(tid, safe="") + "/page/%d/" % pg
        html = self._site_get(path)
        self._last_page = self._parse_last_page(html)
        return self._parse_cards(html)

    def _fetch_search(self, keyword, pg):
        kw = quote(keyword, safe="")
        if pg <= 1:
            path = "/posts/search/" + kw + "/"
        else:
            path = "/posts/search/" + kw + "/page/%d/" % pg
        html = self._site_get(path)
        self._last_page = self._parse_last_page(html)
        return self._parse_cards(html)

    def _parse_last_page(self, html):
        if not html:
            return None
        m = re.search(r'data-last-page="(\d+)"', html)
        if m:
            return max(1, self._int(m.group(1), 1))
        nums = [int(x) for x in re.findall(r'data-last-page="(\d+)"', html)]
        if nums:
            return max(nums)
        return None

    def _detail(self, vid):
        html = self._site_get("/archives/%s/" % vid)
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        d = {}
        t = self._xpath(html, '//h1//text()')
        d["name"] = "".join(t).strip() if t else vid
        imgs = self._xpath(html, '//section[contains(concat(" ", normalize-space(@class), " "), " article ")]//img/@data-src')
        if not imgs:
            imgs = self._xpath(html, '//img[contains(@class,"lazy")]/@data-src')
        if not imgs:
            imgs = self._xpath(html, '//img[@data-src]/@data-src')
        d["pic"] = imgs[0] if imgs else ""
        au = self._xpath(html, '//a[contains(@href, "/author/")]//strong//text()')
        if au:
            d["actors"] = ["".join(au).strip()]
        else:
            d["actors"] = []
        art = self._xpath(html, '//section[contains(concat(" ", normalize-space(@class), " "), " article ")]//text()')
        d["description"] = re.sub(r"\s+", " ", " ".join(art)).strip()[:600] if art else ""
        tags = self._xpath(html, '//a[contains(@href, "/category/")]/text()')
        d["category"] = " ".join([x.strip() for x in tags if x.strip()])[:60] if tags else ""
        eps = self._extract_episodes(html)
        d["episodes"] = eps
        d["source_name"] = "正片"
        return {"list": [self._build_vod(vid, d)]}

    def _build_vod(self, vid, d):
        eps = d.get("episodes") or []
        lines = []
        for i, ep in enumerate(eps, 1):
            title = self._safe_label(ep.get("name") or ("第%d集" % i))
            url = ep.get("url") or ""
            if url:
                lines.append("%s$%s" % (title, url))
        play_url = "#".join(lines)
        if not play_url:
            play_url = "正片$" + (d.get("url") or "") if d.get("url") else ""
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": d.get("name") or vid,
            "vod_pic": self._pic_url(d.get("pic") or ""),
            "type_name": d.get("category") or "",
            "vod_year": str(d.get("year") or ""),
            "vod_area": d.get("area") or "",
            "vod_remarks": d.get("remarks") or "",
            "vod_director": self._clickable("director", d.get("director") or ""),
            "vod_actor": "、".join(self._clickable("actor", a) for a in d.get("actors") or []),
            "vod_content": d.get("description") or "",
            "vod_play_from": d.get("source_name") or "正片",
            "vod_play_url": play_url,
        }

    def _extract_episodes(self, html):
        m = re.search(r'<section class="article">(.*?)</section>', html, re.S)
        scope = m.group(1) if m else html
        seq = []
        for mm in re.finditer(r'<h2[^>]*>(.*?)</h2>|<script>(eval\(function\(p,a,c,k,e,d\).*?)</script>', scope, re.S):
            if mm.group(1) is not None:
                t = re.sub(r"<[^>]+>", "", mm.group(1)).strip()
                seq.append(("h2", t))
            else:
                u = self._unpack_js(mm.group(2))
                tok = ""
                if u:
                    tm = re.search(r"/api/player/([A-Za-z0-9_\-]+)/", u)
                    if tm:
                        tok = tm.group(1)
                seq.append(("shell", tok))
        titles = [v for k, v in seq if k == "h2"]
        tokens = [v for k, v in seq if k == "shell"]
        bucket = int(time.time() // 2000)
        eps = []
        for i in range(min(len(titles), len(tokens))):
            url = self._token_to_m3u8(tokens[i], bucket)
            if url:
                eps.append({"name": titles[i], "url": url})
        return eps

    def _token_to_m3u8(self, token, bucket):
        if not token:
            return ""
        ck = "tok:" + token
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < 3600:
                return hit
        for attempt in range(3):
            cfg_url = "%s/api/player/%s/%d?retry=%d&_ts=%d" % (
                self.host, token, bucket, attempt + 1, int(time.time() * 1000))
            cfg = self._get_html(cfg_url, headers={"Referer": self.host + "/"})
            if cfg:
                m = re.search(r"[0-9a-f]{32}", cfg)
                if m:
                    url = "%s/api.php/m3u8/p/t/%s.m3u8" % (self.host, m.group(0))
                    with self._lock:
                        self._cache[ck] = url
                        self._cache_time[ck] = time.time()
                    return url
            time.sleep(0.4)
        return ""

    def _fetch_play(self, play_id):
        return play_id or ""

    @staticmethod
    def _unpack_js(s):
        m = re.search(r"}\('(.*)',(\d+),(\d+),'(.*)'\.split\('\|'\),0,\{\}\)\)", s, re.S)
        if not m:
            return ""
        p, a, c, k = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4).split("|")

        def to36(rem):
            if rem < 10:
                return chr(rem + 48)
            if rem <= 35:
                return chr(rem + 87)
            return chr(rem + 29)

        def enc(cc):
            r = ""
            while cc > 0:
                rem = cc % a
                r = to36(rem) + r
                cc = cc // a
            return r

        d = {}
        for i in range(c):
            d[enc(i)] = k[i] if i < len(k) else enc(i)
        return re.sub(r"\b[0-9a-zA-Z_]+\b", lambda mm: d.get(mm.group(0), mm.group(0)), p)

    def _site_get(self, path):
        path = "/" + str(path).lstrip("/")
        hosts = self._hosts_ready()
        if self._good_host and self._good_host in hosts:
            hosts = [self._good_host] + [h for h in hosts if h != self._good_host]
        for h in hosts:
            url = h.rstrip("/") + path
            resp = self._req(url, headers={"Referer": h.rstrip("/") + "/"})
            if not resp or resp.get("error"):
                continue
            code = resp.get("code") or 0
            if code == 404:
                return ""
            if 200 <= code < 300:
                content = resp.get("content", "") or ""
                if isinstance(content, (bytes, bytearray)):
                    content = content.decode("utf-8", "replace")
                elif not isinstance(content, str):
                    content = str(content)
                if content:
                    self._good_host = h
                    self.host = h
                    return content
        return ""

    def _hosts_ready(self, force=False):
        with self._lock:
            if not force and self._hosts and time.time() - self._hosts_ts < HOST_TTL:
                return list(self._hosts)
            self._hosts = self._discover_hosts()
            self._hosts_ts = time.time()
            return list(self._hosts)

    def _discover_hosts(self):
        hosts = []
        for h in PERMANENT_HOSTS:
            if h and h not in hosts:
                hosts.append(h)
        for tp in TRANSFER_PAGES:
            try:
                txt = self._raw_http(tp + "/", timeout=8) or ""
                pat = r'href="(https://[a-z0-9]+\.(?:' + "|".join(DYNAMIC_BASES) + r'))"'
                for mm in re.finditer(pat, txt):
                    h = mm.group(1).rstrip("/")
                    if h not in hosts:
                        hosts.append(h)
            except Exception:
                pass
        for b in DYNAMIC_BASES:
            h = "https://" + b
            if h not in hosts:
                hosts.append(h)
        for h in HOSTS:
            if h and h not in hosts:
                hosts.append(h)
        return hosts

    def _raw_http(self, url, timeout=8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            opener = self._opener or urllib.request
            with opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:
            return ""

    def _req(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            opts = {"timeout": kw.get("timeout", 15000)}
            for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "cookie"):
                if k in kw and kw[k] is not None:
                    opts[k] = kw[k]
            for _attempt in range(2):
                try:
                    resp = net.req(url, opts)
                    if isinstance(resp, dict):
                        if resp.get("error") and not resp.get("content"):
                            time.sleep(0.3)
                            continue
                        return resp
                    if isinstance(resp, str):
                        return {"code": 200, "content": resp, "headers": {}, "error": None}
                    return {"code": 200, "content": resp, "headers": {}, "error": None}
                except Exception:
                    time.sleep(0.3)
            return {}
        fetch = getattr(self, "fetch", None)
        if fetch is not None and callable(fetch):
            try:
                headers = dict(kw.get("headers") or {})
                headers.setdefault("User-Agent", UA)
                headers.setdefault("Accept", "*/*")
                timeout = (kw.get("timeout") or 15000) / 1000.0
                rsp = fetch(url, headers=headers, timeout=timeout)
                if isinstance(rsp, str):
                    return {"code": 200, "content": rsp, "headers": {}, "error": None}
                if kw.get("buffer") == 3:
                    content = rsp.content
                else:
                    content = rsp.text if hasattr(rsp, "text") else rsp.content
                return {"code": getattr(rsp, "status_code", 200), "content": content,
                        "headers": dict(getattr(rsp, "headers", {}) or {}), "error": None}
            except Exception:
                pass
        try:
            headers = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}
            for k, v in (kw.get("headers") or {}).items():
                headers[k] = v
            req = urllib.request.Request(url, headers=headers)
            opener = self._opener or urllib.request
            with opener.open(req, timeout=15) as resp:
                raw = resp.read()
                if raw.startswith(b"\x1f\x8b"):
                    raw = gzip.decompress(raw)
                return {"code": 200, "content": raw, "headers": {}, "error": None}
        except Exception:
            return {}

    def _get_html(self, url, **kw):
        r = self._req(url, **kw)
        if not r or r.get("error"):
            return ""
        c = r.get("content", b"")
        if isinstance(c, (bytes, bytearray)):
            return c.decode("utf-8", "replace")
        return str(c)

    def _xpath(self, html, expr):
        try:
            from lxml import etree
            if hasattr(html, "xpath"):
                return html.xpath(expr)
            tree = etree.HTML(html)
            return tree.xpath(expr)
        except Exception:
            return []

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": self._pic_url(item.get("pic") or item.get("cover") or item.get("thumb") or ""),
            "vod_remarks": item.get("remarks") or item.get("update_label") or item.get("duration") or "",
        }

    def _pic_url(self, u):
        """封面 URL 统一转换。
        ★ 真机封面坑（2026-11-15）：封面原图在 CloudFront（d3dm9qako275qq.cloudfront.net 上传域），
        用户（国内）能访问站点域（拉列表成功）但可能不通该 CloudFront 存储域 → 封面全白。
        站点提供 /og/img/?p=<path> 代理端点（经站点域回传图片，404 校验存在）→ 封面改走站点域，
        与列表同域，用户已验证可通。非 cloudfront 图直连。"""
        if not u:
            return ""
        u = str(u).strip()
        if "cloudfront.net" in u:
            try:
                from urllib.parse import urlparse
                path = urlparse(u).path
                if path:
                    return self.host + "/og/img/?p=" + quote(path, safe="/")
            except Exception:
                pass
        return u

    def _vod_id(self, site_id):
        return ("%s%s" % (VOD_ID_PREFIX, site_id)) if VOD_ID_PREFIX else str(site_id)

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"},
                             ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    @staticmethod
    def _string_map(value):
        if not isinstance(value, dict):
            return {}
        return {str(k): str(v) for k, v in value.items() if v is not None}

    @staticmethod
    def _int(x, d=0):
        try:
            return int(x)
        except Exception:
            return d
