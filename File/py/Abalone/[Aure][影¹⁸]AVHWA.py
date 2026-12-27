# -*- coding: utf-8 -*-
# [AVHWA¹⁸  更新于:2026-12-26 12:50]
# 修复：播放 404 / 503 / 首帧后失败 / 整片载完才播放导致超时。root cause：proxy 侧用 _get_bytes(resp.read()) 把整个 MP4 载入内存再返回，几十 MB～几百 MB 的视频必须下载完才播放，播放器等不及超时。
# 改动：playerContent 独立获取 embed 页的 PHPSESSID cookie + video_url，直接返回视频直链（parse=0），header 带 Cookie，让播放器原生流式边下边放，绕过 proxy 整片读取。proxy/_proxy_mp4 保留作为 fallback。
import json
import re
import time
import threading
import gzip
import zlib
import urllib.request
from urllib.parse import quote, unquote, urlsplit, urlunsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "AVHWA"
HOSTS = ["https://avhwa.com", "https://kissjav.li", "https://kpop.xxx", "https://mrdouga.com"]
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 30
CACHE_TTL = 30
DEBUG = False

CATS = [
    ("最新", "new"),
    ("最热门", "hot"),
    ("KVIP", "vip"),
    ("JVIP", "jvip"),
    ("JAV", "jav"),
    ("FC2PPV", "fc2ppv"),
    ("韩国", "korean-porn"),
    ("韩国BJ", "korean-bj"),
    ("MyFans", "myfans"),
    ("偷窥JP", "voyeur-jp"),
]
FOLDER_CATS = [
    ("🗂️ 分类", "categories"),
    ("📁 播放列表", "playlists"),
]

