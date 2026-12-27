# -*- coding: utf-8 -*-
# [Qinav¹⁸  更新于:2026-12-26 23:50]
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
from urllib.parse import quote, unquote, urljoin

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "Qinav"
HOSTS = ["https://www.qinav.com"]
UA = "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 30
DEBUG = False
VOD_ID_PREFIX = ""
STYLE = {"type": "rect", "ratio": 1.0}

PLAY_REFERER = "https://www.qinav.com/"
SEG_RANGE = "bytes=100-"

class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._good_host = None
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

    def _req(self, url, **kw):
        net = getattr(self, 'net', None)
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
                code = resp.getcode() or 0
                return {"code": code, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _get_html(self, url, **kw):
        content = None
        for attempt in range(3):
            resp = self._req(url, **kw)
            if resp.get("error"):
                content = None
                continue
            code = resp.get("code") or 0
            if not 200 <= code < 300:
                return None
            content = resp.get("content", "") or ""
            # 截断检测：完整 HTML 页以 doctype/html 开头且应含 </html>，缺失则重试
            low = content.strip().lower()
            if low.startswith(("<!doctype", "<html")) and "</html>" not in low:
                continue
            return content
        return content

    def _fetch_bytes(self, url, referer=None, extra=None):
        if not url:
            return b""
        try:
            headers = {
                "User-Agent": UA,
                "Referer": referer or PLAY_REFERER,
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate",
                "Accept-Language": "zh-CN,zh;q=0.9",
            }
            if extra:
                headers.update(extra)
            req = urllib.request.Request(url, headers=headers)
            opener = self._opener or urllib.request
            with opener.open(req, timeout=15) as resp:
                raw = resp.read()
                enc = getattr(resp, "headers", {}).get("Content-Encoding", "") if hasattr(resp, "headers") else ""
                if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                return raw
        except Exception:
            return b""

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        items = self._parse_list(self._get_html(self.host + "/"))
        result["list"] = [self._vod(x) for x in items]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = str(tid or "")
        if tid.startswith("folder/"):
            parts = tid.split("/", 2)
            if len(parts) == 3:
                f_type, f_value = parts[1], unquote(parts[2])
                if not f_value or f_value == "_":
                    items = self._fetch_folder_entries(f_type)
                else:
                    items = self._fetch_folder(f_type, f_value, pg)
                return {
                    "list": items,
                    "page": pg,
                    "pagecount": pg if len(items) < PAGE_SIZE else 9999,
                    "limit": PAGE_SIZE,
                    "total": 999999,
                }
        if tid.startswith("tag/") or tid.startswith("actor/") or tid.startswith("director/"):
            name = unquote(tid.split("/", 1)[1])
            items, pc = self._fetch_search(name, pg)
            return self._page(items, pg, has_more=pg < pc)
        items, pc = self._fetch_list(tid, pg)
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": max(pg, pc) if pc else (pg if len(items) < PAGE_SIZE else 9999),
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def _fetch_list(self, tid, pg):
        if pg <= 1:
            url = f"{self.host}/category/{tid}.html"
        else:
            url = f"{self.host}/category/{tid}-{pg}.html"
        html = self._get_html(url)
        return self._parse_list(html), self._parse_pagecount(html, f"category/{tid}")

    def _parse_pagecount(self, html, path):
        if not html:
            return 0
        m = re.search(r'href="/' + re.escape(path) + r'-(\d+)\.html">尾页', html)
        if m:
            return self._int(m.group(1), 0)
        m2 = re.search(r'href="([^"]+)-(\d+)\.html">尾页', html)
        if m2:
            return self._int(m2.group(2), 0)
        return 0

    def _fetch_search(self, key, pg):
        tid = self._search_tid(key)
        if not tid:
            return [], 0
        if pg <= 1:
            url = f"{self.host}/tags/{tid}.html"
        else:
            url = f"{self.host}/tags/{tid}-{pg}.html"
        html = self._get_html(url)
        return self._parse_list(html), self._parse_pagecount(html, f"tags/{tid}")

    def _search_tid(self, key):
        ck = "stid:" + key
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        tid = ""
        net = getattr(self, "net", None)
        if net is not None:
            try:
                resp = net.req(self.host + "/?module=tags&action=keyword", {
                    "method": "POST", "postType": "form",
                    "data": {"keyword": key}, "timeout": 10000, "redirect": 0})
                resp = resp or {}
                loc = ""
                if isinstance(resp, dict):
                    loc = (resp.get("headers") or {}).get("Location") or ""
                if not loc:
                    loc = self._req(self.host + "/?module=tags&action=keyword",
                                    method="POST", data={"keyword": key}, timeout=10000)
                m = re.search(r"/tags/(\d+)\.html", loc)
                if m:
                    tid = m.group(1)
            except Exception:
                pass
        else:
            try:
                data = "keyword=" + quote(key, safe="")
                req = urllib.request.Request(self.host + "/?module=tags&action=keyword", data=data.encode(),
                                             headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"},
                                             method="POST")
                opener = self._opener or urllib.request
                with opener.open(req, timeout=15) as resp:
                    loc = resp.geturl() or ""
                m = re.search(r"/tags/(\d+)\.html", loc)
                if m:
                    tid = m.group(1)
            except Exception:
                pass
        with self._lock:
            self._cache[ck] = tid
            self._cache_time[ck] = time.time()
        return tid

    def _parse_list(self, html):
        if not html:
            return []
        # 新结构：每张卡片是一个 <ul> 块，<li class="image"> 里 <a> 含 <img>，
        # <li class="title"> 里 <a> 含标题（两个独立锚点）
        items = []
        seen = {}
        for chunk in html.split("<ul>")[1:]:
            chunk = chunk.split("</ul>", 1)[0]
            tm = re.search(r'<li class="title">\s*<a href="/video/(\d+)\.html"[^>]*>(.*?)</a>', chunk, re.S)
            if not tm:
                continue
            vid, title = tm.group(1), re.sub(r'<[^>]+>', '', tm.group(2)).strip()
            if not title or vid in seen:
                continue
            pic = ""
            im = re.search(r'<a href="/video/\d+\.html"[^>]*>\s*<img[^>]*>', chunk, re.S)
            if im:
                tag = im.group(0)
                pm = re.search(r'\bimg="([^"]+)"', tag)
                if not pm:
                    pm = re.search(r'src="(https?://[^"]+)"', tag)
                if pm:
                    pic = pm.group(1)
                    if pic.startswith("/static/") or "loading.gif" in pic:
                        pic = ""
            note = ""
            nm = re.search(r'<span class="note">([^<]*)</span>', chunk)
            if nm:
                note = nm.group(1).strip()
            seen[vid] = True
            items.append({"id": vid, "name": title, "pic": pic, "remarks": note})
        return items

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or vid,
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _pic(self, item):
        return item.get("pic") or item.get("vod_pic") or ""

    def _list(self, data):
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []
        for k in ("list", "items", "records", "data"):
            v = data.get(k)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                return self._list(v)
        return []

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

    def _page(self, items, pg, has_more=None):
        try:
            page = max(1, int(pg))
        except (TypeError, ValueError):
            page = 1
        total = len(items)
        start = (page - 1) * PAGE_SIZE
        if has_more is None:
            has_more = total >= PAGE_SIZE
        return {
            "list": items[start:start + PAGE_SIZE],
            "page": page,
            "pagecount": 9999 if has_more else page,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        # ids 可能是字符串（单个 vid / 逗号分隔 / JSON 列表）或列表；
        # 字符串直接迭代会按字符拆，必须规整成 vid 列表
        if not isinstance(ids, (list, tuple)):
            s = str(ids).strip()
            if s.startswith("[") and s.endswith("]"):
                try:
                    parsed = json.loads(s)
                    ids = parsed if isinstance(parsed, list) else [s]
                except Exception:
                    ids = [s]
            elif "," in s:
                ids = [x.strip() for x in s.split(",")]
            else:
                ids = [s]
        ids = [str(v).strip() for v in ids if v is not None and str(v).strip() != ""]
        if not ids:
            return {"list": []}
        responses = [self._detail(vid) for vid in ids]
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
            for i, ep in enumerate(eps, 1):
                title = self._safe_label(ep.get("name") or f"第{i}集")
                url = ep.get("url") or ep.get("play_url") or ""
                if url:
                    lines.append(f"{title}${url}")
            play_url = "#".join(lines)
            play_from = data.get("source_name") or data.get("play_from") or "正片"
        else:
            url = data.get("url") or data.get("play_url") or vid
            play_url = f"正片${url}"
            play_from = data.get("source_name") or data.get("play_from") or "正片"
        vod = {
            "vod_id": self._vod_id(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": self._pic(data),
            "type_name": data.get("category") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or data.get("duration") or "",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": data.get("description") or "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _fetch_detail(self, vid):
        html = self._get_html(f"{self.host}/video/{vid}.html")
        if not html:
            return None
        name = ""
        m = re.search(r'<h1>([^<]+)</h1>', html)
        if m:
            name = m.group(1).strip()
        desc = ""
        dm = re.search(r'<div class="des">\s*简介：\s*(.*?)\s*</div>', html, re.S)
        if dm:
            desc = re.sub(r'<[^>]+>', '', dm.group(1)).strip()
            desc = desc.strip("，,、 \t")
        pic = ""
        pm = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if pm:
            pic = pm.group(1)
        if not pic:
            pm2 = re.search(r'<img[^>]+img="([^"]+)"', html)
            if pm2:
                pic = pm2.group(1)
        # 分类：简介首段（格式 "分类，，标题，"）
        category = ""
        if desc:
            first = desc.split("，")[0].split(",")[0].strip()
            if first and len(first) <= 16 and first != name:
                category = first
        # 时长/上传时间：从详情页自身卡片（右栏第一个同款卡片）提取
        duration = ""
        upload = ""
        cm = re.search(r'<li class="image">\s*<a href="/video/%s\.html"[^>]*>(.*?)</a>' % re.escape(str(vid)), html, re.S)
        if cm:
            block = cm.group(1)
            dm2 = re.search(r'<span class="note">([\d:]+)</span>', block)
            if dm2:
                duration = dm2.group(1)
            um = re.search(r'icon-time"></i>\s*([^<]+)</span>', block)
            if um:
                upload = um.group(1).strip()
        url = self._fetch_play(vid)
        if not url:
            url = vid
        parts = []
        if category:
            parts.append("分类：" + category)
        if duration:
            parts.append("时长：" + duration)
        if upload:
            parts.append("上传：" + upload)
        description = "\n".join(parts) if parts else desc
        return {
            "name": name,
            "description": description,
            "pic": pic,
            "url": url,
            "category": category,
            "duration": duration,
            "source_name": "正片",
        }

    def _fetch_play(self, vid):
        ck = "play:" + str(vid)
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit
        url = ""
        html = self._get_html(f"{self.host}/embed/{vid}.html")
        if html:
            m = re.search(r"const url = '([^']+)'", html)
            if m:
                url = m.group(1)
        if url:
            with self._lock:
                self._cache[ck] = url
                self._cache_time[ck] = time.time()
        return url

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items, pc = self._fetch_search(str(key or "").strip(), pg)
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": max(pg, pc) if pc else (pg if len(items) < PAGE_SIZE else 9999),
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        sid = str(id or "")
        if sid.startswith("http"):
            url = sid
        else:
            url = self._fetch_play(sid)
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA, "Referer": PLAY_REFERER}),
        }

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        return [404, "text/plain", ""]

    def _get_m3u8(self, url):
        resp = self._req(url, headers={"User-Agent": UA, "Referer": PLAY_REFERER}, timeout=15000)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return resp.get("content", "")

    def _rewrite_m3u8(self, text, base_url):
        if not text:
            return text
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        if "#EXT-X-STREAM-INF" in text:
            return self._rewrite_master(text, base_url)
        out = []
        for line in text.split("\n"):
            s = line.strip()
            if s and not s.startswith("#"):
                kind = "m3u8" if (s.endswith(".m3u8") or s.endswith(".m3u")) else "seg"
                out.append(self._proxy_media_url(base_url, s, kind))
            else:
                out.append(self._rewrite_tag(line, base_url))
        return "\n".join(out) + "\n"

    def _rewrite_master(self, text, base_url):
        out = []
        for line in text.split("\n"):
            s = line.strip()
            if s and not s.startswith("#"):
                kind = "m3u8" if (s.endswith(".m3u8") or s.endswith(".m3u")) else "seg"
                out.append(self._proxy_media_url(base_url, s, kind))
            else:
                out.append(self._rewrite_tag(line, base_url))
        return "\n".join(out) + "\n"

    def _rewrite_tag(self, line, base_url):
        def replace_uri(m):
            raw = m.group(1)
            kind = "m3u8" if (raw.endswith(".m3u8") or raw.endswith(".m3u")) else "seg"
            return 'URI="%s"' % self._proxy_media_url(base_url, raw, kind)
        return re.sub(r'URI="([^"]+)"', replace_uri, line)

    def _proxy_media_url(self, base_url, seg, kind="seg"):
        abs_url = urljoin(base_url, seg)
        return self._proxy_url({"type": kind, "url": abs_url})

    def _proxy_url(self, params):
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        if params.get("type") == "img":
            try:
                from com.github.catvod import Proxy as _CP
                base = str(_CP.getUrl(True))
                if not base.endswith("/proxy"):
                    base = base.rstrip("/") + "/proxy"
                sk = quote(str(getattr(self, "siteKey", "")), safe="")
                qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
                return base + "?do=py&siteKey=" + sk + "&" + qs
            except Exception:
                pass
        qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

    def _classes(self):
        hit = self._cache.get("__cls")
        if hit and time.time() - self._cache_time.get("__cls", 0) < CACHE_TTL:
            return hit[0]
        arr = []
        try:
            html = self._get_html(self.host + "/")
            if html:
                seen = {}
                for m in re.finditer(r'<a href="(/category/(\d+)\.html)"[^>]*>(?:<i[^>]*></i>)?\s*([^<]+)</a>', html):
                    cid, nm = m.group(2), m.group(3).strip()
                    if cid and nm and cid not in seen:
                        seen[cid] = True
                        arr.append({"type_id": cid, "type_name": nm})
        except Exception:
            pass
        if not arr:
            arr = [{"type_id": "1", "type_name": "亚洲情色"}]
        with self._lock:
            self._cache["__cls"] = (arr, time.time())
        return arr

    def _filters(self, classes):
        return {c["type_id"]: [] for c in classes}

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _vod_id(self, site_id):
        return f"{VOD_ID_PREFIX}{site_id}" if VOD_ID_PREFIX else str(site_id)

    def _fetch_folder_entries(self, f_type):
        return []

    def _fetch_folder(self, f_type, f_value, pg):
        return []
