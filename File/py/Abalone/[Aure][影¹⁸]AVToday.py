# -*- coding: utf-8 -*-
# [AVToday¹⁸  更新于:2026-11-11 12:39]
import json
import re
import time
import threading
import gzip
import zlib
import urllib.request
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "AVToday"
HOSTS = ["https://avtoday.io"]
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Mobile Safari/537.36"
PLAY_UA = UA
PAGE_SIZE = 20
CACHE_TTL = 30
DEBUG = False

CATS = [
    ("中文字幕", "catalog/中文字幕"),
    ("新片上架", "new"),
    ("人气视频", "hot"),
    ("无码专区", "no-mosaic"),
    ("無碼", "catalog/無碼"),
    ("絲襪", "catalog/絲襪"),
    ("FC2", "catalog/FC2"),
    ("多人", "catalog/多人"),
    ("長腿", "catalog/長腿"),
    ("巨乳", "catalog/巨乳"),
    ("自慰", "catalog/自慰"),
    ("素人", "catalog/素人"),
    ("足交", "catalog/足交"),
    ("潮吹", "catalog/潮吹"),
    ("痴女", "catalog/痴女"),
    ("熟女", "catalog/熟女"),
    ("制服", "catalog/制服"),
    ("人妻", "catalog/人妻"),
    ("泡泡浴", "catalog/泡泡浴"),
]
AD_MARK = ("[廣告]", "[广告]", "[AD]", "广告", "廣告")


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
        items, pagecount = self._fetch_list("index", 1, {})
        seen = set()
        dedup = []
        for x in items:
            c = x.get("code") or ""
            if c and c not in seen:
                seen.add(c)
                dedup.append(x)
        result["list"] = [self._vod(x) for x in dedup[:PAGE_SIZE]]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("tag/"):
            name = unquote(tid.split("/", 1)[1])
            items, pagecount = self._fetch_search(name, pg)
            return self._page([self._vod(x) for x in items], pg, pagecount)
        if tid.startswith("actor/") or tid.startswith("director/"):
            name = unquote(tid.split("/", 1)[1])
            items, pagecount = self._fetch_search(name, pg)
            return self._page([self._vod(x) for x in items], pg, pagecount)
        items, pagecount = self._fetch_list(tid, pg, extend)
        return self._page([self._vod(x) for x in items], pg, pagecount)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [it for resp in responses for it in (resp.get("list") or [])]
        return merged

    def _detail(self, vid):
        code = vid.split("/")[-1].replace(".html", "").strip()
        if not code:
            return {"list": [], "msg": "未找到此影片"}
        html = self._get_html(self._fix("/chs/video/%s.html" % quote(code, safe="")))
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        data = self._parse_detail(html, code)
        if not data:
            return {"list": [], "msg": "未找到此影片"}
        spcode = data.get("code") or code
        play_url = self._play_id(spcode)
        vod = {
            "vod_id": spcode,
            "vod_name": data.get("name") or spcode,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": data.get("year") or "",
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": "",
            "vod_actor": data.get("actor") or "",
            "vod_content": data.get("content") or "",
            "vod_play_from": "正片",
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items, pagecount = self._fetch_search(str(key or "").strip(), pg)
        return self._page([self._vod(x) for x in items], pg, pagecount)

    def playerContent(self, flag, id, vipFlags):
        spcode = str(id or "").strip()
        if not spcode:
            return {"parse": 0, "msg": "无法获取播放地址"}
        proxy_url = self._proxy_url({"type": "mp4", "url": spcode})
        if not proxy_url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": proxy_url,
            "header": self._string_map({"User-Agent": UA, "Referer": self.host + "/"}),
        }

    def liveContent(self, url):
        return "[]"

    def _proxy_url(self, params):
        if hasattr(self, "proxyUrl"):
            return self.proxyUrl(params, True)
        gp = getattr(self, "getProxyUrl", None)
        if gp is None:
            return ""
        try:
            import inspect
            names = list(inspect.signature(gp).parameters.keys())
        except Exception:
            names = ["params", "local"]
        if names and names[0] == "params":
            return gp(params, True)
        base = gp(True)
        if isinstance(params, dict) and params:
            qs = "&".join("%s=%s" % (k, quote(str(v))) for k, v in params.items())
            return base + ("&" + qs if qs else "")
        return base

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

    def _proxy_mp4(self, spcode):
        if not spcode:
            return [404, "text/plain", ""]
        player_html = self._get_html(
            self._fix("/player?s=" + quote(spcode, safe="")),
            headers={"User-Agent": PLAY_UA, "Referer": self._fix("/chs/video/%s.html" % quote(spcode, safe=""))},
        )
        if not player_html:
            return [404, "text/plain", ""]
        m = re.search(r"var\s+video_link\s*=\s*['\"]([^'\"]+)['\"]", player_html)
        if not m:
            return [404, "text/plain", "no video_link"]
        video_link = m.group(1)
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "stream"):
            try:
                resp = net.stream(video_link, {
                    "headers": {"User-Agent": PLAY_UA, "Referer": self.host + "/"},
                    "timeout": 15000,
                })
                if not resp:
                    return [404, "text/plain", ""]
                code = resp.get("code") or 200
                ct = resp.get("contentType") or resp.get("mime") or "video/mp4"
                stream = resp.get("stream")
                if stream is not None:
                    return [code, ct, stream, {}]
            except Exception:
                pass
        raw = self._get_bytes(video_link, headers={"User-Agent": PLAY_UA, "Referer": self.host + "/"})
        if raw is None:
            return [404, "text/plain", ""]
        return [200, "video/mp4", self._img_stream(raw), {}]


    def _classes(self):
        return [{"type_id": tid, "type_name": name} for name, tid in CATS]

    def _filters(self):
        return {}

    def _play_id(self, spcode):
        return "正片$%s" % spcode

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(str(name), safe=""))
        payload = json.dumps({"id": ident, "name": str(name), "type_flag": "0"},
                             ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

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

    def _page(self, items, pg, pagecount=None):
        try:
            page = max(1, int(pg))
        except (TypeError, ValueError):
            page = 1
        if pagecount is None:
            pagecount = page if len(items) < PAGE_SIZE else 9999
        return {
            "list": items,
            "page": page,
            "pagecount": int(pagecount) if pagecount else page,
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
            headers.setdefault("Accept", "*/*")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _get_html(self, url, **kw):
        resp = self._req(url, **kw)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return self._to_text(resp.get("content", ""))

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
                return None
        return None

    def _fix(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/") and self.host:
            return self.host.rstrip("/") + u
        return u

    def _parse_cards(self, html):
        if not html:
            return []
        try:
            from lxml import etree
        except Exception:
            return self._parse_cards_re(html)
        items = []
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_cards_re(html)
        for card in tree.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," thumbnail ")]'):
            try:
                item = self._parse_card(card)
                if item:
                    items.append(item)
            except Exception:
                continue
        return items

    def _parse_card(self, card):
        code = ""
        href_el = card.xpath('.//a[contains(@href,"/video/")]/@href')
        if href_el:
            href = str(href_el[0])
            m = re.search(r"/(?:chs/)?video/([^/\.]+)\.html", href)
            if m:
                code = m.group(1)
        if not code:
            sp = card.xpath('.//div[contains(@class,"video-card")]/@data-spcode')
            if sp:
                code = str(sp[0]).strip()
        if not code:
            return None
        title_el = card.xpath('.//div[contains(@class,"video-title")]/a')
        title = ""
        if title_el:
            title = "".join(title_el[0].itertext()).strip()
        title = title.replace("\xa0", " ").replace("&nbsp;", " ").strip()
        if not title:
            title = code
        if any(mk in title for mk in AD_MARK):
            return None
        pic = ""
        v = card.xpath('.//video[contains(@class,"preview-video")]/@style')
        if v:
            m = re.search(r"url\(['\"]?([^'\")]+)['\"]?\)", str(v[0]))
            if m:
                pic = m.group(1)
        if not pic:
            im = card.xpath('.//img[@class="video-cover"]/@src')
            if im:
                pic = str(im[0])
            else:
                im2 = card.xpath('.//img/@src')
                if im2:
                    pic = str(im2[0])
        pic = self._fix(pic)
        remarks = ""
        dur_el = card.xpath('.//span[contains(@class,"video-duration")]/text()')
        tag_el = card.xpath('.//span[contains(@class,"video-tag")]/text()')
        dur = "".join(dur_el).strip() if dur_el else ""
        tag = "".join(tag_el).strip() if tag_el else ""
        remarks = " ".join([x for x in (dur, tag) if x]).strip()
        date_el = card.xpath('.//div[contains(@class,"video-date")]/text()')
        date = "".join(date_el).strip() if date_el else ""
        return {
            "code": code,
            "name": title,
            "pic": pic,
            "remarks": remarks,
            "date": date,
        }

    def _parse_cards_re(self, html):
        items = []
        for m in re.finditer(r'<div class="thumbnail col">(.*?)</div>\s*</div>', html, re.S):
            block = m.group(0)
            item = self._parse_card_re(block)
            if item:
                items.append(item)
        return items

    def _parse_card_re(self, block):
        m = re.search(r'/chs/video/([^/\.]+)\.html', block)
        if not m:
            return None
        code = m.group(1)
        title_m = re.search(r'<div class="video-title[^"]*">\s*<a[^>]*>(.*?)</a>', block, re.S)
        title = re.sub(r'<[^>]+>', '', title_m.group(1)).replace("&nbsp;", " ").strip() if title_m else code
        if any(mk in title for mk in AD_MARK):
            return None
        pic = ""
        sm = re.search(r"url\(['\"]?([^'\")]+)['\"]?\)", block)
        if sm:
            pic = sm.group(1)
        dur = ""
        dm = re.search(r'<span class="video-duration">\s*([^<]+?)\s*</span>', block)
        if dm:
            dur = dm.group(1).strip()
        tag = ""
        tm = re.search(r'<span class="video-tag[^"]*">\s*([^<]+?)\s*</span>', block)
        if tm:
            tag = tm.group(1).strip()
        date = ""
        dm2 = re.search(r'<div class="video-date[^"]*">\s*([^<]+?)\s*</div>', block)
        if dm2:
            date = dm2.group(1).strip()
        return {
            "code": code,
            "name": title,
            "pic": self._fix(pic),
            "remarks": " ".join([x for x in (dur, tag) if x]).strip(),
            "date": date,
        }

    def _vod(self, item):
        item = item or {}
        return {
            "vod_id": item.get("code") or "",
            "vod_name": item.get("name") or item.get("code") or "",
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _cat_url(self, tid, pg):
        if tid == "index":
            return "/chs/index.html"
        if tid == "new":
            return "/chs/new.html?page=%d" % pg
        if tid == "hot":
            return "/chs/hot.html?page=%d" % pg
        if tid == "no-mosaic":
            return "/chs/no-mosaic.html?page=%d" % pg
        if tid.startswith("catalog/"):
            name = unquote(tid.split("/", 1)[1])
            return "/chs/catalog/%s.html?page=%d" % (quote(name, safe=""), pg)
        return ""

    def _fetch_list(self, tid, pg, extend):
        url = self._cat_url(tid, pg)
        if not url:
            return [], 1
        html = self._get_html(self._fix(url))
        if not html:
            return [], 1
        items = self._parse_cards(html)
        pagecount = self._get_pagecount(html)
        return items, pagecount

    def _fetch_search(self, key, pg):
        url = "/search?s=%s&page=%d" % (quote(str(key), safe=""), pg)
        html = self._get_html(self._fix(url))
        if not html:
            return [], 1
        return self._parse_cards(html), self._get_pagecount(html)

    def _get_pagecount(self, html):
        if not html:
            return 1
        nums = [int(p) for p in re.findall(r'[?&]page=(\d+)', html) if p != "0"]
        if nums:
            return max(nums)
        return 1

    def _parse_detail(self, html, code):
        try:
            from lxml import etree
        except Exception:
            return self._parse_detail_re(html, code)
        try:
            tree = etree.HTML(html)
        except Exception:
            return self._parse_detail_re(html, code)
        name = ""
        h1 = tree.xpath('//h1[contains(@class,"title")]')
        if h1:
            name = "".join(h1[0].itertext()).strip()
        pic = ""
        og = tree.xpath('//meta[@property="og:image"]/@content')
        if og:
            pic = str(og[0])
        if not pic:
            tw = tree.xpath('//meta[@name="twitter:image"]/@content')
            if tw:
                pic = str(tw[0])
        year = ""
        date = ""
        actor = ""
        content_parts = []
        for row in tree.xpath('//div[contains(@class,"detail-container")]//div[contains(@class,"text")]'):
            spans = row.xpath('.//span')
            if len(spans) >= 2:
                k = "".join(spans[0].itertext()).strip().rstrip(":")
                v = "".join(spans[1].itertext()).strip()
            else:
                txt = "".join(row.itertext()).strip()
                if ":" in txt:
                    k, v = txt.split(":", 1)
                    k, v = k.strip(), v.strip()
                else:
                    continue
            if k in ("番号", "编号"):
                content_parts.append("番号: %s" % v)
            elif k == "标题":
                content_parts.append("标题: %s" % v)
                if not name:
                    name = v
            elif k in ("上架日期", "日期"):
                date = v
                year = v[:4] if v[:4].isdigit() else ""
                content_parts.append("上架日期: %s" % v)
            elif k in ("演员", "女优", "主演"):
                actor = v
        tag_links = tree.xpath('//a[contains(@class,"hashtag_link") and contains(@class,"search-link")]')
        if not tag_links:
            tag_links = tree.xpath('//a[contains(@class,"hashtag_link") and contains(@href,"/search?s=")]')
        tags = []
        for tl in tag_links:
            t = "".join(tl.itertext()).strip()
            if t:
                tags.append(t)
        if tags:
            clickable_tags = " ".join(self._clickable("tag", t) for t in tags)
            content_parts.append("标签: " + clickable_tags)
        if not name:
            name = code
        return {
            "code": code,
            "name": name,
            "pic": self._fix(pic),
            "year": year,
            "area": "",
            "remarks": date,
            "actor": actor,
            "tags": tags,
            "content": "\n".join(content_parts),
        }

    def _parse_detail_re(self, html, code):
        name = ""
        m = re.search(r'<h1[^>]*class="title"[^>]*>(.*?)</h1>', html, re.S)
        if m:
            name = re.sub(r'<[^>]+>', '', m.group(1)).strip()
        pic = ""
        pm = re.search(r'<meta[^>]*property="og:image"[^>]*content="([^"]+)"', html)
        if pm:
            pic = pm.group(1)
        content_parts = []
        for m in re.finditer(r'<div class="text">\s*<span>([^<]+)</span>\s*<span>([^<]+)</span>', html):
            k = m.group(1).strip().rstrip(":")
            v = m.group(2).strip()
            if k in ("番号", "编号"):
                content_parts.append("番号: %s" % v)
            elif k == "标题":
                content_parts.append("标题: %s" % v)
                if not name:
                    name = v
            elif k in ("上架日期", "日期"):
                content_parts.append("上架日期: %s" % v)
        tags = []
        for m2 in re.finditer(r'<a[^>]*class="hashtag_link[^"]*search-link[^"]*"[^>]*href="/search\?s=[^"]*"[^>]*>([^<]+)</a>', html):
            t = m2.group(1).strip()
            if t:
                tags.append(t)
        if not tags:
            for m2 in re.finditer(r'<a[^>]*class="hashtag_link[^"]*"[^>]*href="/search\?s=[^"]*"[^>]*>([^<]+)</a>', html):
                t = m2.group(1).strip()
                if t:
                    tags.append(t)
        if tags:
            content_parts.append("标签: " + " ".join(self._clickable("tag", t) for t in tags))
        year = ""
        dm = re.search(r'<span>上架日期:</span>\s*<span>(\d{4})', html)
        if dm:
            year = dm.group(1)
        return {
            "code": code,
            "name": name or code,
            "pic": self._fix(pic),
            "year": year,
            "area": "",
            "remarks": "",
            "actor": "",
            "tags": tags,
            "content": "\n".join(content_parts),
        }
