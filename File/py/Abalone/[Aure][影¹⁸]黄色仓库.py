# -*- coding: utf-8 -*-
# [黄色仓库¹⁸  更新于:2026-11-15 06:20]
import json
import re
import time
import threading
import base64
from urllib.parse import quote, unquote
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "黄色仓库"
HOST = "https://www.hsck.mx"
UA = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 10
CACHE_TTL = 60

CATS = [
    ("t1", "视频一区", 1, 0),
    ("t2", "视频二区", 2, 0),
    ("t3", "视频三区", 3, 0),
    ("t4", "视频四区", 4, 0),
]
# 二级分类（区类型）→ 主区的类型筛选（2026-11-14 约定：只留主分类，子分类做筛选）
SUBS = {
    "t1": [("t1c39", "日韩无码"), ("t1c40", "国产精品"), ("t1c41", "日韩精品"), ("t1c42", "欧美精品"),
           ("t1c43", "动漫精品"), ("t1c44", "自拍偷拍"), ("t1c45", "伦理影片")],
    "t2": [("t2c46", "巨乳系列"), ("t2c47", "颜射系列"), ("t2c48", "口交视频"), ("t2c49", "自慰系列"),
           ("t2c50", "教师学生"), ("t2c51", "大秀视频"), ("t2c52", "明星换脸")],
    "t3": [("t3c53", "中文字幕"), ("t3c54", "人妻系列"), ("t3c55", "制服诱惑"), ("t3c56", "强奸乱伦"),
           ("t3c57", "AV明星"), ("t3c58", "SM重味"), ("t3c59", "AV解说")],
    "t4": [("t4c60", "黑料网曝"), ("t4c61", "精品探花"), ("t4c62", "精品网红"), ("t4c63", "反差母狗"),
           ("t4c64", "颜值正义"), ("t4c65", "熟女少妇"), ("t4c66", "国产传媒")],
}

CAT_MAP = {}
for _tid, _nm, _t, _c in CATS:
    CAT_MAP[_tid] = (_t, _c)
