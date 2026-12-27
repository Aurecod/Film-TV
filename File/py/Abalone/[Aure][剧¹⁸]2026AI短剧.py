# -*- coding: utf-8 -*-
# [2026AI短剧¹⁸  更新于:2026-12-16 17:35]
import html
import json
import re
import ssl
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

ZERO_WIDTH = "\u200b\u200c\u200d\ufeff\u2060"

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def __init__(self):
            pass

NAME = "2026AI短剧"
HOSTS = ["https://2026aidj456.click"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 300

LABELS = [
    ("乱伦", "乱伦"), ("大奶主播", "大奶主播"), ("奇幻", "奇幻"), ("情色", "情色"),
    ("无码", "无码"), ("校园", "校园"), ("欧美", "欧美"), ("舔女", "舔女"),
    ("现代", "现代"), ("男同", "男同"), ("短剧", "短剧"), ("素人", "素人"),
    ("丝袜", "丝袜"), ("脚趾", "脚趾"), ("艺伎", "艺伎"), ("都市", "都市"),
    ("AI短剧", "AI短剧"), ("FC2", "FC2"),
]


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
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "2026AI短剧"}

    def homeContent(self, filter):
        classes = [{"type_id": n, "type_name": n} for _, n in LABELS]
        result = {"class": classes}
        result["list"] = [self._vod(it) for it in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = str(tid or "")
        url = "/label/%s" % urllib.parse.quote(tid) if pg == 1 else "/label/%s/%d" % (urllib.parse.quote(tid), pg)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        raw = self._cards(html)
        m = re.search(r"共\s*(\d+)\s*部", html)
        total = int(m.group(1)) if m else 0
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE if total else (pg if len(raw) < PAGE_SIZE else 9999)
        return {
            "list": [self._vod(it) for it in raw],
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
        url = "/seek?wd=%s" % urllib.parse.quote(key) if pg == 1 else "/seek?wd=%s&p=%d" % (urllib.parse.quote(key), pg)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0}
        raw = self._cards(html)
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
        if "/shipin/" not in url:
            url = self.host + "/shipin/" + url
        m3u8 = self._play_m3u8(url)
        if not m3u8:
            return {"parse": 0, "msg": "未获取到播放地址"}
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        return {"parse": 0, "jx": 0, "url": m3u8, "header": header}

    def liveContent(self, url):
        return "[]"

    def _detail(self, vid):
        path = vid if vid.startswith("/") else "/shipin/%s" % vid
        html = self._get(path)
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        name = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        if m:
            name = self._clean(m.group(1))
        pic = ""
        m = re.search(r'<video[^>]*poster="([^"]+)"', html)
        if m:
            pic = m.group(1)
        fields = self._parse_detail_fields(html)
        eps = [{"name": "正片", "url": self._abs(path)}]
        play_url = "正片$%s" % self._abs(path)
        vod = {
            "vod_id": vid,
            "vod_name": name or vid,
            "vod_pic": self._abs(pic),
            "type_name": fields.get("type", ""),
            "vod_year": fields.get("year", ""),
            "vod_area": fields.get("area", ""),
            "vod_remarks": fields.get("remarks", ""),
            "vod_director": fields.get("director", ""),
            "vod_actor": "、".join(fields.get("actors", [])),
            "vod_content": fields.get("desc", ""),
            "vod_play_from": "正片",
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _parse_detail_fields(self, htxt):
        fields = {}
        chips = re.findall(r'<a\s+class="chip"[^>]*>(.*?)</a>', htxt, re.S)
        tags = []
        for c in chips:
            v = self._clean(c)
            if v and len(v) <= 10 and not re.fullmatch(r"\d[\d,\.]*", v):
                tags.append(v)
        if tags:
            fields["tags"] = tags[:4]
            fields["type"] = tags[0]
        m = re.search(r'<p\s+class="blurb"[^>]*>(.*?)</p>', htxt, re.S)
        if m:
            block = re.sub(r"<zq-h[^>]*>.*?</zq-h>", "", m.group(1), flags=re.S)
            block = re.sub(r"<[^>]+>", " ", block)
            desc = self._clean(html.unescape(block))
            if desc:
                fields["desc"] = desc
        h2 = re.sub(r"<zq-h[^>]*>.*?</zq-h>", "", htxt, flags=re.S)
        h2 = re.sub(r"<script.*?</script>", "", h2, flags=re.S)
        h2 = re.sub(r"<style.*?</style>", "", h2, flags=re.S)
        i = h2.find("</video>")
        seg = h2[i:] if i != -1 else h2
        text = re.sub(r"<[^>]+>", "\n", seg)
        text = html.unescape(text)
        lines = [self._clean(l) for l in text.split("\n")]
        lines = [l for l in lines if l]
        idx = 0
        while idx < len(lines):
            ln = lines[idx]
            if ln.startswith("导演"):
                vals = []
                j = idx + 1
                while j < len(lines) and not lines[j].startswith("导演") and not lines[j].startswith("演员") and not lines[j].startswith("标签"):
                    vals.append(lines[j])
                    j += 1
                fields["director"] = self._clean(vals[0]) if vals else ""
                idx = j
                continue
            if ln.startswith("演员"):
                vals = []
                j = idx + 1
                while j < len(lines) and not lines[j].startswith("导演") and not lines[j].startswith("演员") and not lines[j].startswith("标签"):
                    vals.append(lines[j])
                    j += 1
                fields["actors"] = [v for v in vals if v][:10]
                idx = j
                continue
            if not fields.get("remarks"):
                m = re.search(r"(\d+\s*分钟)", ln)
                if m:
                    fields["remarks"] = m.group(1)
            idx += 1
        if "remarks" not in fields:
            for ln in lines:
                m = re.search(r"更新至\s*(\d+)\s*集", ln)
                if m:
                    fields["remarks"] = "更新至%s集" % m.group(1)
                    break
        if "director" not in fields:
            m = re.search(r"导演[:：]\s*([^\n<]{2,40})", htxt)
            if m:
                fields["director"] = self._clean(m.group(1))
        if "actors" not in fields:
            m = re.search(r"演员[:：]\s*(.*?)(?:\n\s*(?:标签|导演|年份|地区|语言|时长|更新|猜你喜欢)|$)", htxt, re.S)
            if m:
                block = re.sub(r"<[^>]+>", " ", m.group(1))
                vals = [self._clean(x) for x in re.split(r"[\s、,，]+", block) if self._clean(x)]
                fields["actors"] = vals[:10]
        return fields

    def _extract_desc(self, htxt):
        m = re.search(r"标签[:：]\s*(.*?)(?:猜你喜欢|$)", htxt, re.S)
        if not m:
            return ""
        block = m.group(1)
        block = re.sub(r"<zq-h[^>]*>.*?</zq-h>", "", block, flags=re.S)
        block = re.sub(r"<[^>]+>", " ", block)
        text = html.unescape(block)
        text = self._clean(text)
        return text

    def _home_items(self):
        ck = "__home"
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        html = self._get("/")
        items = []
        if html:
            for sec in re.split(r'<section class="sec">', html)[1:]:
                st = re.search(r'<h2[^>]*>(.*?)</h2>', sec, re.S)
                sname = self._clean(st.group(1)) if st else ""
                for c in self._cards(sec):
                    c["type_name"] = sname
                    items.append(c)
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
        for m in re.finditer(r'<a\s+class="card"\s+href="([^"]+)"\s+title="([^"]*)"', html, re.S):
            url, title = m.group(1), m.group(2)
            vid = re.search(r"/shipin/(\d+)", url)
            if not vid:
                continue
            vid = vid.group(1)
            if vid in seen:
                continue
            start = m.start()
            end = html.find("</a>", start)
            blk = html[start:end] if end != -1 else html[start:start + 2000]
            pm = re.search(r'<img[^>]*src="([^"]+)"', blk)
            dm = re.search(r'<span\s+class="dur"[^>]*>([^<]{2,20})</span>', blk)
            tm = re.search(r'<span\s+class="tag"[^>]*>([^<]{2,20})</span>', blk)
            seen.add(vid)
            items.append({
                "id": vid,
                "name": self._clean(title),
                "pic": pm.group(1).strip() if pm else "",
                "remarks": (dm.group(1).strip() if dm else "") or (tm.group(1).strip() if tm else ""),
                "type_name": "",
            })
        return items

    def _play_m3u8(self, url):
        ck = "__play__" + url
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < 60:
                return hit
        html = self._get(url)
        m3u8 = ""
        if html:
            m = re.search(r'<video[^>]*data-src="([^"]+\.m3u8[^"]*)"', html)
            if m:
                m3u8 = m.group(1)
            else:
                m = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html)
                if m:
                    m3u8 = m.group(0)
        with self._lock:
            self._cache[ck] = m3u8
            self._cache_time[ck] = time.time()
        return m3u8

    def _get(self, path, timeout=15000):
        if str(path).startswith("http"):
            return self._req_once(path, timeout)
        ck = path
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        p = path if path.startswith("/") else "/" + path
        for h in self.hosts:
            txt = self._req_once(h + p, timeout)
            if txt:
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

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        t = str(text)
        t = re.sub(r"<zq-h[^>]*>.*?</zq-h>", "", t, flags=re.S)
        t = "".join(ch for ch in t if unicodedata.category(ch)[0] not in ("C", "M"))
        t = re.sub(r"<[^>]+>", "", t)
        t = html.unescape(t)
        t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'")
        return re.sub(r"\s+", " ", t).strip()
