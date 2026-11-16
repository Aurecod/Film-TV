# -*- coding: utf-8 -*-
# [8x8x¹⁸  更新于:2026-11-12 22:20]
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

NAME = "8x8x"
RELEASE_HOSTS = ["https://8x8x.com"]
FALLBACK_MIRRORS = ["87ur5z9.23sjra2b.com", "ak0uu9.9yb8fhm6j.com", "95byv6.mam2ryw6.com", "dp541hq9.5b956pw7n.com"]
BODY_ROOT_FALLBACK = "/dt8ukq/"
IMG_HOST_FALLBACK = "https://2g6qgwpx.9zbtan36.com"
UA = "Mozilla/5.0 (Linux; Android 13; Pixel) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 120
DEBUG = False
VOD_ID_PREFIX = ""


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.name = NAME
        self.hosts = list(FALLBACK_MIRRORS)
        self.host = self.hosts[0]
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self._base_url = None
        self._mirror = None
        self._img_host = IMG_HOST_FALLBACK
        self._discovered = []
        self._classes_cache = None
        self._classes_time = 0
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
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif extend:
            try:
                cfg = json.loads(extend)
            except Exception:
                cfg = {}
        if not isinstance(cfg, dict):
            return
        site = (cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
        if site and site not in RELEASE_HOSTS:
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

    def _discover_mirrors(self):
        if self._discovered:
            return self._discovered
        found = []
        for rp in RELEASE_HOSTS:
            try:
                html = self._get_html(rp + "/")
                if not html:
                    continue
                for m in re.finditer(r'href="(https?://[^"]+)"', html):
                    u = m.group(1)
                    h = re.sub(r"^https?://", "", u).split("/")[0]
                    if h and h not in RELEASE_HOSTS and h not in found and "." in h:
                        found.append(h)
            except Exception:
                continue
        self._discovered = found
        return found

    def _candidate_mirrors(self):
        disc = self._discover_mirrors()
        out = []
        for m in disc + list(FALLBACK_MIRRORS):
            if m not in out:
                out.append(m)
        if self._mirror in out:
            out.remove(self._mirror)
            out.insert(0, self._mirror)
        return out

    def _extract_body_root(self, html):
        m = re.search(r'data-body-url=([^ >]+)', html or "")
        if m:
            v = m.group(1).strip().strip('"')
            if v.startswith("/"):
                return v.rstrip("/") + "/"
        return BODY_ROOT_FALLBACK

    def _extract_img_host(self, html):
        m = re.search(r'window\.picUrl=function\(e\)\{var t="([^"]*)"', html or "")
        if m and m.group(1):
            return m.group(1).rstrip("/")
        return IMG_HOST_FALLBACK

    def _base(self):
        if self._base_url:
            return self._base_url
        for m in self._candidate_mirrors():
            try:
                root = self._get_html("https://" + m + "/")
                body = self._extract_body_root(root)
                base = "https://" + m + body
                home = self._get_html(base)
                if home and re.search(r'class="card group"', home):
                    self._base_url = base
                    self._mirror = m
                    self._img_host = self._extract_img_host(home)
                    if m not in self.hosts:
                        self.hosts.insert(0, m)
                    self.host = m
                    return base
            except Exception:
                continue
        self._base_url = "https://" + FALLBACK_MIRRORS[0] + BODY_ROOT_FALLBACK
        self._mirror = FALLBACK_MIRRORS[0]
        return self._base_url

    def _mirror_host(self):
        if not self._mirror:
            self._base()
        return self._mirror or FALLBACK_MIRRORS[0]

    def _pic_full(self, litpic):
        if not litpic:
            return ""
        litpic = litpic.strip().strip('"')
        if re.match(r"^https?://", litpic):
            return litpic
        return self._img_host + "/" + litpic.lstrip("/")

    def _fetch_categories(self):
        if self._classes_cache and time.time() - self._classes_time < CACHE_TTL:
            return self._classes_cache
        home = self._get_html(self._base())
        cats = []
        for m in re.finditer(r'<a href=/category/(\d+)/ class=menu-item[^>]*>([^<]+)</a>', home or ""):
            cats.append({"id": m.group(1), "name": m.group(2).strip()})
        if not cats:
            cats = [{"id": str(i), "name": n} for i, n in enumerate(["大陆", "日韩", "欧美", "动漫", "三级"], 1)]
        self._classes_cache = cats
        self._classes_time = time.time()
        return cats

    def _fetch_tags(self):
        hit = self._cache.get("__tags")
        if hit and time.time() - self._cache_time.get("__tags", 0) < CACHE_TTL:
            return hit
        home = self._get_html(self._base())
        tags = []
        seen = set()
        for m in re.finditer(r'<a href=/tags/([^ >]+) class=menu-item-sub[^>]*>([^<]+)</a>', home or ""):
            slug = unquote(m.group(1)).strip("/")
            name = m.group(2).strip()
            if slug and name and slug not in seen:
                seen.add(slug)
                tags.append({"slug": slug, "name": name})
        with self._lock:
            self._cache["__tags"] = tags
            self._cache_time["__tags"] = time.time()
        return tags

    CARD_RE = re.compile(r'<a[^>]*href=["\']?/vd/(\d+)/["\']?[^>]*class=["\']?card group["\']?[^>]*>(.*?)</a>', re.S)

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        for m in self.CARD_RE.finditer(html):
            vid = m.group(1)
            inner = m.group(2)
            tm = re.search(r'<div class=card-title>([^<]+)</div>', inner)
            title = re.sub(r"<[^>]+>", "", tm.group(1)).strip() if tm else vid
            pm = re.search(r'<img[^>]*(?:data-src|src)=([^ >]+)', inner)
            pic = pm.group(1).strip().strip('"') if pm else ""
            if pic:
                pic = self._pic_full(pic)
            items.append({"id": vid, "name": title, "pic": pic})
        return items

    def _pagecount(self, html):
        m = re.search(r"第 \d+ / (\d+) 页", html or "")
        if m:
            try:
                return max(1, int(m.group(1)))
            except Exception:
                pass
        return 9999

    def _page_items(self, items, pg, pagecount=None):
        try:
            pg = max(1, int(pg))
        except (TypeError, ValueError):
            pg = 1
        if pagecount is None:
            pagecount = 9999
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": pagecount * PAGE_SIZE,
        }

    def _fetch_list(self, tid, pg):
        pg = max(1, int(pg))
        base = self._base()
        if tid.startswith("tag/"):
            slug = unquote(tid.replace("tag/", "", 1)).strip("/")
            url = base + "tags/" + quote(slug, safe="") + "/"
            if pg > 1:
                url = base + "tags/" + quote(slug, safe="") + "/page/%d/" % pg
            html = self._get_html(url)
            return self._parse_cards(html), self._pagecount(html)
        tid = str(tid).strip("/")
        url = base + "category/" + tid + "/"
        if pg > 1:
            url = base + "category/" + tid + "/page/%d/" % pg
        html = self._get_html(url)
        return self._parse_cards(html), self._pagecount(html)

    def _parse_detail(self, html, vid):
        data = {"id": vid}
        m = re.search(r'<div class="text-lg font-bold mb-2">([^<]+)</div>', html)
        if not m:
            m = re.search(r"<title>([^<]+)</title>", html)
            name = re.sub(r"\s*-\s*8x8x\s*$", "", m.group(1)).strip() if m else vid
        else:
            name = m.group(1).strip()
        data["name"] = name
        m = re.search(r'data-litpic=([^ >]+)', html)
        if not m:
            m = re.search(r'data-poster=([^ >]+)', html)
        pic = m.group(1).strip().strip('"') if m else ""
        data["pic"] = self._pic_full(pic)
        m = re.search(r'data-m3u8=([^ >]+)', html)
        data["m3u8"] = m.group(1).strip() if m else ""
        routes = []
        for i in (1, 2, 3):
            r = re.search(r"data-route%d=([^ >]+)" % i, html)
            if r:
                routes.append(r.group(1).strip())
        data["routes"] = routes
        cat = ""
        tags = []
        for m in re.finditer(r'<a href=(/category/[^ >]+|/tags/[^ >]+) class=tag-badge>([^<]+)</a>', html):
            href, txt = m.group(1), m.group(2).strip()
            if "/category/" in href:
                cat = txt
            elif "/tags/" in href and txt not in tags:
                tags.append(txt)
        data["category"] = cat
        data["tags"] = tags
        m = re.search(r'<meta name=description content=([^>]*)>', html)
        desc = m.group(1).strip().strip('"') if m else ""
        if desc.startswith("在线观看"):
            extra = "、".join(tags) if tags else cat
            if extra:
                desc = "分类：" + extra
        data["description"] = desc
        return data

    def _fetch_detail(self, vid):
        base = self._base()
        url = base + "vd/" + str(vid) + "/"
        html = self._get_html(url)
        if not html:
            return None
        return self._parse_detail(html, vid)

    def _fetch_search(self, keyword, pg):
        pg = max(1, int(pg))
        mirror = self._mirror_host()
        api = "https://" + mirror + "/api/search/video?keyword=" + quote(keyword, safe="") + "&page=%d" % pg
        data = self._get_json(api)
        d = data.get("data") or {}
        items = []
        for it in d.get("list") or []:
            items.append({
                "id": str(it.get("id") or ""),
                "name": it.get("title") or "",
                "pic": self._pic_full(it.get("litpic") or ""),
            })
        pc = d.get("total_pages") or 0
        if not pc and d.get("total"):
            pc = (int(d["total"]) + PAGE_SIZE - 1) // PAGE_SIZE
        return items, max(1, int(pc or 1))

    def _fetch_play(self, pid):
        return str(pid or "")

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def _classes(self):
        cats = self._fetch_categories()
        arr = []
        for c in cats:
            arr.append({"type_id": str(c["id"]), "type_name": c["name"]})
        arr.append({"type_id": "folder/tag/_", "type_name": "🗂️标签"})
        return arr

    def _filters(self, classes):
        return {}

    def _home_items(self):
        hit = self._cache.get("__home")
        if hit and time.time() - self._cache_time.get("__home", 0) < CACHE_TTL:
            return hit
        html = self._get_html(self._base())
        items = []
        for m in re.finditer(r'<div class=home-section><div class=section-title>[^<]+</div>(.*?)(?=<div class=home-section>|</div></div></body>|bg-gray-900 border-t)', html or "", re.S):
            body = m.group(1)
            cards = self._parse_cards(body)
            for c in cards:
                if c["id"] not in [x["id"] for x in items]:
                    items.append(c)
        with self._lock:
            self._cache["__home"] = items
            self._cache_time["__home"] = time.time()
        return items

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = str(tid or "")
        if tid.startswith("folder/"):
            parts = tid.split("/", 2)
            f_type = parts[1] if len(parts) > 1 else ""
            f_value = unquote(parts[2]) if len(parts) > 2 else ""
            if f_type == "tag" and (not f_value or f_value == "_"):
                tags = self._fetch_tags()
                items = []
                for t in tags:
                    items.append({
                        "vod_id": self._vod_id("tag/" + t["slug"]),
                        "vod_name": t["name"],
                        "vod_pic": "",
                        "vod_remarks": "",
                        "vod_tag": "folder",
                    })
                return {"list": items, "page": 1, "pagecount": 1, "limit": PAGE_SIZE, "total": len(items)}
            if f_type == "tag":
                items, pc = self._fetch_list("tag/" + f_value, pg)
                return self._page_items([self._vod(x) for x in items], pg, pc)
            return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if tid.startswith("tag/"):
            items, pc = self._fetch_list(tid, pg)
            return self._page_items([self._vod(x) for x in items], pg, pc)
        if tid.startswith("actor/") or tid.startswith("director/"):
            name = unquote(tid.split("/", 1)[1])
            items, pc = self._fetch_search(name, pg)
            return self._page_items([self._vod(x) for x in items], pg, pc)
        items, pc = self._fetch_list(tid, pg)
        return self._page_items([self._vod(x) for x in items], pg, pc)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for r in responses for item in (r.get("list") or [])]
        return merged

    def _detail(self, vid):
        data = self._fetch_detail(vid)
        if not data:
            return {"list": [], "msg": "未找到此影片"}
        m3u8 = data.get("m3u8") or ""
        routes = data.get("routes") or []
        froms = []
        urls = []
        for i, r in enumerate(routes, 1):
            if m3u8 and r:
                froms.append("线路%d" % i)
                urls.append("正片$" + r + m3u8)
        if not urls:
            return {"list": [], "msg": "未找到播放地址"}
        vod = {
            "vod_id": self._vod_id(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": "",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": data.get("description") or "",
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items, pc = self._fetch_search(str(key or "").strip(), pg)
        return self._page_items([self._vod(x) for x in items], pg, pc)

    def playerContent(self, flag, id, vipFlags):
        url = self._fetch_play(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA, "Referer": self._mirror_host() + "/"}),
        }

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        return [404, "text/plain", ""]

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _vod_id(self, sid):
        return sid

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
                resp = self._resp_dict(net.req(url, opts))
                if not resp.get("error") and 200 <= (resp.get("code") or 0) < 300:
                    return resp
            except Exception:
                pass
        fetch = getattr(self, "fetch", None)
        if fetch is not None and callable(fetch):
            try:
                headers = dict(kw.get("headers") or {})
                timeout = (kw.get("timeout") or 15000) / 1000.0
                rsp = fetch(url, headers=headers, timeout=timeout)
                content = rsp.text if hasattr(rsp, "text") else rsp.content
                return {"code": getattr(rsp, "status_code", 200), "content": content,
                        "headers": dict(getattr(rsp, "headers", {}) or {}), "error": None}
            except Exception:
                pass
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            data = None
            method = (kw.get("method") or "GET").upper()
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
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
        return resp.get("content", "")

    def _get_json(self, url, **kw):
        try:
            text = self._get_html(url, **kw)
            return json.loads(text) if text else {}
        except Exception:
            return {}
