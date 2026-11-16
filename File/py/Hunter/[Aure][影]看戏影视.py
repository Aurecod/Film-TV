# -*- coding: utf-8 -*-
# [看戏影视  更新于:2026-11-15 10:45]
import json
import re
import time
import threading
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

NAME = "看戏影视"
HOSTS = ["https://www.kanxiya.com"]
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 60
DEBUG = False

CLASSES = [
    ["1", "电影"], ["2", "电视剧"], ["3", "综艺"], ["4", "动漫"], ["21", "短剧"],
]

SUB_TYPES = {
    "1": [["5", "动作片"], ["6", "喜剧片"], ["7", "爱情片"], ["8", "科幻片"],
          ["9", "恐怖片"], ["10", "剧情片"], ["11", "战争片"]],
    "2": [["12", "国产剧"], ["13", "港台剧"], ["14", "欧美剧"], ["15", "日韩剧"],
          ["16", "海外剧"]],
    "21": [["22", "都市剧"], ["23", "穿越剧"], ["24", "古装剧"], ["25", "霸总剧"],
           ["26", "民国剧"], ["27", "反转剧"], ["28", "恋爱剧"], ["29", "脑洞剧"],
           ["30", "擦边剧"], ["31", "AI漫剧"]],
}

AREAS_FULL = ["大陆", "香港", "台湾", "美国", "法国", "英国", "日本", "韩国",
              "泰国", "印度", "西班牙", "加拿大", "俄罗斯", "新加坡", "其它"]
AREAS_SHORT = ["大陆", "香港", "美国", "台湾", "韩国", "日本"]
YEARS = ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018",
         "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010"]
