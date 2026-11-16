# -*- coding: utf-8 -*-
# [影]6080影院  更新于:2026-11-15 06:20]
import json
import re
import time
import threading
import urllib.request
import urllib.error
import ssl
import gzip
import zlib
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "6080影院"
HOSTS = ["https://hh-port.cn"]
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
PAGE_SIZE = 36
CACHE_TTL = 300
DEBUG = False

CLASSES = [
    ("1", "电影"),
    ("2", "电视剧"),
    ("25", "短剧"),
    ("4", "动漫"),
    ("3", "综艺"),
    ("26", "AI漫剧"),
]
# 子分类（片库类型）→ 主分类的类型筛选（2026-11-14 约定：只留主分类，子分类做筛选）
SUBS = {
    "1": [("5", "动作片"), ("6", "爱情片"), ("7", "科幻片"), ("8", "恐怖片"),
          ("9", "战争片"), ("10", "喜剧片"), ("11", "纪录片"), ("12", "剧情片"), ("35", "伦理剧")],
    "2": [("13", "大陆剧"), ("14", "港台剧"), ("15", "欧美剧"), ("16", "日韩剧")],
    "25": [("27", "古装仙侠"), ("28", "都市脑洞"), ("29", "闪婚离婚"), ("30", "女恋总裁"),
           ("31", "反转爽文"), ("32", "现代言情"), ("33", "穿越年代"), ("34", "重生民国")],
}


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
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "不支持此操作"}

    def homeContent(self, filter):
        classes = [{"type_id": t, "type_name": n} for t, n in CLASSES]
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters()
        result["list"] = [self._to_vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def _to_vod(self, item):
        item = item or {}
        return {
            "vod_id": str(item.get("id") or item.get("vod_id") or ""),
            "vod_name": item.get("name") or item.get("title") or "",
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        t = extend.get("type")
        if not t or t == "all":
            t = tid
        items = self._fetch_list(t, pg, extend)
        return {
            "list": [self._to_vod(x) for x in items],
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
        play_url = data.get("play_url") or ""
        play_from = data.get("play_from") or "正片"
        vod = {
            "vod_id": str(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": self._clickable("director", data.get("director") or ""),
            "vod_actor": data.get("actor") or "",
            "vod_content": data.get("description") or "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        return {"list": [], "page": self._int(pg, 1), "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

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

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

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

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = f"{kind}/{quote(name, safe='')}"
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"},
                             ensure_ascii=False, separators=(",", ":"))
        return f"[a=cr:{payload}/]{name}[/a]"

    def _req(self, url, **kw):
        net = getattr(self, 'net', None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                if isinstance(resp, dict):
                    return resp
                if isinstance(resp, str):
                    return {"code": 200, "content": resp, "headers": {}, "error": None}
                return {"code": 200, "content": resp, "headers": {}, "error": None}
            except Exception:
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
        if not r:
            return ""
        c = r.get("content", b"")
        if isinstance(c, (bytes, bytearray)):
            return c.decode("utf-8", "replace")
        return str(c)

    def _xpath(self, html, expr):
        try:
            from lxml import etree
            if hasattr(html, 'xpath'):
                return html.xpath(expr)
            tree = etree.HTML(html)
            return tree.xpath(expr)
        except Exception:
            return []

    def _filters(self):
        filters = {}
        for tid, _ in CLASSES:
            subs = SUBS.get(tid, [])
            if not subs:
                continue
            filters[tid] = [{"key": "type", "name": "类型", "init": "all",
                             "value": [{"n": "全部", "v": "all"}] + [{"n": n, "v": t} for t, n in subs]}]
        return filters

    def _home_items(self):
        html = self._get_html(self.host + "/")
        items = self._parse_cards(html)
        seen = set()
        out = []
        for it in items:
            vid = it.get("id") or ""
            if vid and vid not in seen:
                seen.add(vid)
                out.append(it)
        return out[:PAGE_SIZE * 6]

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        cards = self._xpath(html, '//div[contains(concat(" ", normalize-space(@class), " "), " module-item ")]')
        cards = [c for c in cards if "module-items" not in (c.get("class") or "")]
        for card in cards:
            try:
                a = self._xpath(card, './/a[contains(@class,"module-item-title")]')
                if not a:
                    a = self._xpath(card, './/a[contains(@class,"video-name")]')
                if not a:
                    continue
                a0 = a[0]
                href = a0.get("href") or ""
                title = a0.get("title") or ""
                if not title:
                    title = "".join(a0.itertext()).strip() if hasattr(a0, 'itertext') else ""
                m = re.search(r"/movie/(\d+)\.html", href)
                if not m:
                    continue
                vid = m.group(1)
                pic = ""
                imgs = self._xpath(card, './/img')
                if imgs:
                    for k in ("data-src", "data-original", "src"):
                        v = imgs[0].get(k)
                        if v and "loading" not in v:
                            pic = v
                            break
                remarks = ""
                texts = self._xpath(card, './/div[contains(@class,"module-item-text")]')
                if texts:
                    remarks = "".join(texts[0].itertext()).strip() if hasattr(texts[0], 'itertext') else ""
                items.append({"id": vid, "name": title, "pic": pic, "remarks": remarks})
            except Exception:
                continue
        return items

    def _fetch_list(self, tid, pg, extend):
        if pg <= 1:
            url = f"{self.host}/frim/{tid}.html"
        else:
            url = f"{self.host}/frim/{tid}-{pg}.html"
        html = self._get_html(url)
        return self._parse_cards(html)

    def _fetch_detail(self, vid):
        html = self._get_html(f"{self.host}/movie/{vid}.html")
        if not html or "提示信息" in html[:200]:
            return {}
        d = {}
        t = self._xpath(html, '//h1[contains(@class,"page-title")]//text()')
        if not t:
            t = self._xpath(html, '//h1//text()')
        d["name"] = "".join(t).strip() if t else vid
        pic = ""
        m = re.search(r'og:image" content="([^"]+)"', html)
        if m:
            pic = m.group(1)
        else:
            imgs = self._xpath(html, '//div[contains(@class,"video-cover")]//img')
            if imgs:
                for k in ("data-src", "src"):
                    v = imgs[0].get(k)
                    if v:
                        pic = v
                        break
        d["pic"] = pic
        cat = ""
        tags = self._xpath(html, '//div[contains(@class,"video-info-aux")]//a[contains(@class,"tag-link")]')
        if tags:
            txt = "".join(tags[0].itertext()).strip() if hasattr(tags[0], 'itertext') else ""
            cat = txt
        d["category"] = cat
        year = area = ""
        aux = self._xpath(html, '//div[contains(@class,"video-info-aux")]//span[@itemprop="contentLocation"]//text()')
        if len(aux) >= 1:
            year = "".join(aux[0]).strip()
        if len(aux) >= 2:
            area = "".join(aux[1]).strip()
        d["year"] = year
        d["area"] = area
        score = ""
        score_nodes = self._xpath(html, '//div[contains(@class,"video-info-aux")]//a[contains(@class,"tag-link")]')
        for sn in score_nodes:
            txt = "".join(sn.itertext()).strip() if hasattr(sn, 'itertext') else ""
            if "豆瓣" in txt or "分" in txt:
                score = txt
                break
        director = ""
        di = self._xpath(html, '//div[contains(@class,"video-info-items")][.//span[contains(text(),"导演")]]//a//text()')
        if di:
            director = "".join(di).strip()
        d["director"] = director
        actor = ""
        ai = self._xpath(html, '//div[contains(@class,"video-info-items")][.//span[contains(text(),"主演")]]//a//text()')
        if ai:
            actor = "、".join(x.strip() for x in ai if x.strip())
        d["actor"] = actor
        desc = ""
        dc = self._xpath(html, '//div[contains(@class,"video-info-content")]//text()')
        if dc:
            desc = "".join(dc).strip()
        d["description"] = desc
        remarks = ""
        if score:
            remarks = score
        d["remarks"] = remarks
        play_from = ""
        play_url = ""
        lines = self._xpath(html, '//dl[contains(@class,"tab2")]')
        if lines:
            dl = lines[0]
            spans = self._xpath(dl, './/dt[contains(@class,"tabt3")]//span')
            line_names = []
            for sp in spans:
                b = self._xpath(sp, './/b//text()')
                nm = "".join(b).strip() if b else (sp.get("id") or "")
                line_names.append(nm)
            dds = self._xpath(dl, './/dd')
            line_urls = []
            for dd in dds:
                eps = []
                lis = self._xpath(dd, './/ul[contains(@class,"ulNumList")]//a')
                for a in lis:
                    href = a.get("href") or ""
                    name = a.get("title") or "".join(a.itertext()).strip() if hasattr(a, 'itertext') else ""
                    if not name:
                        name = "".join(a.itertext()).strip() if hasattr(a, 'itertext') else ""
                    if href:
                        eps.append(f"{name}${self._abs_url(href)}")
                line_urls.append("#".join(eps))
            if line_names and line_urls:
                play_from = "$$$".join(line_names)
                play_url = "$$$".join(line_urls)
        if play_url:
            d["play_from"] = play_from
            d["play_url"] = play_url
            return d
        pl = re.search(r'/play/(\d+)-(\d+)-(\d+)\.html', html)
        if pl:
            d["play_from"] = "正片"
            d["play_url"] = f"正片${self._abs_url(pl.group(0))}"
        return d

    def _abs_url(self, u):
        if u.startswith("http"):
            return u
        return self.host + "/" + u.lstrip("/")

    def _fetch_play(self, play_id):
        url = play_id
        if not url.startswith("http"):
            url = self._abs_url(url)
        html = self._get_html(url, headers={"Referer": self.host + "/"})
        m = re.search(r'var\s+now="([^"]+)"', html)
        if m:
            return m.group(1)
        m = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html)
        if m:
            return m.group(1)
        return ""
