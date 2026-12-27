# -*- coding: utf-8 -*-
# [51短剧¹⁸ 更新于:2026-12-07]
import json
import re
import time
import base64
import threading
import urllib.request
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

try:
    from Crypto.Cipher import AES as _AES
    from Crypto.Util.Padding import unpad as _unpad
    _CRYPTO = "crypto"
except Exception:
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        _CRYPTO = "cryptography"
    except Exception:
        _CRYPTO = None

NAME = "51短剧"
WEB_HOSTS = ["https://51hub.com", "https://51djweb.com"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
PAGE_SIZE = 30
MEDIA_KEY = b"f5d965df75336270"
MEDIA_IV = b"97b60394abc2fbe1"

CLASSES = [
    {"type_id": "ai-duanju", "type_name": "AI短剧"},
    {"type_id": "ai-manju", "type_name": "AI漫剧"},
    {"type_id": "ai-huanlian", "type_name": "AI换脸"},
    {"type_id": "ai-mogai", "type_name": "AI魔改"},
]

TAGS = [
    ("xiandai", "现代"), ("chugui", "出轨"), ("lvmao", "绿帽"), ("yinqi", "淫妻"),
    ("qihuan", "奇幻"), ("diaojiao", "调教"), ("hougong", "后宫"), ("jiqing", "激情"),
    ("mingxing", "明星"), ("zhichang", "职场"), ("suren", "素人"), ("chuanyue", "穿越"),
    ("shaofu", "少妇"), ("gufeng", "古风"), ("dananzhu", "大男主"), ("xinggan", "性感"),
    ("youhuo", "诱惑"), ("xuanhuan", "玄幻"), ("yinluan", "淫乱"), ("wuxia", "武侠"),
    ("naodong", "脑洞"), ("shunv", "熟女"), ("renqi", "人妻"), ("xitong", "系统"),
    ("gaochao", "高潮"), ("duoren", "多人"), ("luanlun", "乱伦"), ("muzi", "母子"),
    ("jinji", "禁忌"), ("zhongsheng", "重生"), ("fancha", "反差"), ("xiaoyuan", "校园"),
    ("nixi", "逆袭"), ("doushi", "都市"), ("yuepao", "约炮"), ("yujie", "御姐"),
    ("tianchong", "甜宠"), ("bazong", "霸总"), ("minguo", "民国"), ("moshi", "末世"),
]


class Spider(BaseSpider):

    def __init__(self):
        self.name = NAME
        self.hosts = list(WEB_HOSTS)
        self.entry = self.hosts[0]
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self._options = {}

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
            cfg = {}
        self._options = cfg
        site = (cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
        if site:
            with self._lock:
                self.hosts = [site] + [h for h in self.hosts if h != site]
                self.entry = self.hosts[0]

    def getDependence(self):
        return []

    def destroy(self):
        with self._lock:
            self._cache.clear()
            self._cache_time.clear()
        self._options = {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "不支持此操作"}

    def _plain_get(self, url, timeout=15000):
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                opts = {"timeout": timeout, "headers": dict(HEADERS)}
                if hasattr(net, "_native"):
                    resp = net.req(url, opts)
                else:
                    resp = net.req(url, json.dumps(opts))
                content = ""
                if isinstance(resp, dict):
                    content = resp.get("content", "") or ""
                elif isinstance(resp, str):
                    content = resp
                if content:
                    if isinstance(content, (bytes, bytearray)):
                        content = content.decode("utf-8", "replace")
                    elif isinstance(content, list):
                        content = bytes(content).decode("utf-8", "replace")
                    return content
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, headers=dict(HEADERS))
            return urllib.request.urlopen(req, timeout=timeout / 1000).read().decode("utf-8", "replace")
        except Exception:
            return ""

    def _get_page(self, path, must=None):
        fallback = ""
        for host in self.hosts:
            html = self._plain_get(host + path)
            if not html:
                continue
            if must is None or must in html:
                return html
            if not fallback:
                fallback = html
        return fallback

    @staticmethod
    def _strip_tags(s):
        return re.sub(r"<[^>]*>", "", str(s or "")).strip()

    def _main_grid(self, html):
        opens = list(re.finditer(r'<div[^>]*class="(hg-card-grid[^"]*)"[^>]*>', html))
        for i, m in enumerate(opens):
            if "is-active" in m.group(1):
                start = m.end()
                end = opens[i + 1].start() if i + 1 < len(opens) else len(html)
                if i + 1 >= len(opens):
                    sec = html.find("</section>", start)
                    if sec != -1:
                        end = sec
                return html[start:end]
        return None

    def _parse_cards(self, html):
        if not html:
            return []
        grid = self._main_grid(html)
        if grid:
            html = grid
        blocks = re.split(r'class="hg-drama-card', html)
        out = []
        seen = set()
        for b in blocks[1:]:
            m_id = re.search(r'href="/video/(\d+)/"', b)
            if not m_id:
                continue
            vid = m_id.group(1)
            if vid in seen:
                continue
            m_alt = re.search(r'<img[^>]*\balt="([^"]*)"', b)
            if m_alt:
                title = m_alt.group(1).strip()
            else:
                m_title = re.search(r'class="hg-drama-card__title"[^>]*>\s*<a[^>]*>(.*?)</a>', b, re.S)
                title = self._strip_tags(m_title.group(1)) if m_title else vid
                for suf in ("全集在线观看", "免费观看", "在线观看"):
                    if title.endswith(suf):
                        title = title[: -len(suf)].strip()
            m_pic = re.search(r'data-src="([^"]+)"', b)
            pic = m_pic.group(1) if m_pic else ""
            m_rem = re.search(r'data-ep-base="([^"]*)"', b)
            if m_rem:
                rem = m_rem.group(1)
            else:
                m_rem2 = re.search(r'class="hg-drama-card__episode"[^>]*>(.*?)</span>', b, re.S)
                rem = self._strip_tags(m_rem2.group(1)) if m_rem2 else ""
            seen.add(vid)
            out.append({
                "vod_id": vid,
                "vod_name": title or vid,
                "vod_pic": self._pic_url(pic),
                "vod_remarks": rem,
            })
        return out

    @staticmethod
    def _parse_pagecount(html):
        m = re.search(r'data-pages="(\d+)"', html)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return None
        return None

    def _detail(self, vid):
        html = self._get_page("/video/%s/" % vid, must="hg-web-play")
        if not html:
            return {"list": [], "msg": "无法获取详情"}
        m_title = re.search(r'<h1[^>]*class="hg-web-play__title"[^>]*>(.*?)</h1>', html, re.S)
        title = self._strip_tags(m_title.group(1)) if m_title else vid
        m_cover = re.search(r'og:image"\s+content="([^"]*)"', html)
        cover = m_cover.group(1) if m_cover else ""
        m_desc = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html)
        desc = m_desc.group(1) if m_desc else ""
        tag_pairs = re.findall(r'href="/tag/([a-z]+)/"[^>]*>\s*([^<]*?)\s*<', html)
        tag_names = list(dict.fromkeys([n.strip() for p, n in tag_pairs if n.strip()]))
        m_cat = re.search(r'<a href="(/ai-[a-z]+/)">([^<]+)</a>', html)
        if m_cat:
            type_name = m_cat.group(2).strip()
        else:
            type_name = "、".join(tag_names[:3])
        ep_count = 0
        m_full = re.search(r'全(\d+)集', html)
        if m_full:
            ep_count = self._int(m_full.group(1))
        if ep_count <= 0:
            m_upd = re.search(r'更新至(\d+)集', html)
            if m_upd:
                ep_count = self._int(m_upd.group(1))
        if ep_count <= 0:
            eps = re.findall(r'/video/%s/ep-(\d+)/' % re.escape(str(vid)), html)
            if eps:
                ep_count = max(self._int(x) for x in eps)
        if ep_count < 1:
            ep_count = 1
        ep_lines = []
        for n in range(1, ep_count + 1):
            ep_lines.append("第%s集$%s@%d" % (n, vid, n))
        play_url = "#".join(ep_lines)
        m_upd2 = re.search(r'(\d+月\d+日)更新', desc)
        remarks = m_upd2.group(1) + "更新" if m_upd2 else ("全%d集" % ep_count)
        vod = {
            "vod_id": str(vid),
            "vod_name": title,
            "vod_pic": self._pic_url(cover),
            "type_name": type_name,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": remarks,
            "vod_director": "",
            "vod_actor": "",
            "vod_content": desc,
            "vod_play_from": "正片",
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    @staticmethod
    def _parse_m3u8(html):
        m = re.search(r'<source\s+src="([^"]*\.m3u8[^"]*)"', html)
        if not m:
            return ""
        return m.group(1).replace("&amp;", "&")

    def _fetch_play(self, vid, epn):
        path = "/api/videos/%s/play?ep=%d&page_texts=0" % (vid, epn)
        body = self._get_page(path, must='"video_url"')
        if not body:
            return ""
        try:
            res = json.loads(body)
        except Exception:
            return ""
        if res.get("status") not in (1, None):
            return ""
        data = res.get("data") or {}
        return str(data.get("video_url") or "")

    def _classes(self):
        return [dict(c) for c in CLASSES]

    def _filters(self):
        vals = [{"n": "全部", "v": ""}] + [{"n": n, "v": p} for p, n in TAGS]
        tag_filter = {"key": "tag", "name": "题材", "init": "", "value": vals}
        return {c["type_id"]: [dict(tag_filter)] for c in CLASSES}

    def homeContent(self, filter):
        html = self._get_page("/", must="hg-drama-card")
        items = self._parse_cards(html)[:PAGE_SIZE]
        result = {"class": self._classes(), "list": items}
        if filter:
            result["filters"] = self._filters()
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = str(tid or "ai-duanju")
        extend = extend or {}
        tag = str(extend.get("tag") or "").strip()
        if tag:
            path = "/tag/%s/" % tag if pg <= 1 else "/tag/%s/page/%d/" % (tag, pg)
        else:
            path = "/%s/" % tid if pg <= 1 else "/%s/%d/" % (tid, pg)
        html = self._get_page(path, must="hg-drama-card")
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE}
        items = self._parse_cards(html)
        pc = self._parse_pagecount(html)
        if pc:
            pagecount = pc
        else:
            pagecount = pg + 1 if len(items) >= PAGE_SIZE else pg
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {}
        for k, v in (responses[0] or {}).items():
            if k != "list":
                merged[k] = v
        merged["list"] = [item for response in responses for item in (response.get("list") or [])]
        return merged

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        kw = urllib.parse.quote(str(key or "").strip())
        if not kw:
            return {"list": [], "page": pg, "pagecount": 1}
        path = "/search/keywords/%s/" % kw if pg <= 1 else "/search/keywords/%s/%d/" % (kw, pg)
        html = self._get_page(path, must="hg-drama-card")
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE}
        items = self._parse_cards(html)
        pc = self._parse_pagecount(html)
        if pc:
            pagecount = pc
        else:
            pagecount = pg + 1 if len(items) >= PAGE_SIZE else pg
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        m = re.match(r"^(\d+)@(\d+)$", str(id or ""))
        if not m:
            return {"parse": 0, "msg": "无效播放ID"}
        vid, epn = m.group(1), self._int(m.group(2), 1)
        url = self._fetch_play(vid, epn)
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {"parse": 0, "jx": 0, "url": url, "header": {"User-Agent": UA}}

    def liveContent(self, url):
        return "[]"

    def _proxy_url(self, params):
        if hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        gp = getattr(self, "getProxyUrl", None)
        if gp is not None:
            names = []
            try:
                import inspect
                names = list(inspect.signature(gp).parameters.keys())
            except Exception:
                names = []
            if names and names[0] == "params":
                try:
                    return gp(params, True)
                except Exception:
                    pass
        qs = "&".join("%s=%s" % (k, urllib.parse.quote(str(v))) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

    def _pic_url(self, u):
        u = str(u or "")
        if not u:
            return ""
        try:
            return self._proxy_url({"type": "pic", "url": self._e64(u)})
        except Exception:
            return u

    @staticmethod
    def _e64(s):
        return base64.urlsafe_b64encode(str(s).encode("utf-8")).decode("ascii")

    @staticmethod
    def _d64(s):
        try:
            return base64.urlsafe_b64decode(str(s).encode("ascii")).decode("utf-8", "replace")
        except Exception:
            return str(s)

    @staticmethod
    def _pic_decrypt(raw):
        if not raw:
            return raw
        if raw[:2] == b"\xff\xd8" or raw[:4] == b"\x89PNG" or raw[:4] == b"RIFF" or raw[:4] == b"WEBP":
            return raw
        if _CRYPTO == "crypto":
            try:
                pt = _AES.new(MEDIA_KEY, _AES.MODE_CBC, MEDIA_IV).decrypt(raw)
                return _unpad(pt, 16)
            except Exception:
                return raw
        if _CRYPTO == "cryptography":
            try:
                dec = Cipher(algorithms.AES(MEDIA_KEY), modes.CBC(MEDIA_IV)).decryptor()
                pt = dec.update(raw) + dec.finalize()
                return pt[:-pt[-1]] if pt else raw
            except Exception:
                return raw
        return raw

    @staticmethod
    def _mime(img):
        if img[:2] == b"\xff\xd8":
            return "image/jpeg"
        if img[:4] == b"\x89PNG":
            return "image/png"
        if img[:4] == b"RIFF":
            return "image/webp"
        return "image/jpeg"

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

    def _urlopen_bytes(self, url, timeout=15000):
        try:
            req = urllib.request.Request(url, headers=dict(HEADERS))
            return urllib.request.urlopen(req, timeout=timeout / 1000).read()
        except Exception:
            return b""

    def proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        if params.get("type") != "pic":
            return [404, "text/plain", ""]
        u = self._d64(params.get("url", ""))
        if not u:
            return [404, "text/plain", ""]
        net = getattr(self, "net", None)
        raw = b""
        if net is not None:
            try:
                opts = {"buffer": 3, "headers": dict(HEADERS)}
                if hasattr(net, "reqParts"):
                    if hasattr(net, "_native"):
                        raw = net.reqParts(u, opts)[1]
                    else:
                        raw = net.reqParts(u, json.dumps(opts))[1]
                elif hasattr(net, "req"):
                    resp = net.req(u, opts)
                    raw = resp.get("content", b"") if isinstance(resp, dict) else (resp or b"")
            except Exception:
                raw = b""
        if not raw:
            raw = self._urlopen_bytes(u)
        img = self._pic_decrypt(raw)
        return [200, self._mime(img), self._img_stream(img), {}]

    localProxy = proxy

    @staticmethod
    def _int(x, d=0):
        try:
            return int(x)
        except Exception:
            return dn [200, self._mime(img), self._img_stream(img), {}]

    localProxy = proxy

    @staticmethod
    def _int(x, d=0):
        try:
            return int(x)
        except Exception:
            return d