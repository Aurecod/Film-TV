# -*- coding: utf-8 -*-
# [HoHoJ¹⁸  更新于:2026-12-23]

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import Spider as BaseSpider
    except Exception:
        class BaseSpider(object):
            def getDependence(self):
                return []

            def isVideoFormat(self, url):
                return False

            def manualVideoCheck(self):
                return False

import base64
import gzip
import html as _html
import json
import re
import ssl
import urllib.parse
import urllib.request

NAME = "HoHoJ"
HOSTS = ["https://hohoj.tv"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
PAGE_SIZE = 24
MODEL_PAGE_SIZE = 36

CATS = [
    ("all", "全部"),
    ("censored", "有碼"),
    ("uncensored", "無碼"),
    ("chinese", "中文字幕"),
    ("europe", "歐美"),
    ("folder/model/_", "\U0001F483 女優"),
]

ORDER_VALUES = [
    ("popular", "最熱門"),
    ("latest", "最新"),
    ("views", "最多觀看"),
    ("likes", "最多讚好"),
]
MODEL_ORDER_VALUES = [
    ("popular", "最熱門"),
    ("views", "最多觀看"),
]
TYPE_VALUES = [
    ("all", "全部"),
    ("censored", "有碼"),
    ("chinese", "中文字幕"),
    ("uncensored", "無碼"),
    ("europe", "歐美"),
]


class Spider(BaseSpider):

    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self._ssl_c = None
        self._opener = None

    def getName(self):
        return NAME

    def getDependence(self):
        return []

    def init(self, extend=None):
        try:
            cfg = {}
            if isinstance(extend, dict):
                cfg = extend
            elif extend:
                try:
                    cfg = json.loads(extend)
                except Exception:
                    cfg = {}
            if isinstance(cfg, dict):
                site = str(cfg.get("site") or cfg.get("host") or cfg.get("url") or "").strip().rstrip("/")
                if site:
                    if not site.startswith("http"):
                        site = "https://" + site
                    self.hosts = [site] + [h for h in self.hosts if h != site]
                    self.host = site
        except Exception:
            pass
        return None

    def destroy(self):
        pass

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url or "")))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "不支持此操作"}

    def liveContent(self, url):
        return "[]"

    def homeContent(self, filter):
        classes = [{"type_id": t, "type_name": n} for t, n in CATS]
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        return result

    def homeVideoContent(self):
        try:
            html = self._get(self._abs("/search?type=censored&order=latest"))
            return {"list": self._cards(html) if html else []}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "")
        pg = self._int(pg, 1)
        ext = extend if isinstance(extend, dict) else {}
        try:
            if tid.startswith("tag/") or tid.startswith("actor/"):
                name = urllib.parse.unquote(tid.split("/", 1)[1])
                url = self._abs("/search?text=" + urllib.parse.quote(name, safe=""))
                if pg > 1:
                    url += "&p=%d" % pg
                html = self._get(url)
                return self._page_result(self._cards(html) if html else [], pg, html, PAGE_SIZE)
            if tid.startswith("folder/model/"):
                parts = tid.split("/", 2)
                mid = urllib.parse.unquote(parts[2]) if len(parts) > 2 else ""
                if not mid or mid == "_":
                    sort = self._extend_val(ext, "sort", "popular")
                    url = self._abs("/all_models?order=" + urllib.parse.quote(sort, safe=""))
                    if pg > 1:
                        url += "&p=%d" % pg
                    html = self._get(url)
                    models = self._models(html) if html else []
                    return self._page_result(models, pg, html, MODEL_PAGE_SIZE)
                sort = self._extend_val(ext, "sort", "popular")
                mtype = self._extend_val(ext, "type", "all")
                url = self._abs("/model?id=" + urllib.parse.quote(str(mid), safe="") + "&order=" + urllib.parse.quote(sort, safe=""))
                if mtype != "all":
                    url += "&type=" + urllib.parse.quote(mtype, safe="")
                if pg > 1:
                    url += "&p=%d" % pg
                html = self._get(url)
                return self._page_result(self._cards(html) if html else [], pg, html, PAGE_SIZE)
            url = self._abs("/search?type=" + urllib.parse.quote(tid, safe="") + "&order=" + urllib.parse.quote(self._extend_val(ext, "sort", "popular"), safe=""))
            if pg > 1:
                url += "&p=%d" % pg
            html = self._get(url)
            return self._page_result(self._cards(html) if html else [], pg, html, PAGE_SIZE)
        except Exception:
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        key = str(key or "").strip()
        pg = self._int(pg, 1)
        if not key:
            return {"list": [], "page": 1, "pagecount": 0, "limit": 0, "total": 0}
        try:
            url = self._abs("/search?text=" + urllib.parse.quote(key, safe=""))
            if pg > 1:
                url += "&p=%d" % pg
            html = self._get(url)
            return self._page_result(self._cards(html) if html else [], pg, html, PAGE_SIZE)
        except Exception:
            return {"list": [], "page": pg, "pagecount": 0, "limit": 0, "total": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        out = []
        for vid in ids:
            out.append(self._detail(str(vid)))
        return {"list": out}

    def playerContent(self, flag, ids, vipFlags):
        try:
            pid = str(ids or "")
            if not pid:
                return {"parse": 0, "jx": 0, "url": "", "header": {}}
            url = pid if pid.startswith("http") else self._abs(pid)
            html = self._get(url)
            src = ""
            if html:
                m = re.search(r'videoSrc\s*=\s*"([^"]+)"', html)
                if m:
                    src = m.group(1)
                else:
                    m = re.search(r'<media-video[^>]+src="([^"]+)"', html)
                    if m:
                        src = m.group(1)
                    else:
                        m = re.search(r'https?://[^"\'\s]+\.m3u8[^"\'\s]*', html)
                        if m:
                            src = m.group(0)
            if not src:
                return {"parse": 0, "jx": 0, "url": "", "header": {}, "msg": "無法獲取播放地址"}
            return {
                "parse": 0,
                "jx": 0,
                "url": src,
                "header": {"User-Agent": UA, "Referer": self.host + "/"},
            }
        except Exception:
            return {"parse": 0, "jx": 0, "url": "", "header": {}}

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _filters(self, classes):
        result = {}
        for c in classes:
            tid = c["type_id"]
            if tid == "folder/model/_":
                result[tid] = [self._f_sort(MODEL_ORDER_VALUES)]
            elif tid.startswith("folder/model/"):
                result[tid] = [self._f_sort(ORDER_VALUES)]
            else:
                result[tid] = [self._f_sort(ORDER_VALUES)]
        return result

    def _f_sort(self, values, init="popular"):
        return {"key": "sort", "name": "排序", "init": init, "value": [{"n": n, "v": v} for v, n in values]}

    def _abs(self, path):
        if not path:
            return ""
        path = str(path)
        if path.startswith("http"):
            return path
        return self.host + (path if path.startswith("/") else "/" + path)

    def _int(self, v, d):
        try:
            n = int(str(v))
            return n if n > 0 else d
        except Exception:
            return d

    def _extend_val(self, ext, key, default):
        v = ext.get(key)
        if v in (None, "", "all", "0"):
            return default
        return str(v)

    def _headers(self, accept=None):
        return {
            "User-Agent": UA,
            "Accept": accept or "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            "Referer": self.host + "/",
        }

    def _get_ssl(self):
        if self._ssl_c is None:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self._ssl_c = ctx
        return self._ssl_c

    def _open(self):
        if self._opener is None:
            self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=self._get_ssl()))
        return self._opener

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

    def _req_once(self, url, timeout=15000):
        headers = self._headers()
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
            with self._open().open(req, timeout=max(5, timeout // 1000)) as f:
                raw = f.read()
                if (f.headers.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", "ignore")
        except Exception:
            return ""

    def _get(self, url, tries=2):
        txt = ""
        for _ in range(tries):
            txt = self._req_once(url)
            if txt:
                return txt
        return txt

    def _fetch_bytes(self, url, timeout=15000):
        headers = self._headers(accept="image/avif,image/webp,image/*,*/*;q=0.8")
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                r = net.req(url, {"headers": headers, "timeout": timeout, "buffer": 3})
                if isinstance(r, dict) and not r.get("error") and 200 <= (r.get("code") or 0) < 300:
                    c = r.get("content", b"")
                    if isinstance(c, str):
                        return c.encode("utf-8", "ignore")
                    return c or b""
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
                return c or b""
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, headers=headers)
            with self._open().open(req, timeout=max(5, timeout // 1000)) as f:
                return f.read()
        except Exception:
            return b""

    def _clean(self, s):
        if not s:
            return ""
        s = re.sub(r"<[^>]+>", " ", str(s))
        s = _html.unescape(s)
        return re.sub(r"\s+", " ", s).strip()

    def _dedupe_tail(self, text):
        core = re.sub(r"\s+", " ", str(text or "")).strip()
        mm = re.search(r"(\S+)\s+\1(\s+\1)*$", core)
        if mm:
            core = (core[:mm.start(1)] + mm.group(1)).strip()
        return core

    def _cards(self, html):
        items = []
        seen = set()
        if not html:
            return items
        for block in re.finditer(r'<div class="video-item">.*?</a>\s*</div>', html, re.S):
            b = block.group(0)
            m = re.search(r'<a href="(/video\?id=\d+)"', b)
            if not m:
                continue
            vid = m.group(1).split("id=")[-1].strip()
            if not vid.isdigit() or vid in seen:
                continue
            tm = re.search(r'class="video-item-title">(.*?)</div>', b, re.S)
            name = self._clean(tm.group(1)) if tm else ""
            if not name:
                continue
            seen.add(vid)
            pm = re.search(r'<img[^>]+src="([^"]+)"', b)
            pic = self._pic(pm.group(1)) if pm else ""
            rm = re.search(r'class="video-item-badge[^"]*">([^<]+)<', b)
            remarks = self._clean(rm.group(1)) if rm else ""
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    def _models(self, html):
        items = []
        seen = set()
        if not html:
            return items
        for block in re.finditer(r'<a class="hh-person model" href="/model\?id=\d+[^"]*">.*?</a>', html, re.S):
            b = block.group(0)
            m = re.search(r'href="/model\?id=(\d+)', b)
            nm = re.search(r'class="model-name">([^<]+)<', b)
            name = self._clean(nm.group(1)) if nm else ""
            if not m or not name or name in seen:
                continue
            seen.add(name)
            pm = re.search(r'<img[^>]+src="([^"]+)"', b)
            pic = ""
            if pm:
                src = pm.group(1)
                if "no_image" not in src and "woman.jpg" not in src:
                    pic = self._pic(src)
            items.append({
                "vod_id": "folder/model/" + urllib.parse.quote(m.group(1), safe=""),
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "",
                "vod_tag": "folder",
            })
        return items

    def _pagecount(self, html, pg, count):
        if html:
            m = re.search(r"<b>\d+</b>\s*/\s*(\d+)", html)
            if m:
                try:
                    return max(1, int(m.group(1)))
                except Exception:
                    pass
        return pg + 1 if count > 0 else max(1, pg)

    def _page_result(self, items, pg, html, limit):
        pc = self._pagecount(html, pg, len(items))
        return {
            "list": items,
            "page": pg,
            "pagecount": pc,
            "limit": limit,
            "total": min(999999, pc * limit),
        }

    def _pic(self, url):
        url = str(url or "").strip()
        if not url:
            return ""
        if not url.startswith("http"):
            url = self._abs(url)
        if "ggjav.com" in url:
            return self._proxy_img(url)
        return url

    def _proxy_img(self, url):
        if not url:
            return ""
        enc = urllib.parse.quote(base64.b64encode(url.encode("utf-8")).decode("utf-8"), safe="")
        return self._proxy_url({"type": "img", "url": enc})

    def _proxy_url(self, params):
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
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
        url = urllib.parse.unquote(str(params.get("url", ""))).strip()
        try:
            url = base64.b64decode(url).decode("utf-8")
        except Exception:
            pass
        if not url:
            return [404, "text/plain", ""]
        raw = self._fetch_bytes(url)
        mime = self._detect_img(raw)
        if mime:
            return [200, mime, self._img_stream(raw), {}]
        return [404, "text/plain", ""]

    def _detect_img(self, data):
        if not data or len(data) < 4:
            return ""
        if data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WEBP":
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

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = kind + "/" + urllib.parse.quote(str(name), safe="")
        payload = json.dumps({"id": ident, "name": str(name), "type_flag": "0"}, ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _detail(self, vid):
        vid = str(vid or "")
        html = self._get(self._abs("/video?id=" + urllib.parse.quote(vid, safe="")))
        if not html:
            return {"vod_id": vid, "vod_name": vid}
        name = ""
        m = re.search(r'<h1 class="hh-watch__title">(.*?)</h1>', html, re.S)
        if m:
            name = self._dedupe_tail(self._clean(m.group(1)))
        if not name:
            m = re.search(r"<title>(.*?)</title>", html, re.S)
            if m:
                name = re.split(r"\s*(?:HoHoJ|打J好幫手)", self._dedupe_tail(self._clean(m.group(1))))[0].strip()
        pic = ""
        pm = re.search(r'property="og:image"\s+content="([^"]+)"', html)
        if pm:
            pic = self._pic(pm.group(1))
        date = ""
        dm = re.search(r'fa-calendar[^>]*></i>\s*([0-9]{4}-[0-9]{2}-[0-9]{2})', html)
        if dm:
            date = dm.group(1)
        views = ""
        vm = re.search(r'fa-eye[^>]*></i>\s*([0-9][0-9.,]*[kKmM]?)', html)
        if vm:
            views = vm.group(1)
        actors = []
        for am in re.finditer(r'<a class="model" href="/model\?id=\d+[^"]*">.*?class="model-name">([^<]+)<', html, re.S):
            a = self._clean(am.group(1))
            if a and a not in actors:
                actors.append(a)
        tags = []
        chips = re.search(r'<div class="hh-watch__block hh-chips">(.*?)(?:<div class="previews-col"|</div>\s*</div>)', html, re.S)
        chips_html = chips.group(1) if chips else ""
        for cm in re.finditer(r'<a class="hh-chip" href="([^"]*)"[^>]*>(.*?)</a>', chips_html, re.S):
            href = cm.group(1)
            if "ctg?" not in href:
                continue
            t = self._clean(re.sub(r"<span[^>]*>#</span>", "", cm.group(2)))
            t = t.lstrip("#").strip()
            if t and t not in tags:
                tags.append(t)
        parts = []
        if actors:
            parts.append("女優：" + "、".join(actors))
        if tags:
            parts.append("標籤：" + "、".join(tags))
        if date:
            parts.append("發行：" + date)
        if views:
            parts.append("觀看：" + views)
        content = "\n".join(parts).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        year = date[:4] if date[:4].isdigit() else ""
        return {
            "vod_id": vid,
            "vod_name": name or vid,
            "vod_pic": pic,
            "type_name": "、".join(tags),
            "vod_year": year,
            "vod_area": "",
            "vod_remarks": date,
            "vod_actor": "、".join(self._clickable("actor", a) for a in actors),
            "vod_content": content,
            "vod_play_from": "正片",
            "vod_play_url": "全集$embed?id=" + vid,
        }
