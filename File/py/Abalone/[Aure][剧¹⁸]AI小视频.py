# -*- coding: utf-8 -*-
# [AI小视频¹⁸  更新于:2026-11-11]
import base64
import json
import re
import threading
import time
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "AI小视频"
HOSTS = ["https://aicjjc.cc"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 120

CATS = [
    ("AIchengrenduanju", "AI成人短剧"),
    ("AIchengrenmanju", "AI成人漫剧"),
    ("AIhuanlian", "AI换脸"),
    ("AImogai", "AI魔改"),
]

PLAYER_REFERER = HOSTS[0] + "/static/player/huangguo.html"
HG_HEADERS = {
    "User-Agent": UA,
    "X-Requested-With": "XMLHttpRequest",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}

class Spider(BaseSpider):

    def __init__(self):
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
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
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "不支持此操作"}

    def homeContent(self, filter):
        classes = []
        for cid, cname in CATS:
            classes.append({"type_id": cid, "type_name": cname})
        result = {"class": classes}
        result["list"] = [self._vod(x) for x in self._fetch_home()]
        return result

    def homeVideoContent(self):
        return {"list": [self._vod(x) for x in self._fetch_home()]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("tag/"):
            name = unquote(tid.replace("tag/", "", 1))
            items = self._fetch_search(name, pg)
            return {
                "list": [self._vod(x) for x in items],
                "page": pg,
                "pagecount": pg if len(items) < PAGE_SIZE else 9999,
                "limit": PAGE_SIZE,
                "total": 999999,
            }
        items = self._fetch_list(tid, pg, extend)
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pg if len(items) < PAGE_SIZE else 9999,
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
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pg if len(items) < PAGE_SIZE else 9999,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        url = self._fetch_play(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        # Extract media_id and ep from play_id for Referer
        play_id = str(id or "")
        media_id = ""
        ep = "1"
        m = re.search(r"/play/(\d+)-(\d+)-(\d+)", play_id)
        if m:
            media_id = m.group(1)
            ep = m.group(3)
        elif play_id.startswith("/play/"):
            m = re.search(r"/play/(\d+)-(\d+)-(\d+)", play_id)
            if m:
                media_id = m.group(1)
                ep = m.group(3)
        referer = ""
        if media_id:
            referer = PLAYER_REFERER + "?url=%s%%7C%s" % (media_id, ep)
        proxy = self._proxy_url({"type": "hls", "url": self._e64(url), "referer": referer})
        if proxy:
            return {"parse": 0, "jx": 0, "url": proxy, "header": {"User-Agent": UA, "Referer": referer}}
        return {"parse": 0, "jx": 0, "url": url, "header": {"User-Agent": UA, "Referer": referer}}

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                params = {}
        params = params or {}
        ptype = params.get("type")
        referer = params.get("referer", "")
        if ptype == "hls":
            return self._proxy_hls(params.get("url", ""), referer)
        if ptype == "seg":
            return self._proxy_seg(params.get("url", ""), referer)
        return [404, "text/plain", ""]

    localProxy = proxy

    def _proxy_hls(self, enc, referer=""):
        url = self._d64(enc)
        if not url:
            return [404, "text/plain", ""]
        hdrs = {"User-Agent": UA}
        if referer:
            hdrs["Referer"] = referer
        text = self._get_html(url, cookie=True, headers=hdrs)
        if not text:
            return [404, "text/plain", ""]
        host = self._origin(url)

        def _rewrite(m):
            rel = m.group(0)
            absu = host + rel
            # Pass referer to segment proxy
            return self._proxy_url({"type": "seg", "url": self._e64(absu), "referer": referer})

        # Rewrite both m3u8 (ac=media) and segment/key (ac=seg) URLs
        text = re.sub(r"/huangguo\.php\?ac=(?:media|seg)&t=[A-Za-z0-9_\-]+", _rewrite, text)
        body = text.encode("utf-8", "replace")
        return [200, "application/vnd.apple.mpegurl", self._img_stream(body), {}]

    def _proxy_seg(self, enc, referer=""):
        url = self._d64(enc)
        if not url:
            return [404, "text/plain", ""]
        hdrs = {"User-Agent": UA}
        if referer:
            hdrs["Referer"] = referer
        data = self._get_bytes(url, cookie=True, headers=hdrs)
        if not data:
            return [404, "text/plain", ""]
        return [200, "application/octet-stream", self._img_stream(data), {}]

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

    def _proxy_url(self, params):
        if hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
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
        base = gp(True)
        if isinstance(params, dict) and params:
            qs = "&".join("%s=%s" % (k, quote(str(v))) for k, v in params.items())
            return base + ("&" + qs if qs else "")
        return base

    def _fetch_home(self):
        html = self._get_html(self.host + "/home/", headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _fetch_list(self, tid, pg, extend):
        tid = str(tid or "")
        if pg <= 1:
            url = "%s/aidj/%s/" % (self.host, tid)
        else:
            url = "%s/aidj/%s/page/%d/" % (self.host, tid, pg)
        html = self._get_html(url, headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _fetch_search(self, keyword, pg):
        if not keyword:
            return []
        kw = quote(keyword, safe="")
        if pg <= 1:
            url = "%s/search/-------------/?wd=%s" % (self.host, kw)
        else:
            url = "%s/search/-------------/page/%d/?wd=%s" % (self.host, pg, kw)
        html = self._get_html(url, headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _detail(self, vid):
        vid = str(vid or "").replace(".html", "")
        if not vid:
            return {"list": [], "msg": "未找到此影片"}
        url = "%s/detail/%s/" % (self.host, vid)
        html = self._get_html(url, headers={"User-Agent": UA})
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        name = ""
        m = re.search(r"<h1[^>]*class=\"detail-title\"[^>]*>(.*?)</h1>", html, re.S)
        if m:
            name = self._strip_tags(m.group(1)).strip()
        if not name:
            m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
            if m:
                name = self._strip_tags(m.group(1)).strip()
        pic = ""
        m = re.search(r'class="detail-poster"[^>]*src="([^"]+)"', html, re.S)
        if m:
            pic = m.group(1).strip()
        if not pic:
            m = re.search(r'class="detail-cover"[^>]*>\s*<img[^>]*src="([^"]+)"', html, re.S)
            if m:
                pic = m.group(1).strip()
        description = ""
        m = re.search(r'<div[^>]*class="detail-desc"[^>]*>(.*?)</div>', html, re.S)
        if m:
            description = self._strip_tags(m.group(1)).strip()
        year = ""
        remarks = ""
        m = re.search(r'<div[^>]*class="detail-meta"[^>]*>(.*?)</div>', html, re.S)
        if m:
            meta = m.group(1)
            ym = re.search(r"<span>(\d{4})</span>", meta)
            if ym:
                year = ym.group(1).strip()
            rm = re.search(r"更新至\s*(\d+)集", meta)
            if rm:
                remarks = "更新至%s集" % rm.group(1).strip()
        eps = self._fetch_episodes(vid)
        lines = []
        for ep in eps:
            lines.append("%s$%s" % (self._safe_label(ep.get("name") or ""), ep.get("url") or ""))
        play_url = "#".join([l for l in lines if l.endswith("$") is False and l.split("$", 1)[1]])
        play_from = "正片" if play_url else ""
        vod = {
            "vod_id": str(vid),
            "vod_name": name or vid,
            "vod_pic": self._fix_url(pic),
            "type_name": "",
            "vod_year": year,
            "vod_area": "",
            "vod_remarks": remarks,
            "vod_director": "",
            "vod_actor": "",
            "vod_content": description,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _fetch_episodes(self, vid):
        eps = []
        url = "%s/play/%s-1-1/" % (self.host, vid)
        html = self._get_html(url, headers={"User-Agent": UA})
        if not html:
            return eps
        seen = set()
        for m in re.finditer(r'<a[^>]*class="episode[^"]*"[^>]*href="(/play/[^"]+)"[^>]*>(.*?)</a>', html, re.S):
            href = m.group(1).strip()
            title = self._strip_tags(m.group(2)).strip()
            if href and title and href not in seen:
                seen.add(href)
                eps.append({"name": title, "url": href})
        if not eps:
            m = re.search(r'href="(/play/[^"]+)"[^>]*>\s*立即播放', html)
            if m:
                eps.append({"name": "第1集", "url": m.group(1).strip()})
        return eps

    def _fetch_play(self, play_id):
        play_id = str(play_id or "").strip()
        if not play_id.startswith("/play/"):
            m = re.search(r"/play/([^/]+)/", play_id)
            if m:
                play_id = m.group(0)
            else:
                return ""
        if not play_id.startswith("http"):
            play_id = self._fix_url(play_id)
        html = self._get_html(play_id, headers={"User-Agent": UA})
        if not html:
            return ""
        pd = self._extract_json(html, r"var\s+player_data\s*=\s*(\{.*?\})\s*</script>")
        if not pd:
            return ""
        media_url = pd.get("url") or ""
        m = re.match(r"^(\d+)\|(\d+)$", str(media_url).strip())
        if not m:
            if str(media_url).startswith("http"):
                return self._fix_url(media_url)
            return ""
        media_id = m.group(1)
        ep = m.group(2)
        ref = PLAYER_REFERER + "?url=%s%%7C%s" % (media_id, ep)
        self._get_html(self.host + "/static/player/huangguo.html?url=%s%%7C%s" % (media_id, ep),
                       cookie=True, headers={"User-Agent": UA})
        api = "%s/huangguo.php?ac=play&id=%s&ep=%s&_=%d" % (
            self.host, media_id, ep, int(time.time() * 1000))
        hdrs = dict(HG_HEADERS)
        hdrs["Referer"] = ref
        data = self._get_json(api, cookie=True, headers=hdrs)
        if not data or data.get("code") != 1:
            return ""
        proxy_url = data.get("url") or ""
        if proxy_url:
            return self._fix_url(proxy_url)
        return ""

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        for block in re.findall(r'<article[^>]*class="[^"]*video-card[^"]*"[^>]*>(.*?)</article>', html, re.S):
            m = re.search(r'href="(/detail/[^"]+)"', block)
            if not m:
                continue
            href = m.group(1)
            vid_m = re.search(r"/detail/(\d+)", href)
            if not vid_m:
                continue
            vid = vid_m.group(1)
            nm = ""
            nm_m = re.search(r'<h3[^>]*class="video-title"[^>]*>(.*?)</h3>', block, re.S)
            if nm_m:
                nm = self._strip_tags(nm_m.group(1)).strip()
            if not nm:
                nm_m = re.search(r'<img[^>]*alt="([^"]+)"', block)
                if nm_m:
                    nm = nm_m.group(1).strip()
            if not nm:
                continue
            img = ""
            im = re.search(r'<img[^>]*src="([^"]+)"', block)
            if im:
                img = im.group(1)
            remarks = ""
            rm = re.search(r'<span[^>]*class="video-badge"[^>]*>(.*?)</span>', block, re.S)
            if rm:
                remarks = self._strip_tags(rm.group(1)).strip()
            items.append({
                "id": vid,
                "name": nm,
                "pic": self._fix_url(img),
                "remarks": remarks,
            })
        seen = set()
        out = []
        for it in items:
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            out.append(it)
        return out

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": vid,
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _resp_dict(self, resp):
        if isinstance(resp, dict):
            return resp
        if isinstance(resp, str):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        if isinstance(resp, (bytes, bytearray)):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        return {"code": 0, "content": "", "headers": {}, "error": str(resp)}

    def _req(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                return self._resp_dict(resp)
            except Exception:
                return {"code": 0, "content": "", "headers": {}, "error": "net_req_failed"}
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        import gzip
        import urllib.request
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            data = None
            method = (kw.get("method") or "GET").upper()
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    @staticmethod
    def _to_text(c):
        if c is None:
            return ""
        if isinstance(c, str):
            return c
        if isinstance(c, (bytes, bytearray)):
            return c.decode("utf-8", "replace")
        if isinstance(c, (list, tuple)):
            try:
                return bytes(c).decode("utf-8", "replace")
            except Exception:
                return "".join(str(x) for x in c)
        return str(c)

    def _get_html(self, url, **kw):
        resp = self._req(url, **kw)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return self._to_text(resp.get("content", ""))

    def _get_json(self, url, **kw):
        try:
            text = self._get_html(url, **kw)
            return json.loads(text) if text else {}
        except Exception:
            return {}

    def _get_bytes(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000), "buffer": 3}
                for k in ("headers", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                if hasattr(net, "reqParts"):
                    parts = net.reqParts(url, opts)
                    if isinstance(parts, (list, tuple)) and len(parts) >= 2:
                        content = parts[1]
                        if isinstance(content, (bytes, bytearray)):
                            return bytes(content)
                        if isinstance(content, str):
                            return content.encode("utf-8", "replace")
                resp = net.req(url, opts)
                if isinstance(resp, dict):
                    content = resp.get("content", "")
                    if isinstance(content, (bytes, bytearray)):
                        return bytes(content)
                    if isinstance(content, str):
                        return content.encode("utf-8", "replace")
                    if isinstance(content, (list, tuple)):
                        return bytes(content)
                elif isinstance(resp, str):
                    return resp.encode("utf-8", "replace")
            except Exception:
                pass
        return self._req_urllib_bytes(url, **kw)

    def _req_urllib_bytes(self, url, **kw):
        import gzip
        import urllib.request
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                return raw
        except Exception:
            return b""

    def _fix_url(self, u):
        if not u:
            return ""
        u = u.strip()
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("/") and self.host:
            u = self.host.rstrip("/") + u
        m = re.match(r"^(https?://)([^/]+)(/.*)$", u)
        if m:
            path = re.sub(r"/{2,}", "/", m.group(3))
            u = m.group(1) + m.group(2) + path
        return u

    def _origin(self, url):
        m = re.match(r"^(https?://[^/]+)", str(url))
        return m.group(1) if m else self.host

    def _extract_json(self, html, pattern):
        if not html:
            return {}
        m = re.search(pattern, html)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                pass
        return {}

    def _strip_tags(self, s):
        if not s:
            return ""
        s = re.sub(r"<[^>]+>", "", s)
        s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        s = re.sub(r"&#x([0-9a-fA-F]+);", lambda m: chr(int(m.group(1), 16)), s)
        s = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), s)
        return s

    def _e64(self, s):
        return base64.urlsafe_b64encode(str(s).encode("utf-8")).decode("ascii")

    def _d64(self, s):
        s = unquote(str(s or "")).replace(" ", "+")
        pad = "=" * (-len(s) % 4)
        try:
            return base64.urlsafe_b64decode(s + pad).decode("utf-8", "replace")
        except Exception:
            try:
                return base64.b64decode(s + pad).decode("utf-8", "replace")
            except Exception:
                return str(s)

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d
