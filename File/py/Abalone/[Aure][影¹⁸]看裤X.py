# -*- coding: utf-8 -*-
import json
import re
import time
import threading
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "看裤X"
HOSTS = ["https://kankux.com"]
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
PAGE_SIZE = 24
STYLE = {"type": "rect", "ratio": 0.75}
DEBUG = False

CLASSES = [
    (80, "日韩精品"), (81, "国产主播"), (82, "强奸乱伦"), (83, "人妻系列"), (85, "巨乳尤物"),
    (86, "自慰系列"), (88, "群P换妻"), (89, "教师学生"), (90, "制服诱惑"), (91, "日韩无码"),
    (92, "口交视频"), (93, "AV明星"), (94, "成人动漫"), (95, "颜值正义"), (96, "颜射系列"),
    (97, "吃瓜黑料"), (98, "SM重味"), (99, "直播裸聊"), (100, "酒店探花"), (101, "国产传媒"),
    (102, "欧美劲爆"), (103, "反差母狗"), (104, "AV解说"), (105, "熟女少妇"), (107, "伦理影片"),
    (108, "撸管必看"), (109, "学生空姐"), (111, "野战车震"), (112, "家庭乱伦"), (113, "偷情少妇"),
    (114, "百合女同"), (116, "AI短剧"),
    (60, "91视频"), (61, "麻豆视频"), (62, "成人头条"), (63, "蜜桃传媒"), (64, "皇家华人"),
    (65, "星空传媒"), (66, "精东影业"), (67, "海角社区"), (68, "91制片厂"), (69, "乌鸦传媒"),
    (70, "兔子先生"), (71, "杏吧原创"), (72, "玩偶姐姐"), (73, "mini传媒"), (74, "天美传媒"),
    (75, "大象传媒"), (76, "萝莉社"), (77, "PsychoPorn"), (78, "糖心Vlog"), (79, "性视界"),
    (1, "国产厂牌"), (2, "SM调教"), (3, "强奸迷奸"), (4, "乱伦"), (5, "丝袜制服"),
    (6, "网曝黑料"), (7, "主播网红"), (8, "自拍偷拍"), (9, "素人特摄"), (10, "无码高清"),
    (11, "经典有码"), (12, "性感网红"), (13, "激情H漫"), (14, "学生萝莉"), (15, "伦理三级"),
    (16, "日韩精选"), (17, "国产精选"), (18, "欧美精选"), (19, "VR专区"), (20, "中文字幕"),
    (21, "口交自慰"), (22, "3D"), (23, "群交多P"), (24, "重口调教"), (25, "AI换脸"),
]


