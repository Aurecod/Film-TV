# -*- coding: utf-8 -*-
# [91成人短剧¹⁸  更新于:2026-12-16 18:45]
import base64
from Crypto.Cipher import AES
import html
import json
import re
import ssl
import threading
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def __init__(self):
            pass

NAME = "91成人短剧"
HOSTS = ["https://91crdjai.com"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 300
CDN_AUTH = "4aae16c3b20ec822f87518504478bb35"

CLASSES = [
    ("成人短剧", "/duanju/"),
    ("成人漫剧", "/manju/"),
    ("真人剧", "/zhenrenju/"),
    ("成人视频", "/shipin/"),
]

TAGS = [
    ("霸总", "bazong"), ("反差", "fancha"), ("交娇", "diaojiao"), ("斗诗", "doushi"),
    ("禁忌", "jinji"), ("母子", "muzi"), ("现代", "xiandai"), ("伦理", "lunli"),
    ("顺女", "shunv"), ("反转", "fanzhuan"), ("校园", "xiaoyuan"), ("悬疑", "xuanyi"),
    ("古装", "guzhuang"), ("逆喜", "nixi"), ("猎艳", "lieyan"), ("职场", "zhichang"),
]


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
            self._opener = urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ctx))
        except Exception:
            self._opener = None
        self.options = {}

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
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "91成人短剧"}

    def homeContent(self, filter):
        classes = [{"type_id": str(i), "type_name": n} for i, (n, _) in enumerate(CLASSES)]
        result = {"class": classes}
        if filter:
            result["filters"] = {str(i): [{"key": "tag", "name": "标签", "init": "", "value": [
                {"n": tn, "v": tv} for tn, tv in TAGS]}] for i, _ in enumerate(CLASSES)}
        result["list"] = [self._vod(it) for it in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = self._int(tid, 0)
        if tid < 0 or tid >= len(CLASSES):
            tid = 0
        extend = extend if isinstance(extend, dict) else {}
        tag = self._extend_val(extend, "tag", "")
        if tag:
            url = "/biaoqian/%s/page/%d/" % (urllib.parse.quote(tag), pg)
        else:
            base = CLASSES[tid][1]
            url = base if pg == 1 else base + "page/%d/" % pg
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        raw = self._cards(html)
        m = re.search(r"共\s*(\d+)\s*部", html)
        total = int(m.group(1)) if m else 0
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE if total else (pg if len(raw) < PAGE_SIZE else 9999)
        return {
            "list": [self._vod(it) for it in raw],
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total if total else 999999,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(video_id)) for video_id in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for response in responses for item in (response.get("list") or [])]
        return merged

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        pg = self._int(pg, 1)
        if not key:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        url = "/search/%s/" % urllib.parse.quote(key) if pg == 1 else "/search/%s/page/%d/" % (urllib.parse.quote(key), pg)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        raw = self._cards(html)
        return {
            "list": [self._vod(it) for it in raw],
            "page": pg,
            "pagecount": pg if len(raw) < PAGE_SIZE else 9999,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "msg": "未获取到播放地址"}
        m = re.search(r"/(?:shipin|duanju|manju|zhenrenju)/(\d+)-[^/]+/(\d+)/?", url)
        if not m:
            m = re.search(r"/(?:shipin|duanju|manju|zhenrenju)/(\d+)-[^/]+/?$", url)
            if not m:
                return {"parse": 0, "msg": "无法解析剧集 ID"}
            drama_id = m.group(1)
            ep = "1"
        else:
            drama_id, ep = m.group(1), m.group(2)
        m3u8 = self._fetch_m3u8(drama_id, ep)
        if not m3u8:
            return {"parse": 0, "msg": "未获取到播放地址"}
        header = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "x-cdn-auth": CDN_AUTH,
        }
        return {"parse": 0, "jx": 0, "url": m3u8, "header": header}

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _proxy_url(self, params):
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        if params.get("type") == "img":
            try:
                from com.github.catvod import Proxy as _CP
                base = str(_CP.getUrl(True))
                if not base.endswith("/proxy"):
                    base = base.rstrip("/") + "/proxy"
                sk = urllib.parse.quote(str(getattr(self, "siteKey", "")), safe="")
                qs = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
                return base + "?do=py&siteKey=" + sk + "&" + qs
            except Exception:
                pass
        qs = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

    def _do_proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        if params.get("type") != "img":
            return [404, "text/plain", ""]
        url = urllib.parse.unquote(params.get("url", "")).strip()
        if not url:
            return [404, "text/plain", ""]
        try:
            url = base64.b64decode(url).decode("utf-8")
        except Exception:
            pass
        raw = self._fetch_bytes(url)
        if not raw:
            return [404, "text/plain", ""]
        mime = self._detect_img(raw)
        if mime:
            return [200, mime, self._img_stream(raw), {}]
        dec = self._decrypt_img(raw)
        if dec:
            mime = self._detect_img(dec)
            if mime:
                return [200, mime, self._img_stream(dec), {}]
        return [404, "text/plain", "Image not recognized"]

    IMG_AES_KEY = b"f5d965df75336270"
    IMG_AES_IV = b"97b60394abc2fbe1"

    def _decrypt_img(self, data):
        if not data or len(data) < 16:
            return None
        try:
            cipher = AES.new(self.IMG_AES_KEY, AES.MODE_CBC, iv=self.IMG_AES_IV)
            dec = cipher.decrypt(data)
            if dec[:3] == b"\xff\xd8\xff" or dec[:4] == b"\x89PNG" or dec[:4] == b"RIFF" or dec[:3] in (b"GIF8", b"\x47\x49\x46"):
                return dec
            return None
        except Exception:
            return None

    def _fetch_bytes(self, url, timeout=15000):
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "image/avif,image/webp,image/*,*/*;q=0.8",
        }
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                r = net.req(url, {"headers": headers, "timeout": timeout, "buffer": 3})
                if isinstance(r, dict) and not r.get("error") and 200 <= (r.get("code") or 0) < 300:
                    c = r.get("content", b"")
                    if isinstance(c, str):
                        return c.encode("utf-8", "ignore")
                    return c
                elif isinstance(r, (bytes, bytearray)):
                    return bytes(r)
            except Exception:
                pass
        fetch = getattr(self, "fetch", None)
        if callable(fetch):
            try:
                rsp = fetch(url, headers=headers, timeout=max(5, timeout // 1000))
                c = getattr(rsp, "content", b"")
                if isinstance(c, str):
                    return c.encode("utf-8", "ignore")
                return c
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, headers=headers)
            with self._opener.open(req, timeout=max(5, timeout // 1000)) as f:
                return f.read()
        except Exception:
            return b""

    def _detect_img(self, data):
        if not data or len(data) < 4:
            return ""
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:3] in (b"GIF8", b"\x47\x49\x46"):
            return "image/gif"
        return ""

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

    def _proxy_img(self, url):
        if not url:
            return ""
        enc = urllib.parse.quote(base64.b64encode(url.encode("utf-8")).decode("utf-8"), safe="")
        return self._proxy_url({"type": "img", "url": enc})

    def _detail(self, path):
        path = urllib.parse.unquote(path or "")
        if not path.startswith("/"):
            path = "/" + path
        path = re.sub(r"/+", "/", path)
        if not path.endswith("/"):
            path += "/"
        html = self._get(path)
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        data = self._parse_page_json(html)
        has_json = bool(data and data.get("title"))
        if has_json:
            title = data.get("title") or ""
            desc = data.get("description") or ""
            poster = data.get("poster") or ""
            drama_id = str(data.get("id") or "")
            tags = []
            tracking = data.get("tracking") or {}
            tname = tracking.get("drama_tag_name") or ""
            if tname:
                tags = [t.strip() for t in re.split(r"[,，]", tname) if t.strip()]
            eps = data.get("eps") or []
        else:
            t = re.search(r"<title>(.*?)</title>", html, re.S)
            title = self._clean(t.group(1)) if t else ""
            title = re.sub(r"\s*-.*$", "", title).strip()
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
            if h1 and not title:
                title = self._clean(h1.group(1))
            m = re.search(r'<meta[^>]+name="description"[^>]*content="([^"]*)"', html, re.I)
            desc = self._clean(m.group(1)) if m else ""
            m = re.search(r'<meta[^>]+property="og:image"[^>]*content="([^"]+)"', html, re.I)
            poster = m.group(1) if m else ""
            drama_id = str(data.get("id") or "")
            tags = []
            eps = []
        lines = []
        base = path.rstrip("/")
        if eps:
            for ep in eps:
                n = ep.get("n") or 1
                t = ep.get("title") or ("第%d集" % n)
                lines.append("%s$%s%s/%d/" % (self._safe_label(t), self.host, base, n))
        else:
            eps_links = re.findall(r'href="(%s/\d+/)"' % re.escape(base), html)
            ns = sorted(set(int(re.search(r"/(\d+)/$", l).group(1)) for l in eps_links if re.search(r"/(\d+)/$", l)))
            if ns:
                for n in ns:
                    lines.append("第%d集$%s%s/%d/" % (n, self.host, base, n))
            else:
                lines.append("正片$%s%s/" % (self.host, base))
        play_url = "#".join(lines)
        vod = {
            "vod_id": drama_id,
            "vod_name": title,
            "vod_pic": self._proxy_img(poster),
            "type_name": "/".join(tags),
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": "",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": desc,
            "vod_play_from": "正片",
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _parse_page_json(self, html):
        m = re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            return {}
        try:
            return json.loads(m.group(1))
        except Exception:
            return {}

    def _fetch_m3u8(self, drama_id, ep):
        ck = "__play__%s_%s" % (drama_id, ep)
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < 60:
                return hit
        url = self.host + "/api/videos/%s/episodes/%s/playback" % (drama_id, ep)
        headers = {
            "User-Agent": UA,
            "Accept": "application/json",
            "Origin": self.host,
            "Referer": self.host + "/",
            "x-cdn-auth": CDN_AUTH,
            "Content-Type": "application/json",
        }
        m3u8 = ""
        net = getattr(self, "net", None)
        txt = None
        if net is not None and hasattr(net, "req"):
            try:
                r = net.req(url, {"method": "POST", "postType": "json", "data": {},
                                  "headers": headers, "timeout": 15000, "buffer": 3})
                if isinstance(r, dict) and not r.get("error") and 200 <= (r.get("code") or 0) < 300:
                    txt = r.get("content", "")
                elif isinstance(r, str):
                    txt = r
            except Exception:
                txt = None
        if txt is None:
            fetch = getattr(self, "fetch", None)
            if callable(fetch):
                try:
                    rsp = fetch(url, headers=headers, timeout=15, data=b"{}", method="POST")
                    txt = rsp.content if hasattr(rsp, "content") else rsp.text
                except Exception:
                    txt = None
        if txt is None:
            try:
                req = urllib.request.Request(url, data=b"{}", headers=headers, method="POST")
                with self._opener.open(req, timeout=15) as f:
                    txt = f.read().decode("utf-8", "ignore")
            except Exception:
                txt = ""
        if txt:
            try:
                d = json.loads(txt)
                streams = (d.get("data") or {}).get("streams") or {}
                m3u8 = streams.get("main") or ""
                if m3u8:
                    m3u8 = m3u8.replace("\\u0026", "&")
            except Exception:
                m3u8 = ""
        with self._lock:
            self._cache[ck] = m3u8
            self._cache_time[ck] = time.time()
        return m3u8

    def _home_items(self):
        ck = "__home"
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        html = self._get("/")
        items = []
        if html:
            for m in re.finditer(r'<article[^>]*class="sh-slide"[^>]*>(.*?)</article>', html, re.S):
                inner = m.group(1)
                href = re.search(r'href="(/(?:shipin|duanju|manju|zhenrenju)/[^"]+)"', inner)
                if not href:
                    continue
                vid = href.group(1)
                name = ""
                nm = re.search(r'<h3\s+class="sh-title"[^>]*>(.*?)</h3>', inner, re.S)
                if nm:
                    name = self._clean(re.sub(r"<[^>]+>", " ", nm.group(1)))
                if not name:
                    continue
                pm = re.search(r'<img[^>]*class="sh-poster"[^>]*data-src="([^"]+)"', inner) or \
                     re.search(r'<img[^>]*class="sh-bg"[^>]*data-src="([^"]+)"', inner)
                pic = pm.group(1) if pm else ""
                rm = re.search(r'★([\d.]+)', inner)
                remarks = ("★" + rm.group(1)) if rm else ""
                items.append({"id": vid, "name": name, "pic": pic, "remarks": remarks, "type_name": ""})
            for m in re.finditer(r'<a\s+class="card"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
                vid = m.group(1)
                if not vid.startswith("/") or "/duanju/" not in vid and "/manju/" not in vid and "/zhenrenju/" not in vid and "/shipin/" not in vid:
                    continue
                if vid in [it["id"] for it in items]:
                    continue
                inner = m.group(2)
                name = ""
                nm = re.search(r'<h3[^>]*>(.*?)</h3>', inner, re.S)
                if nm:
                    name = self._clean(re.sub(r"<[^>]+>", " ", nm.group(1)))
                if not name:
                    nm = re.search(r'data-track-item-name="([^"]+)"', inner)
                    if nm:
                        name = self._clean(nm.group(1))
                if not name:
                    name = vid.rstrip("/").split("/")[-1]
                pm = re.search(r'<img[^>]*class="p-img"[^>]*data-src="([^"]+)"', inner)
                pic = pm.group(1) if pm else ""
                rm = re.search(r'<span\s+class="eps-flag"[^>]*>(.*?)</span>', inner, re.S)
                if rm:
                    remarks = self._clean(re.sub(r"<[^>]+>", "", rm.group(1)))
                else:
                    bm = re.search(r'<span\s+class="badge[^"]*"[^>]*>(.*?)</span>', inner, re.S)
                    remarks = self._clean(re.sub(r"<[^>]+>", "", bm.group(1))) if bm else ""
                    if not remarks:
                        xm = re.search(r"★([\d.]+)", inner)
                        remarks = ("★" + xm.group(1)) if xm else ""
                items.append({"id": vid, "name": name, "pic": pic, "remarks": remarks, "type_name": ""})
        seen = set()
        out = []
        for it in items:
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            out.append(it)
        with self._lock:
            self._cache[ck] = out
            self._cache_time[ck] = time.time()
        return out

    def _cards(self, html):
        items = []
        seen = set()
        for m in re.finditer(r'<a\s+class="card"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
            vid = m.group(1)
            if not vid.startswith("/") or "/duanju/" not in vid and "/manju/" not in vid and "/zhenrenju/" not in vid and "/shipin/" not in vid:
                continue
            if vid in seen:
                continue
            inner = m.group(2)
            name = ""
            nm = re.search(r'<h3[^>]*>(.*?)</h3>', inner, re.S)
            if nm:
                name = self._clean(re.sub(r"<[^>]+>", " ", nm.group(1)))
            if not name:
                nm = re.search(r'data-track-item-name="([^"]+)"', inner)
                if nm:
                    name = self._clean(nm.group(1))
            if not name:
                name = vid.rstrip("/").split("/")[-1]
            pm = re.search(r'<img[^>]*class="p-img"[^>]*data-src="([^"]+)"', inner)
            pic = pm.group(1) if pm else ""
            rm = re.search(r'<span\s+class="eps-flag"[^>]*>(.*?)</span>', inner, re.S)
            if rm:
                remarks = self._clean(re.sub(r"<[^>]+>", "", rm.group(1)))
            else:
                bm = re.search(r'<span\s+class="badge[^"]*"[^>]*>(.*?)</span>', inner, re.S)
                remarks = self._clean(re.sub(r"<[^>]+>", "", bm.group(1))) if bm else ""
                if not remarks:
                    xm = re.search(r"★([\d.]+)", inner)
                    remarks = ("★" + xm.group(1)) if xm else ""
            seen.add(vid)
            items.append({
                "id": vid,
                "name": name,
                "pic": pic,
                "remarks": remarks,
                "type_name": "",
            })
        return items

    def _get(self, path, timeout=15000):
        if str(path).startswith("http"):
            return self._req_once(path, timeout)
        ck = path
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        p = path if path.startswith("/") else "/" + path
        for h in self.hosts:
            txt = self._req_once(h + p, timeout)
            if txt:
                with self._lock:
                    self._cache[ck] = txt
                    self._cache_time[ck] = time.time()
                return txt
        return ""

    def _req_once(self, url, timeout=15000):
        headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                r = net.req(url, {"headers": headers, "timeout": timeout, "buffer": 3})
                txt, code = self._extract(r)
                if txt and 200 <= code < 400:
                    return txt
            except Exception:
                pass
        fetch = getattr(self, "fetch", None)
        if callable(fetch):
            try:
                rsp = fetch(url, headers=headers, timeout=max(5, timeout // 1000))
                txt, code = self._extract(rsp)
                if txt and 200 <= code < 400:
                    return txt
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, headers=headers)
            with self._opener.open(req, timeout=max(5, timeout // 1000)) as f:
                return f.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _extract(self, r):
        if r is None:
            return "", 0
        if isinstance(r, dict):
            if r.get("error"):
                return "", 0
            code = r.get("code") or 0
            c = r.get("content", "")
        elif isinstance(r, str):
            code, c = 200, r
        elif isinstance(r, (bytes, bytearray)):
            code, c = 200, bytes(r)
        else:
            try:
                code = int(getattr(r, "status_code", 0) or 0)
                c = getattr(r, "content", b"") or b""
            except Exception:
                return "", 0
        if isinstance(c, (bytes, bytearray)):
            c = c.decode("utf-8", "ignore")
        return str(c or ""), int(code or 0)

    def _abs(self, path):
        if not path:
            return ""
        path = str(path)
        if path.startswith("http"):
            return path
        return self.host + (path if path.startswith("/") else "/" + path)

    def _vod(self, it):
        it = it or {}
        return {
            "vod_id": str(it.get("id") or ""),
            "vod_name": it.get("name") or it.get("id") or "",
            "vod_pic": self._proxy_img(it.get("pic", "")),
            "type_name": it.get("type_name") or "",
            "vod_remarks": it.get("remarks") or "",
        }

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d

    def _extend_val(self, extend, key, default=""):
        v = extend.get(key) if isinstance(extend, dict) else None
        if v is None:
            return default
        v = str(v).strip()
        if v in ("", "all", default):
            return default
        return v

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        t = html.unescape(str(text))
        t = re.sub(r"\s+", " ", t).strip()
        return t

    @staticmethod
    def _safe_label(text):
        return str(text or "").replace("$", "＄").replace("#", "＃")