for _pid, _subs in SUBS.items():
    for _sid, _sn in _subs:
        try:
            CAT_MAP[_sid] = (int(_sid[1]), int(_sid.split("c", 1)[1]))
        except Exception:
            CAT_MAP[_sid] = CAT_MAP[_pid]


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.host = HOST
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self.options = {}

    def init(self, extend=""):
        try:
            super().init(extend)
        except Exception:
            pass
        cfg = extend if isinstance(extend, dict) else (json.loads(extend) if extend else {})
        if isinstance(cfg, dict):
            site = (cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
            if site:
                self.host = site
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

    @staticmethod
    def _text(el):
        if el is None:
            return ""
        try:
            return "".join(el.itertext()).strip()
        except Exception:
            return ""

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d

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
                return self._resp_dict(net.req(url, opts))
            except Exception:
                return {}
        fetch = getattr(self, "fetch", None)
        if fetch is not None and callable(fetch):
            try:
                rsp = fetch(url, headers=kw.get("headers") or {}, timeout=(kw.get("timeout") or 15000) / 1000.0)
                content = rsp.text if hasattr(rsp, "text") else rsp.content
                return {"code": getattr(rsp, "status_code", 200), "content": content, "headers": {}, "error": None}
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": self.host + "/"})
            with urllib.request.urlopen(req, timeout=(kw.get("timeout") or 15000) / 1000.0) as r:
                return {"code": 200, "content": r.read(), "headers": {}, "error": None}
        except Exception:
            return {}

    def _get(self, url):
        r = self._req(url)
        c = r.get("content", "")
        if isinstance(c, (bytes, bytearray)):
            return c.decode("utf-8", "replace")
        return c or ""

    def _fix_pic(self, pic):
        if not pic:
            return ""
        if pic.startswith("http"):
            return pic
        if pic.startswith("//"):
            return "https:" + pic
        if pic.startswith("/"):
            return self.host + pic
        return self.host + "/" + pic

    def _tid_of(self, t, c):
        return "t%s" % t

    def _parse_cards(self, html):
        try:
            doc = etree.HTML(html)
        except Exception:
            return []
        out = []
        for a in doc.xpath('//a[contains(@href, "/vod/detail/")]'):
            href = a.get("href") or ""
            m = re.search(r"/vod/detail/(\d+)/(\d+)/(\d+)", href)
            if not m:
                continue
            vid, t, c = m.group(1), m.group(2), m.group(3)
            imgs = a.xpath('.//img[@data-original]')
            pic = imgs[0].get("data-original", "") if imgs else ""
            titles = a.xpath('.//*[contains(@class, "module-poster-item-title")]')
            name = self._text(titles[0]) if titles else ""
            notes = a.xpath('.//*[contains(@class, "module-item-note")]')
            rem = self._text(notes[0]) if notes else ""
            out.append({
                "id": vid,
                "type": t,
                "cate": c,
                "pic": self._fix_pic(pic),
                "name": name,
                "remarks": rem,
                "tid": self._tid_of(t, c),
            })
        return out

    def _pagecount_of(self, html, t, c, pg):
        ms = re.findall(r"/vod/list/(\d+)/%s/%s" % (t, c), html)
        if ms:
            return max(int(x) for x in ms)
        return pg

    def _page(self, items, pg, pagecount=None):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount if pagecount and pagecount > page else page,
            "limit": PAGE_SIZE,
            "total": len(items),
        }

    def _vod(self, item):
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": "%s/%s/%s" % (vid, item.get("type", "1"), item.get("cate", "0")),
            "vod_name": item.get("name") or vid,
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _classes(self):
        arr = []
        for tid, nm, t, c in CATS:
            arr.append({"type_id": tid, "type_name": nm})
        return arr

    def _filters(self, classes):
        filters = {}
        for tid, nm, _t, _c in CATS:
            subs = SUBS.get(tid, [])
            if not subs:
                continue
            filters[tid] = [{"key": "type", "name": "类型", "init": "all",
                             "value": [{"n": "全部", "v": "all"}] + [{"n": n, "v": t} for t, n in subs]}]
        return filters

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        items = []
        for tid, nm, t, c in CATS:
            if c == 0:
                url = "%s/vod/list/1/%s/0" % (self.host, t)
                cards = self._parse_cards(self._get(url))
                for cd in cards:
                    cd["tid"] = tid
                items.extend(cards)
        result["list"] = [self._vod(x) for x in items]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        t = extend.get("type")
        if not t or t == "all":
            t = tid
        t, c = CAT_MAP.get(t, (t, 0))
        url = "%s/vod/list/%s/%s/%s" % (self.host, pg, t, c)
        html = self._get(url)
        cards = self._parse_cards(html)
        for cd in cards:
            cd["tid"] = tid
        pc = self._pagecount_of(html, t, c, pg)
        return self._page([self._vod(x) for x in cards], pg, pc)

    def detailContent(self, ids):
        if not isinstance(ids, (list, tuple)):
            ids = [ids]
        if not ids:
            return {"list": [], "page": 1, "pagecount": 0}
        vods = []
        for vid in ids:
            m = re.match(r"(\d+)/(\d+)/(\d+)", str(vid))
            if m:
                id_, t, c = m.group(1), m.group(2), m.group(3)
            else:
                id_, t, c = str(vid), "1", "0"
            url = "%s/vod/detail/%s/%s/%s" % (self.host, id_, t, c)
            vods.append(self._parse_detail(self._get(url), id_, t, c))
        return {"list": vods, "page": 1, "pagecount": 1}

    def _parse_detail(self, html, id_, t, c):
        try:
            doc = etree.HTML(html)
        except Exception:
            doc = None
        name = ""
        pic = ""
        year = ""
        content = ""
        if doc is not None:
            h1s = doc.xpath('//h1')
            if h1s:
                name = self._text(h1s[0])
            imgs = doc.xpath('//div[contains(@class, "module-info-poster")]//img[@data-original]')
            if imgs:
                pic = self._fix_pic(imgs[0].get("data-original", ""))
            tags = doc.xpath('//div[contains(@class, "module-info-tag")]')
            if tags:
                mt = re.search(r"(\d{4})", self._text(tags[0]))
                year = mt.group(1) if mt else ""
            intros = doc.xpath('//div[contains(@class, "module-info-introduction-content")]')
            if intros:
                content = re.sub(r"\s+", " ", self._text(intros[0])).strip()
        if not name:
            name = "第%s集" % id_
        play_from = "线路1"
        play_urls = []
        seen = set()
        if doc is not None:
            for a in doc.xpath('//div[contains(@class, "module-play-list-content")]//a[contains(@href, "/vod/player/")]'):
                href = a.get("href") or ""
                m2 = re.search(r"/vod/player/(\d+)/(\d+)/(\d+)/(\d+)", href)
                if not m2:
                    continue
                epname = self._text(a)
                if href in seen:
                    continue
                seen.add(href)
                play_urls.append((epname, href))
        if not play_urls:
            play_urls = [("第1集", "/vod/player/%s/%s/%s/0" % (id_, t, c))]
        url_parts = []
        for epname, href in play_urls:
            nm = epname if epname and epname != "立即播放" else "第1集"
            url_parts.append("%s$%s" % (nm, href))
        vod_play_url = "#".join(url_parts)
        vod = {
            "vod_id": "%s/%s/%s" % (id_, t, c),
            "vod_name": name,
            "vod_pic": pic,
            "vod_remarks": "第1集",
            "vod_year": year,
            "vod_area": "",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": content or name,
            "vod_play_from": play_from,
            "vod_play_url": vod_play_url,
        }
        return vod

    def searchContent(self, key, quick, pg="1"):
        url = "%s/public/auto/search1.html?keyword=%s" % (self.host, quote(key))
        cards = self._parse_cards(self._get(url))
        return self._page([self._vod(x) for x in cards], 1)

    def playerContent(self, flag, id, vipFlags):
        play_id = str(id)
        if not play_id:
            return {"parse": 0, "url": ""}
        if not play_id.startswith("http"):
            play_id = play_id if play_id.startswith("/") else "/" + play_id
            play_id = self.host + play_id
        html = self._get(play_id)
        urls = self._decode_plays(html)
        if not urls:
            return {"parse": 0, "url": ""}
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        if len(urls) == 1:
            return {"parse": 0, "url": urls[0], "header": header}
        flat = []
        for i, u in enumerate(urls, 1):
            flat.append("线路%s" % i)
            flat.append(u)
        return {"parse": 0, "url": flat, "header": header}

    def _decode_plays(self, html):
        m = re.search(r"temLineList\s*=\s*(\[.*?\]);", html, re.S)
        if not m:
            return []
        try:
            arr = json.loads(m.group(1))
        except Exception:
            return []
        if not isinstance(arr, list):
            arr = [arr]
        out = []
        for it in arr:
            if not isinstance(it, dict):
                continue
            f = it.get("file", "") or ""
            if not f:
                continue
            u = self._decode_file(f)
            if u:
                out.append(u)
        return out

    def _decode_file(self, f):
        if f.startswith("http"):
            return f
        idx = -1
        for marker in ("aHR0cHM6", "aHR0cDov"):
            idx = f.find(marker)
            if idx >= 0:
                break
        if idx < 0:
            return ""
        try:
            b = base64.b64decode(f[idx:])
            u = unquote(b.decode("utf-8", "replace"))
            if u.startswith("http"):
                return u
        except Exception:
            pass
        return ""

    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, params):
        return [404, "text/plain", ""]