class Spider(BaseSpider):

    def __init__(self):
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()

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
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("tag/"):
            tag = unquote(tid.replace("tag/", "", 1))
            items = self._fetch_tag(tag, pg)
            return self._page(items, pg)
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
        url = data.get("url") or ""
        if not url:
            return {"list": [], "msg": "未找到播放地址"}
        play_url = "正片$%s" % url
        tags = data.get("tags") or []
        vod = {
            "vod_id": vid if str(vid).startswith("vod/") else self._vod_id(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_area": "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": "",
            "vod_actor": "、".join(self._clickable("tag", t) for t in tags),
            "vod_content": data.get("description") or "",
            "vod_play_from": "正片",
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
        url = str(id or "").strip()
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



    def _classes(self):
        return [{"type_id": str(i), "type_name": n} for i, n in CLASSES]

    def _home_items(self):
        html = self._get_html(self.host + "/list.php?sort=hot")
        items = self._parse_cards(html)
        return items[:12]

    def _fetch_list(self, tid, pg, extend=None):
        url = self.host + "/list/%s.html" % str(tid).strip()
        if pg and pg > 1:
            url += "?page=%s" % pg
        html = self._get_html(url)
        return self._parse_cards(html)

    def _fetch_search(self, keyword, pg):
        url = self.host + "/search/%s.html" % quote(keyword, safe="")
        if pg and pg > 1:
            url += "?page=%s" % pg
        html = self._get_html(url)
        return self._parse_cards(html)

    def _fetch_tag(self, tag, pg):
        url = self.host + "/tag/%s.html" % quote(tag, safe="")
        if pg and pg > 1:
            url += "?page=%s" % pg
        html = self._get_html(url)
        return self._parse_cards(html)

    def _fetch_detail(self, vid):
        vid = re.sub(r"^vod/", "", str(vid)).strip()
        html = self._get_html(self.host + "/video/%s.html" % vid)
        if not html:
            return None
        from lxml import etree
        tree = etree.HTML(html)
        h1 = tree.xpath("//h1")
        name = re.sub(r"\s+", " ", self._text(h1[0])).strip() if h1 else ""
        pic = self._extract_og(html, "image")
        info = ""
        for sec in tree.xpath("//div[contains(@class,'flex-wrap')]"):
            t = re.sub(r"\s+", " ", self._text(sec)).strip()
            if "分类" in t or "时长" in t or "评分" in t:
                info = t
                break
        category = self._pick(info, "分类")
        duration = self._pick(info, "时长")
        score = self._pick(info, "评分")
        year = ""
        ym = re.search(r"年份\s*[:：]\s*(\d{4})", info)
        if ym:
            year = ym.group(1)
        tags = []
        for a in tree.xpath("//section[contains(.,'标签')]//a[@href]"):
            href = a.get("href") or ""
            m = re.search(r"/tag/([^/]+)\.html", href)
            if m:
                tags.append(unquote(m.group(1)))
        url = self._extract_play_url(vid)
        desc = "%s" % name
        if category:
            desc += "\n分类：%s" % category
        if duration:
            desc += "\n时长：%s" % duration
        if score:
            desc += "\n评分：%s" % score
        return {
            "name": name, "pic": pic, "category": category, "year": year,
            "remarks": duration, "tags": tags, "description": desc, "url": url,
        }

    def _extract_play_url(self, vid):
        vid = re.sub(r"^vod/", "", str(vid)).strip()
        html = self._get_html(self.host + "/video/%s.html" % vid)
        if html:
            url = self._extract_og(html, "video")
            if url:
                return url
            m = re.search(r'"contentUrl"\s*:\s*"(https?://[^"]+)"', html)
            if m:
                return m.group(1)
        ph = self._get_html(self.host + "/play/%s.html" % vid)
        if ph:
            m = re.search(r'"url"\s*:\s*"(https:[^"]*index\.m3u8)"', ph)
            if m:
                return m.group(1)
            m = re.search(r'(https?://[^\s"\']+\.m3u8)', ph)
            if m:
                return m.group(1)
        return ""

    def _fetch_play(self, vid):
        return self._extract_play_url(vid)


    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        from lxml import etree
        tree = etree.HTML(html)
        for card in tree.xpath('//div[contains(@class,"video-card")]'):
            a = card.xpath(".//a[@href]")
            if not a:
                continue
            href = a[0].get("href") or ""
            m = re.search(r"/video/(\d+)\.html", href) or re.search(r"detail\.php\?id=(\d+)", href)
            if not m:
                continue
            vid = m.group(1)
            imgs = card.xpath(".//img")
            pic = imgs[0].get("src") or "" if imgs else ""
            title = ""
            h3a = card.xpath(".//h3//a")
            if h3a:
                title = re.sub(r"\s+", " ", self._text(h3a[0])).strip()
            if not title and imgs:
                title = imgs[0].get("alt") or ""
            remarks = ""
            for div in card.xpath('.//div[contains(@class,"text-xs")]'):
                t = re.sub(r"\s+", " ", self._text(div)).strip()
                if t:
                    remarks = t
                    break
            items.append({"id": vid, "name": title, "pic": pic, "remarks": remarks})
        return items

    def _extract_og(self, html, prop):
        for pat in (
            r'<meta[^>]+property=["\']og:%s["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:%s',
        ):
            m = re.search(pat % prop, html)
            if m:
                return m.group(1)
        return ""

    def _pick(self, text, key):
        if not text:
            return ""
        m = re.search(key + r"\s*[:：]\s*([^\s]+)", text)
        return m.group(1).strip() if m else ""

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or vid,
            "vod_pic": item.get("pic") or "",
            "vod_remarks": item.get("remarks") or "",
        }

    def _vod_id(self, site_id):
        return "vod/%s" % site_id

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"},
                             ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _page(self, items, pg):
        try:
            page = max(1, int(pg))
        except (TypeError, ValueError):
            page = 1
        total = len(items)
        start = (page - 1) * PAGE_SIZE
        has_more = total >= PAGE_SIZE
        return {
            "list": items[start:start + PAGE_SIZE],
            "page": page,
            "pagecount": 9999 if has_more else page,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d

    @staticmethod
    def _text(el):
        return "".join(el.itertext()) if el is not None else ""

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
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "callTimeout", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                return net.req(url, opts) or {}
            except Exception:
                return {}
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        try:
            import urllib.request
            import gzip
            import zlib
            timeout = (kw.get("timeout") or 15000) / 1000.0
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            req = urllib.request.Request(url, headers=headers)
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