class Spider(BaseSpider):

    def __init__(self):
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._good_host = None
        self._lock = threading.Lock()
        self.options = {}
        self._play_cookies = {}   # embed 页下发的 PHPSESSID 等，视频直链常需带 cookie
        self._alt_urls = {}       # code -> video_alt_url (720p 备选)
        self._video_url_cache = {}  # code -> video_url，避免 proxy 侧重复访问 embed 页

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
        items = self._fetch_list("new", 1, {})
        result["list"] = [self._vod(x) for x in items[:PAGE_SIZE]]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("tag/"):
            name = unquote(tid.split("/", 1)[1])
            items = self._fetch_search(name, pg)
            return self._page([self._vod(x) for x in items], pg)
        if tid.startswith("actor/") or tid.startswith("director/"):
            name = unquote(tid.split("/", 1)[1])
            items = self._fetch_search(name, pg)
            return self._page([self._vod(x) for x in items], pg)
        if tid.startswith("folder/"):
            parts = tid.split("/", 2)
            if len(parts) == 3:
                f_type, f_value = parts[1], unquote(parts[2])
                if not f_value or f_value == "_":
                    items = self._fetch_folder_entries(f_type)
                    return self._page([self._vod(x) for x in items], 1)
                items = self._fetch_folder(f_type, f_value, pg)
                return self._page([self._vod(x) for x in items], pg)
        items = self._fetch_list(tid, pg, extend)
        return self._page([self._vod(x) for x in items], pg)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [it for resp in responses for it in (resp.get("list") or [])]
        return merged

    def _detail(self, vid):
        vid = str(vid or "").strip()
        if vid.startswith("video/"):
            path = vid
            m = re.match(r"video/(\d+)/([^/]*)/?$", vid)
            code = m.group(1) if m else vid.split("/")[-1]
        else:
            m = re.match(r"^(\d+)", vid)
            if not m:
                return {"list": [], "msg": "未找到此影片"}
            code = m.group(1)
            path = "video/%s/" % code
        html = self._get_html(self._fix("/%s" % quote(path.lstrip("/"), safe="/")))
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        data = self._parse_detail(html, code)
        if not data:
            return {"list": [], "msg": "未找到此影片"}
        play_id = code
        vod = {
            "vod_id": code,
            "vod_name": data.get("name") or code,
            "vod_pic": self._pic_url(data.get("pic") or ""),
            "type_name": data.get("category") or "",
            "vod_year": data.get("year") or "",
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": "",
            "vod_actor": data.get("actor") or "",
            "vod_content": data.get("content") or "",
            "vod_play_from": "正片",
            "vod_play_url": "正片$%s" % play_id,
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items = self._fetch_search(str(key or "").strip(), pg)
        return self._page([self._vod(x) for x in items], pg)

    def playerContent(self, flag, id, vipFlags):
        code = str(id or "").strip()
        m = re.match(r"^(\d+)", code)
        code = m.group(1) if m else code
        if not code:
            return {"parse": 0, "msg": "无法获取播放地址"}
        # 独立获取 embed 页：提取 PHPSESSID cookie + video_url，直返直链让播放器流式播放
        embed_url = self._fix("/embed/%s" % quote(code, safe=""))
        html = self._get_html(embed_url, headers={"User-Agent": UA, "Referer": self.host + "/"})
        if not html:
            return {"parse": 0, "msg": "无法获取播放地址"}
        cookie = self._play_cookie_header()
        mv = re.search(r"video_url:\s*'([^']+)'", html)
        if not mv:
            return {"parse": 0, "msg": "无法获取播放地址"}
        video_url = self._fix(mv.group(1).strip())
        if not video_url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        ph = {"User-Agent": UA, "Referer": self.host + "/"}
        if cookie:
            ph["Cookie"] = cookie
        return {
            "parse": 0,
            "jx": 0,
            "url": video_url,
            "header": self._string_map(ph),
        }

    def proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        ptype = params.get("type", "")
        if ptype == "mp4":
            return self._proxy_mp4(params.get("url", ""))
        return [404, "text/plain", ""]

    localProxy = proxy

    def _proxy_mp4(self, code):
        code = str(code or "").strip()
        m = re.match(r"^(\d+)", code)
        code = m.group(1) if m else code
        if not code:
            return [404, "text/plain", ""]

        # 独立完成：访问 embed 页，提取 cookie + video_url，不依赖实例缓存
        embed_url = self._fix("/embed/%s" % quote(code, safe=""))
        try:
            req = urllib.request.Request(embed_url, headers={"User-Agent": UA, "Referer": self.host + "/"})
            with urllib.request.urlopen(req, timeout=15) as r:
                html = r.read().decode("utf-8", "replace")
                set_cookie = r.headers.get_all("Set-Cookie") or []
        except Exception:
            return [404, "text/plain", "embed fail"]

        # 从响应头提取 PHPSESSID cookie
        cookie = ""
        for c in set_cookie:
            part = c.split(";", 1)[0].strip()
            if part.startswith("PHPSESSID="):
                cookie = part
                break

        # 从 HTML 提取 video_url
        mv = re.search(r"video_url:\s*'([^']+)'", html)
        if not mv:
            return [404, "text/plain", "no video_url"]
        video_url = self._fix(mv.group(1).strip())
        if not video_url:
            return [404, "text/plain", "no video_url"]

        # 提取备选 720p URL
        alt_url = ""
        ma = re.search(r"video_alt_url:\s*'([^']+)'", html)
        if ma:
            alt_url = self._fix(ma.group(1).strip())

        headers = {"User-Agent": UA, "Referer": self.host + "/"}
        if cookie:
            headers["Cookie"] = cookie

        def _try(u):
            raw = self._get_bytes(u, headers=headers)
            if raw is None:
                return None
            return [200, "video/mp4", self._img_stream(raw), {}]

        r = _try(video_url)
        if r:
            return r
        if alt_url:
            r = _try(alt_url)
            if r:
                return r
        return [404, "text/plain", "no video_url"]

    def liveContent(self, url):
        return "[]"

    def _classes(self):
        arr = [{"type_id": tid, "type_name": name} for name, tid in CATS]
        for name, ftype in FOLDER_CATS:
            arr.append({"type_id": "folder/%s/_" % ftype, "type_name": name})
        return arr

    def _filters(self):
        return {}

    def _int(self, x, d=0):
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

    def _page(self, items, pg):
        try:
            page = max(1, int(pg))
        except (TypeError, ValueError):
            page = 1
        return {
            "list": items,
            "page": page,
            "pagecount": page if len(items) < PAGE_SIZE else 9999,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def _to_text(self, content):
        if content is None:
            return ""
        if isinstance(content, str):
            return content
        if isinstance(content, (bytes, bytearray)):
            return bytes(content).decode("utf-8", "replace")
        if isinstance(content, (list, tuple)):
            try:
                return bytes(content).decode("utf-8", "replace")
            except Exception:
                return str(content)
        return str(content)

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
                return {}
        return self._req_urllib(url, **kw)

    def _req_urllib_one(self, url, **kw):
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
            headers.setdefault("Accept", "*/*")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                self._save_play_cookies(resp.headers)
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _req_urllib(self, url, **kw):
        p = urlsplit(url)
        scheme = p.scheme or "https"
        # 候选站点：先当前 url 的 host，再按 HOSTS 顺序尝试其余站点（内容同步，可 fallback）
        cands = []
        if p.netloc:
            cands.append(scheme + "://" + p.netloc)
        for h in self.hosts:
            hh = h.rstrip("/")
            if hh not in cands:
                cands.append(hh)
        last = None
        for base in cands:
            nhost = base.split("://", 1)[1] if "://" in base else base
            new_url = urlunsplit((scheme, nhost, p.path, p.query, p.fragment))
            resp = self._req_urllib_one(new_url, **kw)
            if not resp.get("error") and 200 <= (resp.get("code") or 0) < 300 and resp.get("content"):
                with self._lock:
                    self.host = base
                    self._good_host = base
                return resp
            last = resp
        return last if last else {"code": 0, "content": "", "headers": {}, "error": "all hosts failed"}

    def _get_html(self, url, **kw):
        resp = self._req(url, **kw)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return self._to_text(resp.get("content", ""))

    def _save_play_cookies(self, headers):
        try:
            for c in (headers.get_all("Set-Cookie") or []):
                part = c.split(";", 1)[0].strip()
                if "=" in part:
                    k, v = part.split("=", 1)
                    self._play_cookies[k] = v
        except Exception:
            pass

    def _play_cookie_header(self):
        if not self._play_cookies:
            return ""
        return "; ".join("%s=%s" % (k, v) for k, v in self._play_cookies.items())

    def _get_bytes(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000), "buffer": 3}
                if kw.get("headers"):
                    opts["headers"] = kw["headers"]
                resp = net.req(url, opts)
                resp = self._resp_dict(resp)
                if resp.get("error"):
                    return None
                code = resp.get("code") or 0
                if not 200 <= code < 300:
                    return None
                content = resp.get("content")
                if isinstance(content, str):
                    return content.encode("utf-8")
                if isinstance(content, (bytes, bytearray)):
                    return bytes(content)
                if isinstance(content, (list, tuple)):
                    return bytes(content)
                return content
            except Exception:
                pass
        # urllib 兜底（net 不可用或请求失败时）
        try:
            req = urllib.request.Request(url, headers=kw.get("headers") or {"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=(kw.get("timeout") or 20000) / 1000.0) as resp:
                return resp.read()
        except Exception:
            return None

    def _fix(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/") and self.host:
            return self.host.rstrip("/") + u
        return u

    def _fetch_list(self, tid, pg, extend):
        tid = str(tid or "")
        if tid == "new":
            url = self._fix("/")
            return self._parse_cards(self._get_html(url), "video")
        if tid == "hot":
            if pg <= 1:
                url = self._fix("/most-popular/?sort_by=video_viewed_today")
            else:
                url = self._fix("/most-popular/%d/?sort_by=video_viewed_today" % pg)
            return self._parse_cards(self._get_html(url), "video")
        slug = tid
        if pg <= 1:
            url = self._fix("/categories/%s/" % quote(slug, safe=""))
        else:
            url = self._fix("/categories/%s/%d/" % (quote(slug, safe=""), pg))
        return self._parse_cards(self._get_html(url), "video")

    def _fetch_search(self, keyword, pg):
        kw = quote(str(keyword), safe="")
        if pg <= 1:
            url = self._fix("/search/%s/" % kw)
        else:
            url = self._fix("/search/%s/%d/" % (kw, pg))
        return self._parse_cards(self._get_html(url), "video")

    def _fetch_folder_entries(self, ftype):
        if ftype == "categories":
            html = self._get_html(self._fix("/categories/"))
            return self._parse_folder_categories(html)
        if ftype == "playlists":
            html = self._get_html(self._fix("/playlists/"))
            return self._parse_folder_playlists(html)
        return []

    def _fetch_folder(self, ftype, value, pg):
        if ftype == "categories":
            if pg <= 1:
                url = self._fix("/categories/%s/" % quote(value, safe=""))
            else:
                url = self._fix("/categories/%s/%d/" % (quote(value, safe=""), pg))
            return self._parse_cards(self._get_html(url), "video")
        if ftype == "playlists":
            url = self._fix("/playlists/%s/" % value.lstrip("/"))
            return self._parse_playlist_videos(self._get_html(url))
        return []

    def _fetch_play(self, code):
        html = self._get_html(self._fix("/embed/%s" % quote(code, safe="")))
        if not html:
            return ""
        m = re.search(r"video_url:\s*'([^']+)'", html)
        if not m:
            return ""
        url = m.group(1).strip()
        main = self._fix(url) if url else ""
        # 同时缓存 720p 备选
        ma = re.search(r"video_alt_url:\s*'([^']+)'", html)
        if ma:
            alt = self._fix(ma.group(1).strip())
            if alt:
                self._alt_urls[code] = alt
        return main

    def _proxy_url(self, params):
        url = ""
        if hasattr(self, "proxyUrl"):
            try:
                url = self.proxyUrl(params, True)
            except Exception:
                url = ""
        if not url:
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
                    url = gp(params, True)
                except Exception:
                    url = ""
            else:
                base = gp(True)
                if isinstance(params, dict) and params:
                    qs = "&".join("%s=%s" % (k, quote(str(v))) for k, v in params.items())
                    url = base + ("&" + qs if qs else "")
                else:
                    url = base
        if url and "/proxy?" in url:
            url = url.replace("/proxy?", "/proxy.mp4?")
        elif url and "/proxy" in url:
            url = url.replace("/proxy", "/proxy.mp4")
        return url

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

    def _parse_cards(self, html, kind="video"):
        if not html:
            return []
        items = []
        try:
            from lxml import etree
        except Exception:
            return self._parse_cards_re(html)
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_cards_re(html)
        for card in tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," thumb_rel ")]'):
            try:
                item = self._parse_card(card)
                if item:
                    items.append(item)
            except Exception:
                continue
        return items

    def _parse_card(self, card):
        href = card.xpath('.//a[contains(@href,"/video/")]/@href')
        if not href:
            return None
        href = self._fix(str(href[0]))
        m = re.search(r"/video/(\d+)/([^/]*)/$", href)
        if not m:
            return None
        code = m.group(1)
        slug = m.group(2)
        vid = "video/%s/%s" % (code, slug)
        pic = ""
        img = card.xpath('.//img[contains(concat(" ",normalize-space(@class)," ")," lazy-load ")]/@data-original')
        if img:
            pic = self._fix(str(img[0]))
        pic = self._pic_upgrade(pic)
        remarks = ""
        q = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," qualtiy ")]/text()')
        t = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," time ")]/text()')
        q = q[0].strip() if q else ""
        t = t[0].strip() if t else ""
        parts = [x for x in (q, t) if x]
        if parts:
            remarks = " ".join(parts)
        name = ""
        ttl = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," title ")]/text()')
        if ttl:
            name = " ".join(x.strip() for x in ttl if x.strip())
        if not name:
            alt = card.xpath('.//img/@alt')
            name = alt[0].strip() if alt else ""
        return {"id": vid, "name": name, "pic": pic, "remarks": remarks}

    def _parse_cards_re(self, html):
        items = []
        for m in re.finditer(r'<div class="thumb[^"]*thumb_rel[^"]*"[^>]*>', html):
            seg = html[m.start():m.start() + 5000]
            a = re.search(r'href="([^"]*/video/(\d+)/([^/]*)/)"', seg)
            if not a:
                continue
            href, code, slug = a.group(1), a.group(2), a.group(3)
            vid = "video/%s/%s" % (code, slug)
            pic = ""
            im = re.search(r'data-original="([^"]+)"', seg)
            if im:
                pic = self._fix(im.group(1))
            pic = self._pic_upgrade(pic)
            q = re.search(r'class="qualtiy"[^>]*>([^<]*)<', seg)
            t = re.search(r'class="time"[^>]*>([^<]*)<', seg)
            parts = [x.strip() for x in (q.group(1) if q else "", t.group(1) if t else "") if x.strip()]
            remarks = " ".join(parts)
            name = ""
            ttl = re.search(r'<div class="title">\s*([^<]*?)\s*</div>', seg)
            if ttl:
                name = ttl.group(1).strip()
            if not name:
                alt = re.search(r'alt="([^"]*)"', seg)
                name = alt.group(1).strip() if alt else ""
            items.append({"id": vid, "name": name, "pic": pic, "remarks": remarks})
        return items

    def _pic_upgrade(self, pic):
        if not pic:
            return pic
        return re.sub(r"/320x180/1\.(jpg|jpeg|png|webp)$", "/preview.jpg", pic)

    def _parse_playlist_videos(self, html):
        if not html:
            return []
        items = []
        try:
            from lxml import etree
        except Exception:
            return self._parse_playlist_videos_re(html)
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_playlist_videos_re(html)
        for card in tree.xpath('//div[contains(@id,"playlist_view_playlist_view_items")]//div[contains(concat(" ",normalize-space(@class)," ")," thumb ")]'):
            try:
                href = card.xpath('.//a[contains(@href,"/video/")]/@href')
                if not href:
                    continue
                href = self._fix(str(href[0]))
                m = re.search(r"/video/(\d+)/([^/]*)/$", href)
                if not m:
                    continue
                vid = "video/%s/%s" % (m.group(1), m.group(2))
                pic = ""
                img = card.xpath('.//img[contains(concat(" ",normalize-space(@class)," ")," lazy-load ")]/@data-original')
                if not img:
                    img = card.xpath('.//img/@data-original')
                if img:
                    pic = self._fix(str(img[0]))
                pic = self._pic_upgrade(pic)
                remarks = ""
                q = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," qualtiy ")]/text()')
                t = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," time ")]/text()')
                q = q[0].strip() if q else ""
                t = t[0].strip() if t else ""
                parts = [x for x in (q, t) if x]
                if parts:
                    remarks = " ".join(parts)
                name = ""
                ttl = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," title ")]/text()')
                if ttl:
                    name = " ".join(x.strip() for x in ttl if x.strip())
                if not name:
                    alt = card.xpath('.//img/@alt')
                    name = alt[0].strip() if alt else ""
                items.append({"id": vid, "name": name, "pic": pic, "remarks": remarks})
            except Exception:
                continue
        return items

    def _parse_playlist_videos_re(self, html):
        items = []
        for m in re.finditer(r'<div class="thumb item ">', html):
            seg = html[m.start():m.start() + 5000]
            a = re.search(r'href="([^"]*/video/(\d+)/([^/]*)/)"', seg)
            if not a:
                continue
            vid = "video/%s/%s" % (a.group(2), a.group(3))
            pic = ""
            im = re.search(r'data-original="([^"]+)"', seg)
            if im:
                pic = self._fix(im.group(1))
            pic = self._pic_upgrade(pic)
            q = re.search(r'class="qualtiy"[^>]*>([^<]*)<', seg)
            t = re.search(r'class="time"[^>]*>([^<]*)<', seg)
            parts = [x.strip() for x in (q.group(1) if q else "", t.group(1) if t else "") if x.strip()]
            remarks = " ".join(parts)
            name = ""
            ttl = re.search(r'<div class="title">\s*([^<]*?)\s*</div>', seg)
            if ttl:
                name = ttl.group(1).strip()
            if not name:
                alt = re.search(r'alt="([^"]*)"', seg)
                name = alt.group(1).strip() if alt else ""
            items.append({"id": vid, "name": name, "pic": pic, "remarks": remarks})
        return items

    def _parse_folder_categories(self, html):
        if not html:
            return []
        items = []
        try:
            from lxml import etree
        except Exception:
            return self._parse_folder_categories_re(html)
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_folder_categories_re(html)
        for card in tree.xpath('//div[contains(@class,"categories-thumbs")]//div[contains(concat(" ",normalize-space(@class)," ")," thumb ")]'):
            try:
                href = card.xpath('.//a[contains(@href,"/categories/")]/@href')
                if not href:
                    continue
                href = self._fix(str(href[0]))
                m = re.search(r"/categories/([^/]+)/$", href)
                if not m:
                    continue
                slug = m.group(1)
                pic = ""
                img = card.xpath('.//img/@src')
                if img:
                    pic = self._fix(str(img[0]))
                name = ""
                ttl = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," title ")]/text()')
                if ttl:
                    name = " ".join(x.strip() for x in ttl if x.strip())
                if not name:
                    t = card.xpath('.//a/@title')
                    name = t[0].strip() if t else slug
                count = ""
                cnt = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," thumb-item ")]')
                if cnt:
                    count = re.sub(r'\s+', ' ', cnt[0].xpath('string()').strip())[:20]
                items.append({"id": "folder/categories/" + quote(slug, safe=""),
                              "name": name, "pic": pic, "remarks": count, "vod_tag": "folder"})
            except Exception:
                continue
        return items

    def _parse_folder_categories_re(self, html):
        items = []
        for m in re.finditer(r'<a href="(https://avhwa\.com/categories/[^"]+)/" title="([^"]*)">', html):
            href, name = m.group(1), m.group(2)
            m2 = re.search(r"/categories/([^/]+)$", href)
            if not m2:
                continue
            slug = m2.group(1)
            seg = html[m.start():m.start() + 1200]
            pic = ""
            im = re.search(r'<img src="([^"]+)"', seg)
            if im:
                pic = self._fix(im.group(1))
            items.append({"id": "folder/categories/" + quote(slug, safe=""), "name": name,
                          "pic": pic, "remarks": "", "vod_tag": "folder"})
        return items

    def _parse_folder_playlists(self, html):
        if not html:
            return []
        items = []
        try:
            from lxml import etree
        except Exception:
            return self._parse_folder_playlists_re(html)
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_folder_playlists_re(html)
        for card in tree.xpath('//div[contains(@class,"playlist-thumbs")]//div[contains(concat(" ",normalize-space(@class)," ")," thumb ")]'):
            try:
                href = card.xpath('.//a[contains(@href,"/playlists/")]/@href')
                if not href:
                    continue
                href = self._fix(str(href[0]))
                m = re.search(r"/playlists/([^/]+/[^/]+)/$", href)
                if not m:
                    continue
                plid = m.group(1)
                pic = ""
                img = card.xpath('.//img[@class="video1"]/@data-original')
                if not img:
                    img = card.xpath('.//img[contains(concat(" ",normalize-space(@class)," ")," video1 ")]/@data-original')
                if img:
                    pic = self._fix(str(img[0]))
                pic = self._pic_upgrade(pic)
                name = ""
                ttl = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," title ")]/text()')
                if ttl:
                    name = " ".join(x.strip() for x in ttl if x.strip())
                if not name:
                    t = card.xpath('.//a/@title')
                    name = t[0].strip() if t else plid
                count = ""
                cnt = card.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," thumb-item ")]')
                if cnt:
                    count = re.sub(r'\s+', ' ', cnt[0].xpath('string()').strip())[:20]
                items.append({"id": "folder/playlists/" + plid, "name": name,
                              "pic": pic, "remarks": count, "vod_tag": "folder"})
            except Exception:
                continue
        return items

    def _parse_folder_playlists_re(self, html):
        items = []
        for m in re.finditer(r'<a href="(https://avhwa\.com/playlists/[^"]+)/" title="([^"]*)">', html):
            href, name = m.group(1), m.group(2)
            m2 = re.search(r"/playlists/([^/]+/[^/]+)$", href)
            if not m2:
                continue
            plid = m2.group(1)
            seg = html[m.start():m.start() + 1500]
            pic = ""
            im = re.search(r'<img class="video1[^"]*"[^>]*data-original="([^"]+)"', seg)
            if im:
                pic = self._fix(im.group(1))
            pic = self._pic_upgrade(pic)
            items.append({"id": "folder/playlists/" + plid, "name": name, "pic": pic, "remarks": "", "vod_tag": "folder"})
        return items

    def _parse_detail(self, html, code):
        data = {"code": code}
        try:
            from lxml import etree
        except Exception:
            return self._parse_detail_re(html, code)
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_detail_re(html, code)
        name = ""
        h1 = tree.xpath('//h1[contains(concat(" ",normalize-space(@class)," ")," title ")]/text()')
        if h1:
            name = " ".join(x.strip() for x in h1 if x.strip())
        data["name"] = name or code
        pic = ""
        p = tree.xpath('//meta[@property="og:image"]/@content')
        if p:
            pic = self._fix(str(p[0]))
        if not pic:
            p2 = tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," player ")]//img/@src')
            if p2:
                pic = self._fix(str(p2[0]))
        if not pic:
            p3 = tree.xpath('//img[contains(@src,"preview")]/@src')
            if p3:
                pic = self._fix(str(p3[0]))
        data["pic"] = pic
        remarks = ""
        c = tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," count-item ")]')
        if c:
            t0 = c[0].xpath('string()').strip()
            t0 = re.sub(r'\s+', ' ', t0)
            remarks = t0[:30]
        data["remarks"] = remarks
        cats = []
        for cb in tree.xpath('//a[contains(concat(" ",normalize-space(@class)," ")," gold ")]'):
            t = cb.xpath('text()')
            t = " ".join(x.strip() for x in t if x.strip())
            if t:
                cats.append(t)
        data["category"] = cats[0] if cats else ""
        uploader = ""
        u = tree.xpath('//a[contains(@href,"/members/")]//em/text()')
        if u:
            uploader = " ".join(x.strip() for x in u if x.strip())
        data["actor"] = uploader
        data["content"] = ("\n".join(x for x in ([name] + cats) if x))[:200]
        return data

    def _parse_detail_re(self, html, code):
        data = {"code": code}
        m = re.search(r'<h1 class="title">\s*([^<]*?)\s*</h1>', html)
        data["name"] = m.group(1).strip() if m else code
        pic = ""
        pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if pm:
            pic = self._fix(pm.group(1))
        data["pic"] = pic
        cnt = re.findall(r'class="count-item"[^>]*>\s*<i>.*?</i>\s*([^<]*)<', html, re.S)
        data["remarks"] = " ".join(x.strip() for x in cnt if x.strip())[:30] if cnt else ""
        cats = re.findall(r'<a class="btn gold button" href="[^"]*">\s*([^<]*?)\s*</a>', html)
        data["category"] = cats[0].strip() if cats else ""
        um = re.search(r'<a href="https://avhwa\.com/members/[^"]*"[^>]*>\s*.*?<em>\s*([^<]*?)\s*</em>', html, re.S)
        data["actor"] = um.group(1).strip() if um else ""
        data["content"] = ("\n".join(x for x in ([data["name"]] + cats) if x))[:200]
        return data

    def _parse_embed(self, html, code):
        data = {"code": code}
        m = re.search(r"video_title:\s*'([^']*)'", html)
        data["name"] = m.group(1).strip() if m else code
        cats = re.search(r"video_categories:\s*'([^']*)'", html)
        data["category"] = cats.group(1).strip() if cats else ""
        data["pic"] = ""
        data["remarks"] = ""
        data["actor"] = ""
        data["content"] = data["name"]
        return data

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": vid,
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": self._pic_url(item.get("pic") or item.get("vod_pic") or ""),
            "vod_remarks": item.get("remarks") or item.get("duration") or "",
            "vod_tag": item.get("vod_tag") or "",
        }

    def _pic_url(self, u):
        u = u or ""
        if not u:
            return ""
        if self.host and self.host.rstrip("/") in u and "/contents/" in u:
            if "@User-Agent=" not in u:
                u = u + "@User-Agent=%s@Referer=%s/" % (UA, self.host.rstrip("/"))
        return u