LANGS_FULL = ["国语", "英语", "粤语", "韩语", "日语", "法语", "德语", "其它"]
LANGS_SHORT = ["国语", "英语", "粤语", "韩语", "日语"]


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
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("actor/") or tid.startswith("director/") or tid.startswith("tag/"):
            name = unquote(tid.split("/", 1)[1])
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
            play_from_parts = []
            play_url_parts = []
            for src in eps:
                lines = []
                for ep in src.get("eps") or []:
                    nm = self._safe_label(ep.get("name") or "播放")
                    u = ep.get("url") or ""
                    if u:
                        lines.append("%s$%s" % (nm, u))
                if lines:
                    play_from_parts.append(src.get("name") or "正片")
                    play_url_parts.append("#".join(lines))
            play_url = "$$$".join(play_url_parts)
            play_from = "$$$".join(play_from_parts) if play_from_parts else "正片"
        else:
            u = data.get("url") or ""
            play_url = "正片$%s" % u if u else ""
            play_from = data.get("source_name") or "正片"
        vod = {
            "vod_id": self._vod_id(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": self._clickable("director", data.get("director") or ""),
            "vod_actor": "、".join(self._clickable("actor", a) for a in data.get("actors") or []),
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
            "header": self._string_map({"User-Agent": UA, "Referer": self.host + "/"}),
        }

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        return [404, "text/plain", ""]

    def _proxy_url(self, params):
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

    def _classes(self):
        return [{"type_id": t, "type_name": n} for t, n in CLASSES]

    def _filters(self, classes):
        def _opt(label, key, vals, init="all"):
            return {
                "key": key, "name": label, "init": init,
                "value": [{"n": v, "v": v} for v in vals] + ([{"n": "全部", "v": "all"}] if init == "all" else []),
            }
        order = {"key": "order", "name": "排序", "init": "time",
                 "value": [{"n": "最新", "v": "time"}, {"n": "热门", "v": "hits"}]}
        out = {}
        for cid, _ in CLASSES:
            fl = []
            if cid in SUB_TYPES:
                fl.append({"key": "type", "name": "类型", "init": "all",
                           "value": [{"n": n, "v": v} for v, n in SUB_TYPES[cid]] + [{"n": "全部", "v": "all"}]})
            fl.append(_opt("地区", "area", AREAS_FULL if cid in ("1", "2") else AREAS_SHORT))
            fl.append(_opt("年份", "year", YEARS))
            if cid in ("1", "2", "21"):
                fl.append(_opt("语言", "lang", LANGS_FULL if cid in ("1", "2") else LANGS_SHORT))
            fl.append(order)
            out[cid] = fl
        return out

    def _home_items(self):
        html = self._get_html(self.host + "/")
        if not html:
            return []
        cards = self._parse_cards(html)
        seen = set()
        out = []
        for c in cards:
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            out.append(c)
        return out

    def _fetch_list(self, tid, pg, extend):
        t = self._extend_val(extend, "type", tid)
        area = self._extend_val(extend, "area", "")
        year = self._extend_val(extend, "year", "")
        lang = self._extend_val(extend, "lang", "")
        order = self._extend_val(extend, "order", "time")
        if order == "hits":
            order_slot = "hits"
        else:
            order_slot = ""
        page_slot = str(pg) if pg > 1 else ""
        slots = [str(t), quote(area, safe=""), order_slot, "", quote(lang, safe=""),
                 "", "", "", page_slot, "", "", year]
        url = self.host + "/tags/" + "-".join(slots) + ".html"
        html = self._get_html(url)
        if not html:
            return []
        return self._parse_cards(html)

    def _parse_cards(self, html):
        from lxml import etree
        if not html:
            return []
        try:
            tree = etree.HTML(html)
        except Exception:
            return []
        out = []
        for card in tree.xpath('//div[contains(concat(" ", normalize-space(@class), " "), " stui-vodlist__box ")]'):
            a = card.xpath('.//a[starts-with(@href,"/post/")]')
            if not a:
                continue
            href = a[0].get("href", "")
            m = re.search(r"/post/(\d+)\.html", href)
            if not m:
                continue
            vid = m.group(1)
            name = ""
            t = card.xpath('.//h4[contains(@class,"title")]//a')
            if t:
                name = "".join(t[0].itertext()).strip()
            if not name:
                name = a[0].get("title", "") or ""
            pic = a[0].get("data-original") or a[0].get("data-src") or a[0].get("src") or ""
            remarks = ""
            pr = card.xpath('.//span[contains(@class,"pic-text")]')
            if pr:
                remarks = "".join(pr[0].itertext()).strip()
            if not remarks:
                sc = card.xpath('.//span[contains(@class,"score")]')
                if sc:
                    remarks = "".join(sc[0].itertext()).strip()
            out.append({"id": vid, "name": name, "pic": pic, "remarks": remarks})
        return out

    def _fetch_detail(self, vid):
        html = self._get_html(self.host + "/post/%s.html" % vid)
        if not html or "提示信息" in html[:200]:
            return {}
        from lxml import etree
        try:
            tree = etree.HTML(html)
        except Exception:
            return {}
        name = vid
        h1 = tree.xpath('//div[contains(@class,"stui-content__detail")]//h1[contains(@class,"title")]')
        if not h1:
            h1 = tree.xpath('//h1[contains(@class,"title")]')
        if h1:
            name = "".join(h1[0].itertext()).strip() or vid
        pic = ""
        og = re.search(r'og:image" content="([^"]+)"', html)
        if og:
            pic = og.group(1)
        else:
            img = tree.xpath('//div[contains(@class,"stui-content__thumb")]//img')
            if img:
                pic = img[0].get("data-original") or img[0].get("src") or img[0].get("data-src") or ""
        year = area = remarks = director = ""
        category = ""
        rows = tree.xpath('//div[contains(@class,"stui-content__detail")]//p[contains(@class,"data")]')
        for row in rows:
            lb = "".join(row.xpath('.//span[contains(@class,"data2")]//text()')).strip()
            if not lb:
                continue
            full = "".join(row.itertext()).strip()
            val = full.replace(lb, "", 1).strip()
            if lb.startswith("状态"):
                remarks = val
            elif lb.startswith("年份"):
                year = val
            elif lb.startswith("类型"):
                a = row.xpath('.//a')
                category = "".join(a[0].itertext()).strip() if a else val
            elif lb.startswith("地区"):
                area = val
            elif lb.startswith("导演"):
                a = row.xpath('.//a')
                director = "".join(a[0].itertext()).strip() if a else val
        actors = []
        desc = ""
        for row in tree.xpath('//div[contains(@class,"stui-content__detail")]//p[contains(@class,"desc")]'):
            lb = "".join(row.xpath('.//span[contains(@class,"data2")]//text()')).strip()
            if lb.startswith("演员"):
                for a in row.xpath('.//a'):
                    txt = "".join(a.itertext()).strip()
                    if txt:
                        actors.append(txt)
            elif lb.startswith("剧情"):
                dc = row.xpath('.//span[contains(@class,"detail-content")]')
                if dc:
                    desc = "".join(dc[0].itertext()).strip()
        if not desc:
            ds = tree.xpath('//div[contains(@class,"stui-content__detail")]//span[contains(@class,"detail-sketch")]')
            if ds:
                desc = "".join(ds[0].itertext()).strip()
        sources = []
        for head in tree.xpath('//div[contains(concat(" ", normalize-space(@class), " "), " stui-vodlist__head ")]'):
            h4 = head.xpath('.//h4')
            if not h4:
                continue
            src_name = "".join(h4[0].itertext()).strip() or "正片"
            eps = []
            seen = set()
            for a in head.xpath('.//ul[contains(@class,"stui-content__playlist")]//a'):
                href = a.get("href", "")
                if href in seen:
                    continue
                seen.add(href)
                ep_name = "".join(a.itertext()).strip() or "播放"
                eps.append({"name": ep_name, "url": self._abs_url(href)})
            if eps:
                sources.append({"name": src_name, "eps": eps})
        if not sources:
            eps = []
            seen = set()
            for a in tree.xpath('//a[starts-with(@href,"/play/%s-")]' % vid):
                href = a.get("href", "")
                if href in seen:
                    continue
                seen.add(href)
                ep_name = "".join(a.itertext()).strip() or "播放"
                eps.append({"name": ep_name, "url": self._abs_url(href)})
            if eps:
                sources.append({"name": "正片", "eps": eps})
        return {
            "name": name, "pic": pic, "category": category, "year": year,
            "area": area, "remarks": remarks, "director": director,
            "actors": actors, "description": desc, "episodes": sources,
            "source_name": "",
        }

    def _fetch_search(self, keyword, pg):
        if not keyword:
            return []
        if pg <= 1:
            url = self.host + "/search/%s-------------.html" % quote(keyword)
        else:
            url = self.host + "/search/%s----------%s---.html" % (quote(keyword), pg)
        html = self._get_html(url)
        if not html:
            return []
        return self._parse_cards(html)

    def _fetch_play(self, play_id):
        if not play_id:
            return ""
        if play_id.startswith("http"):
            url = play_id
        else:
            url = self._abs_url(play_id)
        html = self._get_html(url, headers={"Referer": self.host + "/"})
        if not html:
            return ""
        i = html.find("var player_data=")
        if i >= 0:
            j = html.find("</script>", i)
            seg = html[i + len("var player_data="):j].rstrip().rstrip(";").strip()
            try:
                d = json.loads(seg)
                u = d.get("url")
                if u:
                    return u
            except Exception:
                pass
        return self._extract_m3u8(html)

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": item.get("pic") or item.get("cover") or item.get("vod_pic") or "",
            "vod_remarks": item.get("remarks") or item.get("duration") or "",
        }

    def _vod_id(self, site_id):
        return str(site_id)

    def _abs_url(self, u):
        if u.startswith("http"):
            return u
        return self.host + "/" + u.lstrip("/")

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps(
            {"id": ident, "name": name, "type_flag": "0"},
            ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _string_map(self, value):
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

    def _extend_val(self, extend, key, default=""):
        v = extend.get(key) if isinstance(extend, dict) else None
        if v is None:
            return default
        v = str(v).strip()
        if v in ("", "all", default):
            return default
        return v

    def _extract_m3u8(self, html):
        if not html:
            return ""
        patterns = [
            r'var\s+now\s*=\s*["\']([^"\']+)["\']',
            r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'var\s+playurl\s*=\s*["\']([^"\']+)["\']',
            r'(https?://[^\s"\']+\.m3u8[^\s"\']*)',
            r'(https?://[^\s"\']+\.mp4[^\s"\']*)',
        ]
        for p in patterns:
            m = re.search(p, html)
            if m:
                val = m.group(1)
                if "{" in val:
                    m2 = re.search(r'"(?:url|play_url|m3u8)"\s*:\s*"(https?://[^"]+)"', val)
                    if m2:
                        return m2.group(1)
                    m3 = re.search(r'(https?://[^"\s]+\.m3u8[^"\s]*)', val)
                    return m3.group(1) if m3 else ""
                return val
        return ""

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
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "callTimeout", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                return resp or {}
            except Exception:
                return {}
        fetch = getattr(self, "fetch", None)
        if fetch is not None and callable(fetch):
            try:
                headers = dict(kw.get("headers") or {})
                timeout = (kw.get("timeout") or 15000) / 1000.0
                rsp = fetch(url, headers=headers, timeout=timeout)
                if kw.get("buffer") == 3:
                    content = rsp.content
                else:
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
            params = kw.get("params")
            if params:
                sep = "&" if "?" in url else "?"
                url = url + sep + "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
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
