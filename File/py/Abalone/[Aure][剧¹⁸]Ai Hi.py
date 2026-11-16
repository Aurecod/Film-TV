# -*- coding: utf-8 -*-
# [Ai Hi¹⁸  更新于:2026-11-11]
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

NAME = "Ai Hi"
HOSTS = ["https://aihi.cc"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 120

CATS = [
    ("1", "AI成人短剧"),
    ("2", "AI成人漫剧"),
    ("3", "AI换脸"),
    ("4", "AI魔改"),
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
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": {"User-Agent": UA, "Referer": self.host + "/"},
        }

    def liveContent(self, url):
        return "[]"

    def _fetch_home(self):
        html = self._get_html(self.host + "/home/", headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _fetch_list(self, tid, pg, extend):
        tid = str(tid or "")
        if pg <= 1:
            url = "%s/vodtype/%s/" % (self.host, tid)
        else:
            url = "%s/vodtype/%s-%d/" % (self.host, tid, pg)
        html = self._get_html(url, headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _fetch_search(self, keyword, pg):
        if not keyword:
            return []
        kw = quote(keyword, safe="")
        if pg <= 1:
            url = "%s/vodsearch/-------------/?wd=%s" % (self.host, kw)
        else:
            url = "%s/vodsearch/-------------/page/%d/?wd=%s" % (self.host, pg, kw)
        html = self._get_html(url, headers={"User-Agent": UA})
        return self._parse_cards(html)

    def _detail(self, vid):
        vid = str(vid or "").replace(".html", "")
        if not vid:
            return {"list": [], "msg": "未找到此影片"}
        url = "%s/voddetail/%s/" % (self.host, vid)
        html = self._get_html(url, headers={"User-Agent": UA})
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        name = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        if m:
            name = self._strip_tags(m.group(1)).strip()
        pic = ""
        m = re.search(r'<img[^>]*class="[^"]*object-cover[^"]*"[^>]*src="([^"]+)"', html, re.S)
        if m:
            pic = m.group(1).strip()
        if not pic:
            m = re.search(r'<img[^>]*src="([^"]+)"', html, re.S)
            if m:
                pic = m.group(1).strip()
        remarks = ""
        m = re.search(r'<span[^>]*class="absolute top-2 right-2[^"]*"[^>]*>\s*([^<]*?)\s*</span>', html, re.S)
        if m:
            remarks = self._strip_tags(m.group(1)).strip()
        year = ""
        area = ""
        actor = ""
        director = ""
        vtype = ""
        grid = re.search(r'<div[^>]*class="grid grid-cols-1[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if grid:
            block = grid.group(1)
            year = self._meta_value(block, "年份")
            area = self._meta_value(block, "地区")
            actor = self._meta_value(block, "主演")
            director = self._meta_value(block, "导演")
            vtype = self._meta_value(block, "类型")
        description = ""
        m = re.search(r'剧情简介[^>]*>\s*</span>\s*<p>(.*?)</p>', html, re.S)
        if m:
            description = self._strip_tags(m.group(1)).strip()
        if not description:
            m = re.search(r'"description"\s*:\s*"([^"]*)"', html, re.S)
            if m:
                description = m.group(1).strip()
        tags = []
        for m in re.finditer(r'<a[^>]*href="/vodsearch/[^"]*"[^>]*>(.*?)</a>', html, re.S):
            t = self._strip_tags(m.group(1)).strip()
            if t and "标签" not in t and len(t) <= 20:
                tags.append(t)
        tags = list(dict.fromkeys(tags))
        tag_bb = "".join(self._clickable("tag", t) for t in tags)
        content = description
        if tag_bb:
            content = "标签：" + tag_bb + ("\n\n" + content if content else "")
        eps = self._fetch_episodes(vid, html)
        lines = []
        for ep in eps:
            lines.append("%s$%s" % (self._safe_label(ep.get("name") or ""), ep.get("url") or ""))
        play_url = "#".join([l for l in lines if l.split("$", 1)[1]])
        play_from = "正片" if play_url else ""
        if director in ("", "未知"):
            director = ""
        vod = {
            "vod_id": str(vid),
            "vod_name": name or vid,
            "vod_pic": self._fix_url(pic),
            "type_name": vtype,
            "vod_year": year,
            "vod_area": area,
            "vod_remarks": remarks,
            "vod_director": director,
            "vod_actor": actor,
            "vod_content": content,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _meta_value(self, block, label):
        m = re.search(r"<span[^>]*>" + re.escape(label) + r"：</span>\s*([^<]*)<", block)
        if m:
            return self._strip_tags(m.group(1)).strip()
        m = re.search(re.escape(label) + r"：</span>\s*([^<]*)<", block)
        if m:
            return self._strip_tags(m.group(1)).strip()
        return ""

    def _fetch_episodes(self, vid, html):
        eps = []
        seen = set()
        pat = re.compile(r'<a[^>]*href="(/vodplay/[^"]+)"[^>]*>(.*?)</a>', re.S)
        for m in pat.finditer(html):
            href = m.group(1).strip()
            title = self._strip_tags(m.group(2)).strip()
            if not href or not re.search(r"/vodplay/" + re.escape(str(vid)) + r"-1-\d+", href):
                continue
            if not re.match(r"^第\s*\d+\s*集", title):
                continue
            if href in seen:
                continue
            seen.add(href)
            eps.append({"name": title, "url": href})
        if not eps:
            m = re.search(r'href="(/vodplay/[^"]+)"[^>]*>\s*立即播放', html)
            if m:
                eps.append({"name": "第1集", "url": m.group(1).strip()})
        return eps

    def _fetch_play(self, play_id):
        play_id = str(play_id or "").strip()
        if not play_id.startswith("/vodplay/"):
            m = re.search(r"/vodplay/([^/]+)/", play_id)
            if m:
                play_id = "/vodplay/%s/" % m.group(1)
            else:
                return ""
        if not play_id.startswith("http"):
            play_id = self._fix_url(play_id)
        for attempt in range(3):
            html = self._get_html(play_id, headers={"User-Agent": UA})
            if not html:
                time.sleep(0.3)
                continue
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
            hdrs = dict(HG_HEADERS)
            hdrs["Referer"] = PLAYER_REFERER + "?url=%s%%7C%s" % (media_id, ep)
            api = "%s/huangguo.php?ac=play&id=%s&ep=%s&_=%d" % (
                self.host, media_id, ep, int(time.time() * 1000))
            data = self._get_json(api, headers=hdrs)
            if data and data.get("code") == 1:
                proxy_url = data.get("url") or ""
                if proxy_url:
                    return self._fix_url(proxy_url)
            time.sleep(0.3)
        return ""

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        for block in re.findall(r'<article[^>]*class="[^"]*group[^"]*"[^>]*>(.*?)</article>', html, re.S):
            item = self._parse_card_block(block)
            if item:
                items.append(item)
        for vid, block in re.findall(r'<a[^>]*href="/voddetail/(\d+)/"[^>]*class="group relative[^"]*"[^>]*>(.*?)</a>', html, re.S):
            item = self._parse_card_block(block, vid)
            if item:
                items.append(item)
        seen = set()
        out = []
        for it in items:
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            out.append(it)
        return out

    def _parse_card_block(self, block, vid=None):
        if not vid:
            vid_m = re.search(r"/voddetail/(\d+)", block)
            if not vid_m:
                return None
            vid = vid_m.group(1)
        nm = ""
        nm_m = re.search(r'<h3[^>]*>(.*?)</h3>', block, re.S)
        if nm_m:
            nm = self._strip_tags(nm_m.group(1)).strip()
        if not nm:
            nm_m = re.search(r'<img[^>]*alt="([^"]+)"', block)
            if nm_m:
                nm = nm_m.group(1).strip()
        if not nm:
            return None
        img = ""
        im = re.search(r'<img[^>]*src="([^"]+)"', block)
        if im:
            img = im.group(1)
        remarks = ""
        rm = re.search(r'<span[^>]*class="absolute top-2 right-2[^"]*"[^>]*>(.*?)</span>', block, re.S)
        if rm:
            remarks = self._strip_tags(rm.group(1)).strip()
        return {"id": vid, "name": nm, "pic": self._fix_url(img), "remarks": remarks}

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": vid,
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"}, ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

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
            method = (kw.get("method") or "GET").upper()
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            req = urllib.request.Request(url, data=None, headers=headers, method=method)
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

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d
