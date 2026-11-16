# -*- coding: utf-8 -*-
# [AiPorn¹⁸  更新于:2026-11-11]
import json
import re
import time
import threading
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "AiPorn"
HOSTS = ["https://www.aipornx.cc"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PAGE_SIZE = 30
CACHE_TTL = 60
DEBUG = False
VOD_ID_PREFIX = ""
PLAY_REFERER = HOSTS[0] + "/static/player/huangguo.html"

CATS = [
    ("anthurium", "AI成人短剧"),
    ("camelia", "AI成人漫剧"),
    ("daisy", "AI换脸"),
    ("frangipani", "AI魔改"),
]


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
        items = self._fetch_home()
        result["list"] = [self._vod(x) for x in items]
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

    def _detail(self, vid):
        data = self._fetch_detail(vid)
        if not data:
            return {"list": [], "msg": "未找到此影片"}
        eps = data.get("episodes") or []
        if eps:
            lines = []
            for ep in eps:
                title = self._safe_label(ep.get("name") or "")
                url = ep.get("url") or ""
                if url:
                    lines.append("%s$%s" % (title, url))
            play_url = "#".join(lines)
            play_from = "正片"
        else:
            url = data.get("url") or ""
            play_url = ("正片$%s" % url) if url else ""
            play_from = "正片"
        vod = {
            "vod_id": str(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": data.get("description") or "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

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
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA}),
        }

    def liveContent(self, url):
        return "[]"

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
        url = "%s/search/----------%d--%s-/" % (self.host, pg, quote(keyword, safe=""))
        html = self._get_html(url, headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _fetch_detail(self, vid):
        vid = str(vid or "").replace(".html", "")
        if not vid:
            return {}
        url = "%s/detail/%s/" % (self.host, vid)
        html = self._get_html(url, headers={"User-Agent": UA})
        if not html:
            return {}
        name = ""
        m = re.search(r"<h1>(.*?)</h1>", html, re.S)
        if m:
            name = self._strip_tags(m.group(1)).strip()
        pic = ""
        m = re.search(r'detail-cover[^>]*>\s*<img[^>]*src="([^"]+)"', html, re.S)
        if m:
            pic = m.group(1).strip()
        if not pic:
            m = re.search(r'detail-bg"[^>]*style="background-image:url\(\'([^\']+)\'\)', html)
            if m:
                pic = m.group(1).strip()
        description = ""
        m = re.search(r'<p class="detail-summary">(.*?)</p>', html, re.S)
        if m:
            description = self._strip_tags(m.group(1)).strip()
        tags = []
        for m in re.finditer(r'<a class="detail-tag"[^>]*>(.*?)</a>', html, re.S):
            t = self._strip_tags(m.group(1)).strip().lstrip("#")
            if t:
                tags.append(t)
        eps = []
        for m in re.finditer(r'<a class="ep[^"]*"[^>]*href="(/play/[^"]+)"[^>]*>(.*?)</a>', html, re.S):
            href = m.group(1).strip()
            title = self._strip_tags(m.group(2)).strip()
            if href and title:
                eps.append({"name": title, "url": href})
        category = ""
        if tags:
            category = "、".join(tags)
        return {
            "name": name,
            "pic": self._fix_url(pic),
            "category": category,
            "description": description,
            "remarks": "",
            "year": "",
            "area": "",
            "director": "",
            "actors": [],
            "episodes": eps,
        }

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
        api = "%s/huangguo.php?ac=play&id=%s&ep=%s&_=%d" % (
            self.host, media_id, ep, int(time.time() * 1000))
        data = self._get_json(api, headers={"User-Agent": UA, "Referer": PLAY_REFERER, "X-Requested-With": "XMLHttpRequest"})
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
        for block in re.findall(r'<article[^>]*class="[^"]*vod-card[^"]*"[^>]*>(.*?)</article>', html, re.S):
            m = re.search(r'href="(/detail/[^"]+)"[^>]*>\s*<img[^>]*src="([^"]+)"[^>]*>(?:.*?)<span[^>]*class="vod-remarks"[^>]*>(.*?)</span>', block, re.S)
            if not m:
                m = re.search(r'href="(/detail/[^"]+)"', block)
                if not m:
                    continue
                href = m.group(1)
                img = ""
                im = re.search(r'<img[^>]*src="([^"]+)"', block)
                if im:
                    img = im.group(1)
                remarks = ""
                rm = re.search(r'<span[^>]*class="vod-remarks"[^>]*>(.*?)</span>', block, re.S)
                if rm:
                    remarks = self._strip_tags(rm.group(1)).strip()
            else:
                href, img, remarks = m.group(1), m.group(2), m.group(3)
            vid_m = re.search(r"/detail/(\d+)", href)
            if not vid_m:
                continue
            vid = vid_m.group(1)
            nm = ""
            nm_m = re.search(r'class="vod-name"[^>]*>\s*<a[^>]*>(.*?)</a>', block, re.S)
            if nm_m:
                nm = self._strip_tags(nm_m.group(1)).strip()
            if not nm:
                nm_m = re.search(r'<img[^>]*alt="([^"]+)"', block)
                if nm_m:
                    nm = nm_m.group(1).strip()
            if not nm:
                continue
            items.append({
                "id": vid,
                "name": nm,
                "pic": self._fix_url(img),
                "remarks": self._strip_tags(remarks).strip(),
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
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                return self._resp_dict(resp)
            except Exception:
                return {"code": 0, "content": "", "headers": {}, "error": "net_req_failed"}
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        import gzip
        import zlib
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
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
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

    @staticmethod
    def _string_map(value, name="headers"):
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            return {}
        return {str(k): str(v) for k, v in value.items() if v is not None}

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d
