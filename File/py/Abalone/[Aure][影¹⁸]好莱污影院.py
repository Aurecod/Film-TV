# -*- coding: utf-8 -*-
# [好莱污影院  更新于:2026-12-16 16:54]
import base64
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

NAME = "好莱污影院"
HOSTS = ["https://boutiquefire.life", "https://xojav.life", "https://hohoj.life", "https://rcl01.com"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
PAGE_SIZE = 48
CACHE_TTL = 300

CATS = [("123", "国产"), ("138", "日韩"), ("144", "欧美"), ("169", "动漫"), ("172", "另类"), ("151", "伦理")]
SORT_VALUES = [{"n": "最新", "v": ""}, {"n": "最热", "v": "hits"}, {"n": "高分", "v": "score"}]


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._seen = {}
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
            self._seen.clear()
        self.options = {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "好莱污影院"}

    def homeContent(self, filter):
        classes = [{"type_id": t, "type_name": n} for t, n in CATS]
        result = {"class": classes}
        if filter:
            f = [{"key": "sort", "name": "排序", "init": "", "value": SORT_VALUES}]
            result["filters"] = {t: f for t, _ in CATS}
        result["list"] = [self._vod(it) for it in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend if isinstance(extend, dict) else {}
        tid = str(tid or "")
        sort = self._extend_val(extend, "sort", "")
        if sort not in ("", "hits", "score"):
            sort = ""
        url = self._cat_url(tid, pg, sort)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        raw = self._cards(html)
        cat_name = dict(CATS).get(tid, "")
        for it in raw:
            it["type_name"] = cat_name
        m = re.search(r"共计\s*(\d+)\s*个视频", html)
        total = int(m.group(1)) if m else 0
        items = self._dedupe((tid, sort), pg, raw)
        if total:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        else:
            pagecount = pg if len(items) < PAGE_SIZE else 9999
        return {
            "list": [self._vod(it) for it in items],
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
        url = "/index.php/vod/search/wd/%s/page/%d.html" % (urllib.parse.quote(key), pg)
        html = self._get(url)
        if not html or "搜索功能关闭" in html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        raw = self._cards(html)
        for it in raw:
            it.setdefault("type_name", "")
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
        if "vod/play/" in url and not self.isVideoFormat(url):
            html = self._get(url)
            if html:
                real = self._play_from_html(html)
                if real:
                    url = real
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        return {"parse": 0, "jx": 0, "url": url, "header": header}

    def liveContent(self, url):
        return "[]"

    def _detail(self, vid):
        html = self._get("/index.php/vod/detail/id/%s.html" % vid)
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        name = ""
        m = re.search(r'class="detail-title[^"]*"[^>]*>\s*<h1[^>]*>\s*([^<]{2,120}?)\s*</h1>', html)
        if not m:
            m = re.search(r"<h1(?![^>]*display:\s*none)[^>]*>\s*([^<]{2,120}?)\s*</h1>", html)
        if m:
            name = m.group(1)
        pic = ""
        m = re.search(r"detail-pic[^>]*>.*?<img[^>]*src=\"([^\"]+)\"", html, re.S)
        if m:
            pic = m.group(1)
        if not pic:
            m = re.search(r"background-image:\s*url\((?:[\"']?)([^\"')]+)", html)
            if m:
                pic = m.group(1)
        fields = {}
        for m in re.finditer(r"<dt>\s*(主演|状态|导演|语言|地区|时间|年份)\s*[:：]\s*</dt>\s*<dd[^>]*>(.*?)</dd>", html, re.S):
            k = m.group(1)
            v = re.sub(r"<[^>]+>", "", m.group(2))
            v = self._clean(v)
            if v and v != "未知":
                fields[k] = v
        mst = re.search(r"<dt>\s*状态\s*[:：]\s*</dt>\s*<dd[^>]*>\s*<span[^>]*class=\"[^\"]*color[^\"]*\">([^<]{2,12})</span>", html, re.S)
        if mst:
            fields["状态"] = self._clean(mst.group(1))
        tags = []
        m = re.search(r"<dt>\s*类型\s*[:：]\s*</dt>\s*<dd[^>]*>(.*?)</dd>", html, re.S)
        if m:
            tags = [self._clean(t) for t in re.findall(r"<a[^>]*>\s*([^<]{1,30}?)\s*</a>", m.group(1))]
            tags = [t for t in tags if t and t != "未知"]
        eps = []
        m = re.search(r"class=\"video_list[^\"]*\"[^>]*>(.*?)</div>", html, re.S)
        if m:
            for e in re.finditer(r"<a[^>]*href=\"([^\"]+)\"[^>]*>\s*([^<]+?)\s*</a>", m.group(1)):
                u, nm = e.group(1), self._clean(e.group(2))
                if "vod/play/" in u:
                    eps.append({"name": nm or "正片", "url": self._abs(u)})
        if not eps:
            eps.append({"name": "正片", "url": self._abs("/index.php/vod/play/id/%s/sid/1/nid/1.html" % vid)})
        lines = []
        for i, ep in enumerate(eps, 1):
            t = self._safe_label(ep["name"] or ("第%d集" % i))
            lines.append("%s$%s" % (t, ep["url"]))
        play_url = "#".join(lines)
        vod = {
            "vod_id": vid,
            "vod_name": name or vid,
            "vod_pic": self._abs(pic),
            "type_name": "/".join(tags),
            "vod_year": fields.get("年份", ""),
            "vod_area": fields.get("地区", ""),
            "vod_remarks": fields.get("状态") or fields.get("时间") or "",
            "vod_director": fields.get("导演", ""),
            "vod_actor": fields.get("主演", ""),
            "vod_content": self._detail_desc(html),
            "vod_play_from": "正片",
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _detail_desc(self, html):
        m = re.search(r'class="tjuqing"[^>]*>(.*?)</div>', html, re.S)
        if m:
            v = re.sub(r"<[^>]+>", "", m.group(1))
            v = self._clean(v)
            if v:
                return v
        return ""

    def _play_from_html(self, html):
        m = re.search(r"var\s+player_aaaa\s*=\s*(\{.*?\})\s*(?:;|</script>|$)", html, re.S)
        if m:
            try:
                obj = json.loads(m.group(1))
                u = str(obj.get("url") or "")
                enc = str(obj.get("encrypt", "0"))
                if u:
                    if enc == "2":
                        u = base64.b64decode(u).decode("utf-8", "ignore")
                        u = urllib.parse.unquote(u)
                    elif enc == "1":
                        u = urllib.parse.unquote(u)
                    if u:
                        return u
            except Exception:
                pass
        m = re.search(r"<video[^>]*data-src=\"([^\"]+)\"", html)
        if m:
            u = self._unesc(m.group(1))
            if u:
                return u
        m = re.search(r'"url"\s*:\s*"([^"]+\.(?:m3u8|mp4|flv)[^"]*)"', html, re.I)
        if m:
            return self._unesc(m.group(1))
        return ""

    def _home_items(self):
        ck = "__home"
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        html = self._get("/")
        items = []
        if html:
            heads = [(m.start(), self._clean(m.group(1))) for m in re.finditer(r"<h5[^>]*container-title[^>]*>\s*([^<]+?)\s*</h5>", html)]
            for i, (pos, title) in enumerate(heads):
                end = heads[i + 1][0] if i + 1 < len(heads) else len(html)
                cards = self._cards(html[pos:end])
                if not cards:
                    continue
                for c in cards:
                    c["type_name"] = title
                items.extend(cards)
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
        for blk in re.split(r'<div class="video-elem">', html)[1:]:
            blk = blk[:3000]
            m = re.search(r'href="([^"]*(?:play|detail)/id/(\d+)[^"]*)"', blk)
            if not m:
                continue
            vid = m.group(2)
            if vid in seen:
                continue
            t = re.search(r'class="title[^"]*"[^>]*>([^<]{2,120}?)\s*</a>', blk)
            if not t:
                continue
            p = re.search(r"background-image:\s*url\((?:[\"']?)([^\"')]+)", blk)
            l = re.search(r'<small\s+class="layer"[^>]*>(.{2,30}?)\s*</small>', blk, re.S)
            seen.add(vid)
            items.append({
                "id": vid,
                "name": self._clean(t.group(1)),
                "pic": p.group(1).strip() if p else "",
                "remarks": l.group(1).strip() if l else "",
            })
        return items

    def _cat_url(self, tid, pg, sort):
        if sort in ("hits", "score"):
            return "/index.php/vod/show/by/%s/id/%s/page/%d.html" % (sort, tid, pg)
        return "/index.php/vod/show/id/%s/page/%d.html" % (tid, pg)

    def _dedupe(self, key, pg, raw):
        with self._lock:
            st = self._seen.get(key)
            if st is None or pg <= st["min"]:
                st = {"min": pg, "ids": set()}
                self._seen[key] = st
            if len(st["ids"]) > 40000:
                st["ids"] = set()
            items = [it for it in raw if it["id"] not in st["ids"]]
            st["ids"].update(it["id"] for it in raw)
            st["min"] = min(st["min"], pg)
        return items

    def _get(self, path, timeout=15000):
        if str(path).startswith("http"):
            return self._req_once(path, timeout)
        ck = path
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        hosts = list(self.hosts)
        if getattr(self, "_good_host", None) in hosts:
            hosts.remove(self._good_host)
            hosts.insert(0, self._good_host)
        p = path if path.startswith("/") else "/" + path
        for h in hosts:
            txt = self._req_once(h + p, timeout)
            if txt:
                self._good_host = h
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
            "vod_pic": self._abs(it.get("pic", "")),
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
        t = re.sub(r"<[^>]+>", "", str(text))
        t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'")
        return re.sub(r"\s+", " ", t).strip()

    @staticmethod
    def _unesc(s):
        if not s:
            return ""
        s = urllib.parse.unquote(str(s))
        try:
            s = s.encode("utf-8").decode("unicode_escape").encode("latin-1", "ignore").decode("utf-8", "ignore")
        except Exception:
            pass
        return s

    @staticmethod
    def _safe_label(text):
        return str(text or "").replace("$", "＄").replace("#", "＃")
