# -*- coding: utf-8 -*-
# [Lvmao影院¹⁸  更新于:2026-11-21 13:20]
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

NAME = "Lvmao影院"
HOSTS = ["https://www.vn012q.vip", "https://www.iur2h0.vip", "https://www.9l99is.vip"]
PUBLISH_PAGE = "https://lvmao.tv"
UA = "Mozilla/5.0 (Linux; Android 13; Pixel) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 23
CACHE_TTL = 1800
DEBUG = False

NOVEL_CATS = [("1", "乡间记趣"), ("2", "人妻美妇"), ("3", "伴侣交换"), ("4", "医生护士"),
              ("5", "午夜怪谈"), ("6", "历史情色"), ("7", "古典情色"), ("8", "另类其他"),
              ("9", "同事之间"), ("10", "同性情色"), ("11", "多人群交"), ("12", "奇幻科幻"),
              ("13", "奇遇物语"), ("14", "学生校园"), ("15", "家庭乱伦"), ("16", "左邻右舍"),
              ("17", "忘年之乐"), ("18", "性爱调教"), ("19", "情色武侠"), ("20", "意外收获"),
              ("21", "教师学生"), ("22", "文学评论"), ("23", "旅游纪事"), ("24", "日本情色"),
              ("25", "明星系列"), ("26", "武侠情色"), ("27", "游戏乐园"), ("28", "现代情色"),
              ("29", "疯狂暴露"), ("30", "知识技巧"), ("31", "粗暴性爱"), ("32", "粗野性交"),
              ("33", "精选作品"), ("34", "纯洁恋情"), ("35", "经典激情"), ("36", "职业制服"),
              ("37", "西洋情色"), ("38", "近亲乱伦"), ("39", "都市生活")]

TAG_CATS = [("tag/绿帽怪癖", "绿帽怪癖"), ("tag/高清无码", "高清无码"), ("tag/校园吃瓜", "校园吃瓜"),
            ("tag/偷窥偷拍", "偷窥偷拍"), ("tag/国产AV", "国产AV"), ("tag/男同女同", "男同女同"),
            ("tag/猎奇重口", "猎奇重口"), ("tag/人妻偷情", "人妻偷情"), ("tag/老头老妇", "老头老妇"),
            ("tag/御姐萝莉", "御姐萝莉"), ("tag/处男处女", "处男处女"), ("tag/热门黑料", "热门黑料"),
            ("tag/黑人巨鸟", "黑人巨鸟"), ("tag/户外车震", "户外车震"), ("tag/中文字幕", "中文字幕"),
            ("tag/网红主播", "网红主播"), ("tag/AI换脸", "AI换脸"), ("tag/性爱课堂", "性爱课堂"),
            ("tag/医生护士", "医生护士"), ("tag/教师学生", "教师学生"), ("tag/家庭乱伦", "家庭乱伦"),
            ("tag/名模空姐", "名模空姐"), ("tag/自慰喷水", "自慰喷水"), ("tag/多人群P", "多人群P"),
            ("tag/催情调情", "催情调情"), ("tag/情趣内衣", "情趣内衣"), ("tag/肛交足交", "肛交足交"),
            ("tag/二次元", "二次元"), ("tag/母狗公狗", "母狗公狗"), ("tag/强奸迷奸", "强奸迷奸"),
            ("tag/领导下属", "领导下属"), ("tag/口爆舔逼", "口爆舔逼"), ("tag/巨乳肥臀", "巨乳肥臀"),
            ("tag/嫖娼约炮", "嫖娼约炮"), ("tag/素人下海", "素人下海"), ("tag/白浆爆射", "白浆爆射"),
            ("tag/按摩技师", "按摩技师"), ("tag/丝袜美腿", "丝袜美腿"), ("tag/知名女优", "知名女优"),
            ("tag/白领制服", "白领制服"), ("tag/电话做爱", "电话做爱"), ("tag/电动玩具", "电动玩具"),
            ("tag/勾引诱惑", "勾引诱惑")]


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._good_host = None
        self._hosts = []
        self._hosts_ts = 0
        self._lock = threading.Lock()
        self._tag_names = {}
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
        if action == "toast":
            return {"msg": "Lvmao影院"}
        return {"msg": "不支持此操作"}

    def homeContent(self, filter):
        classes = [{"type_id": "1", "type_name": "大陆"}, {"type_id": "2", "type_name": "日韩"},
                   {"type_id": "3", "type_name": "欧美"}, {"type_id": "4", "type_name": "动画"},
                   {"type_id": "5", "type_name": "三级"},
                   {"type_id": "tag", "type_name": "标签"},
                   {"type_id": "novel", "type_name": "小说"}]
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = self._home_items()
        return result

    def _filters(self, classes):
        tag_values = [{"n": "全部", "v": "all"}]
        for tid, nm in TAG_CATS:
            tag_values.append({"n": nm, "v": tid})
        tag_filter = {"key": "tag", "name": "标签", "init": "all", "value": tag_values}
        novel_values = [{"n": "全部", "v": "all"}]
        for tid, nm in NOVEL_CATS:
            novel_values.append({"n": nm, "v": "novel/" + tid})
        novel_filter = {"key": "nc", "name": "小说分类", "init": "all", "value": novel_values}
        return {
            "1": [tag_filter], "2": [tag_filter], "3": [tag_filter],
            "4": [tag_filter], "5": [tag_filter],
            "tag": [tag_filter],
            "novel": [novel_filter, tag_filter],
        }

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid == "tag":
            name = self._extend_val(extend, "tag", "all")
            if not name or name == "all":
                items = self._fetch_tag("人妻偷情", pg)
            else:
                items = self._fetch_tag(name.split("/", 1)[1], pg)
        elif tid == "novel":
            nc = self._extend_val(extend, "nc", "all")
            tag = self._extend_val(extend, "tag", "all")
            if nc and nc.startswith("novel/"):
                items = self._fetch_novel_cat(nc.split("/", 1)[1], pg)
            elif tag and tag.startswith("tag/"):
                items = self._fetch_novel_search(tag.split("/", 1)[1], pg)
            else:
                items = self._fetch_novel_cat("1", pg)
        elif tid.startswith("tag/"):
            items = self._fetch_tag(unquote(tid.split("/", 1)[1]), pg)
        elif tid.startswith("novel/"):
            items = self._fetch_novel_cat(unquote(tid.split("/", 1)[1]), pg)
        else:
            items = self._fetch_list(tid, pg, extend)
        return {
            "list": items,
            "page": pg,
            "pagecount": pg if len(items) < PAGE_SIZE else 9999,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for r in responses for item in (r.get("list") or [])]
        return merged

    def _detail(self, vid):
        vid = str(vid or "")
        if vid.startswith("vod/"):
            vid = vid[4:]
        if vid.startswith("novel/"):
            return self._detail_novel(unquote(vid.split("/", 1)[1]))
        html = self._get_html(self.host + "/vd/" + vid + "/")
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        name = self._first(r'<div class="text-lg font-bold mb-2">([^<]+)</div>', html)
        m3u8 = self._first(r'data-m3u8=([^\s>]+)', html)
        mp4 = self._first(r'data-mp4=([^\s>]+)', html)
        dl_base = self._first(r'data-dl-base=([^\s>]+)', html)
        if not m3u8:
            m3u8 = self._first(r'(https?://[^\s"\']+?\.m3u8)', html)
        if mp4 and dl_base:
            mp4 = dl_base.rstrip("/") + "/" + mp4
        pic = self._first(r'data-poster=([^\s>]+)', html)
        if not pic:
            pic = self._first(r'data-src=(https?://[^\s>]+)', html)
        cats = re.findall(r'<a href=/category/[^>]*class=tag-badge[^>]*>([^<]+)</a>', html)
        tags = re.findall(r'<a href=/tags/[^>]*class=tag-badge[^>]*>([^<]+)</a>', html)
        tags = [t for t in tags if t not in ("商务TG", "免费约炮")]
        actors = "、".join(self._clickable("tag", t) for t in tags)
        play_from = "m3u8"
        play_url = "正片$" + m3u8 if m3u8 else ""
        if mp4:
            if play_url:
                play_from = "m3u8$$$mp4"
                play_url = play_url + "$$$正片$" + mp4
            else:
                play_url = "正片$" + mp4
        vod = {
            "vod_id": "vod/" + vid,
            "vod_name": name or vid,
            "vod_pic": self._abs(pic) if pic else "",
            "type_name": "、".join(cats),
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": "",
            "vod_director": "",
            "vod_actor": actors,
            "vod_content": "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _detail_novel(self, nid):
        html = self._get_html(self.host + "/novels/" + nid + "/")
        if not html:
            return {"list": [], "msg": "未找到此小说"}
        name = self._first(r'<h1[^>]*>([^<]+)</h1>', html)
        cat = self._first(r'<a href=/novels/category/\d+/[^>]*>([^<]+)</a>', html)
        date = self._first(r'<div class="text-sm text-gray-400 mb-4"[^>]*>.*?<span>([^<]+)</span>', html, re.S)
        m = re.search(r'<div class=novel-content[^>]*>(.*?)</div>', html, re.S)
        content_html = m.group(1) if m else ""
        text = re.sub(r'<br\s*/?>', '\n', content_html)
        text = re.sub(r'</p>', '\n', text)
        text = re.sub(r'<[^>]+>', '', text)
        text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"')
        text = re.sub(r'\n{2,}', '\n', text).strip()
        vod = {
            "vod_id": "novel/" + nid,
            "vod_name": name or nid,
            "vod_pic": "",
            "type_name": cat or "",
            "vod_year": date or "",
            "vod_area": "",
            "vod_remarks": "小说",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": text,
            "vod_play_from": "正文",
            "vod_play_url": "正文$noveltext:" + nid,
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items = self._fetch_search(str(key or "").strip(), pg)
        return {
            "list": items,
            "page": pg,
            "pagecount": pg if len(items) < 28 else 9999,
            "limit": 28,
            "total": 999999,
        }

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "")
        if url.startswith("noveltext:"):
            nid = url.split(":", 1)[1]
            html = self._get_html(self.host + "/novels/" + nid + "/")
            text = ""
            if html:
                m = re.search(r'<div class=novel-content[^>]*>(.*?)</div>', html, re.S)
                if m:
                    raw = re.sub(r'<br\s*/?>', '\n', m.group(1))
                    raw = re.sub(r'</p>', '\n', raw)
                    text = re.sub(r'<[^>]+>', '', raw)
                    text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"')
                    text = re.sub(r'\n{2,}', '\n', text).strip()
            if not text:
                return {"parse": 0, "msg": "正文加载失败"}
            return {"parse": 0, "url": text, "header": {}}
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {"parse": 0, "url": url, "header": self._string_map({"User-Agent": UA})}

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

    def _fetch_list(self, tid, pg, extend):
        html = self._get_html(self.host + "/category/" + str(tid) + "/" + (("page/%d/" % pg) if pg > 1 else ""))
        items = []
        if html:
            seen = set()
            for m in re.finditer(r'<a href=/vd/(\d+)/[^>]*class="card group"[^>]*>.*?data-src=([^\s>]+)\s+alt=([^<]*?)\s', html, re.S):
                vid, pic, title = m.group(1), m.group(2), m.group(3)
                if vid not in seen:
                    seen.add(vid)
                    items.append(self._vod({"id": vid, "name": title, "pic": pic}))
        return items

    def _fetch_tag(self, name, pg):
        ep = quote(name.encode("utf-8"), safe="")
        html = self._get_html(self.host + "/tags/" + ep + "/" + (("page/%d/" % pg) if pg > 1 else ""))
        items = []
        if html:
            seen = set()
            for m in re.finditer(r'<a href=/vd/(\d+)/[^>]*class="card group"[^>]*>.*?data-src=([^\s>]+)\s+alt=([^<]*?)\s', html, re.S):
                vid, pic, title = m.group(1), m.group(2), m.group(3)
                if vid not in seen:
                    seen.add(vid)
                    items.append(self._vod({"id": vid, "name": title, "pic": pic}))
        return items

    def _fetch_novel_cat(self, cid, pg):
        html = self._get_html(self.host + "/novels/category/" + str(cid) + "/" + (("page/%d/" % pg) if pg > 1 else ""))
        items = []
        if html:
            seen = set()
            for m in re.finditer(r'<a href=/novels/(\d+)/[^>]*class=novel-item[^>]*>([^<]+)</a>', html):
                nid, title = m.group(1), m.group(2)
                if nid not in seen:
                    seen.add(nid)
                    items.append(self._nvod({"id": nid, "name": title}))
        return items

    def _fetch_novel_search(self, name, pg):
        hit = self._cache.get("__nsearch_" + name)
        if hit and time.time() - self._cache_time.get("__nsearch_" + name, 0) < CACHE_TTL:
            ids = hit
        else:
            html = self._get_html(self.host + "/search/?q=" + quote(name.encode("utf-8"), safe=""))
            ids = []
            if html:
                for m in re.finditer(r'<a href=/novels/(\d+)/[^>]*>([^<]{1,60})</a>', html):
                    if m.group(1) not in [x[0] for x in ids]:
                        ids.append((m.group(1), m.group(2)))
            with self._lock:
                self._cache["__nsearch_" + name] = ids
                self._cache_time["__nsearch_" + name] = time.time()
        items = []
        start = (pg - 1) * PAGE_SIZE
        for nid, title in ids[start:start + PAGE_SIZE]:
            items.append(self._nvod({"id": nid, "name": title}))
        return items

    def _fetch_search(self, keyword, pg):
        if not keyword:
            return []
        obj = self._get_json(self.host + "/api/search/video?keyword=" + quote(keyword.encode("utf-8"), safe="") + "&page=%d" % pg)
        data = (obj or {}).get("data") or {}
        items = []
        for it in (data.get("list") or []):
            vid = str(it.get("id") or "")
            if not vid:
                continue
            tags = it.get("tags") or []
            remarks = tags[0] if tags else (it.get("typename") or "")
            items.append(self._vod({"id": vid, "name": it.get("title") or "", "pic": it.get("litpic") or "", "remarks": remarks}))
        return items

    def _home_items(self):
        hit = self._cache.get("__home")
        if hit and time.time() - self._cache_time.get("__home", 0) < CACHE_TTL:
            return hit
        items = []
        html = self._get_html(self.host + "/")
        if html:
            m = re.search(r'id=recommend-grid[^>]*>(.*?)</div>\s*<a[^>]*class=more-btn', html, re.S)
            if not m:
                m = re.search(r'id=recommend-grid[^>]*>(.*?)</div>', html, re.S)
            if m:
                sec = m.group(1)
                seen = set()
                for mm in re.finditer(r'<a href=/vd/(\d+)/[^>]*class="card group"[^>]*>.*?data-src=([^\s>]+)\s+alt=([^<]*?)\s', sec, re.S):
                    vid, pic, title = mm.group(1), mm.group(2), mm.group(3)
                    if vid not in seen:
                        seen.add(vid)
                        items.append(self._vod({"id": vid, "name": title, "pic": pic}))
        if not items:
            for tid in ("1", "2", "3", "4", "5"):
                items.extend(self._fetch_list(tid, 1, {}))
                if len(items) >= PAGE_SIZE:
                    break
        with self._lock:
            self._cache["__home"] = items[:PAGE_SIZE]
            self._cache_time["__home"] = time.time()
        return items[:PAGE_SIZE]

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        pic = item.get("pic") or ""
        return {
            "vod_id": "vod/" + vid,
            "vod_name": item.get("name") or vid,
            "vod_pic": pic if pic.startswith("http") else (self.host + pic if pic else ""),
            "vod_remarks": item.get("remarks") or "",
        }

    def _nvod(self, item):
        item = item or {}
        nid = str(item.get("id") or "")
        return {
            "vod_id": "novel/" + nid,
            "vod_name": item.get("name") or nid,
            "vod_pic": "",
            "vod_remarks": "小说",
        }

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"}, ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _abs(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self.host + u
        return u

    def _first(self, pattern, text, flags=0):
        if not text:
            return ""
        m = re.search(pattern, text, flags)
        return m.group(1).strip() if m else ""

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
    def _string_map(value, name="headers"):
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            return {}
        return {str(k): str(v) for k, v in value.items() if v is not None}

    def _req(self, url, **kw):
        # 强制带浏览器 UA：该站 nginx 会丢弃 okhttp 默认 UA（okhttp/4.x）的请求，
        # FongMi net.req 不设 UA 时撞默认值被 drop → APP 一直转圈
        headers = dict(kw.get("headers") or {})
        if not any(str(k).lower() == "user-agent" for k in headers):
            headers["User-Agent"] = UA
        if "Accept" not in headers and not any(str(k).lower() == "accept" for k in headers):
            headers["Accept"] = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        kw = dict(kw)
        kw["headers"] = headers
        resp = self._req_once(url, **kw)
        return self._follow_redirects(resp, url, kw)

    def _follow_redirects(self, resp, url, kw):
        """net/fetch 不跟随跨域 301/302 时，手动跟随并把 self.host 切到目标域。"""
        for _ in range(3):
            if not isinstance(resp, dict):
                break
            code = resp.get("code") or 0
            if code not in (301, 302, 303, 307, 308):
                break
            loc = self._resp_location(resp)
            if not loc:
                break
            url = self._abs(loc)
            self._adopt_host(url)
            resp = self._req_once(url, **kw)
        return resp

    def _resp_location(self, resp):
        headers = (resp or {}).get("headers") or {}
        if isinstance(headers, dict):
            for k, v in headers.items():
                if str(k).lower() == "location":
                    return str(v or "").strip()
        return ""

    def _adopt_host(self, url):
        m = re.match(r'^(https?://[^/]+)', str(url))
        if not m:
            return
        h = m.group(1)
        self.host = h
        self._good_host = h
        try:
            with self._lock:
                if h not in self.hosts:
                    self.hosts.insert(0, h)
        except Exception:
            pass

    def _req_once(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                if not resp or (isinstance(resp, dict) and resp.get("error")):
                    alt = self._failover(url)
                    if alt:
                        resp = net.req(alt, opts)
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

    def _failover(self, url):
        try:
            for h in self.hosts:
                if h and h not in str(url):
                    return str(url).replace(self.host, h, 1)
        except Exception:
            pass
        return ""

    def _req_urllib(self, url, **kw):
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            data = None
            method = (kw.get("method") or "GET").upper()
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            headers.setdefault("Accept-Language", "zh-CN,zh;q=0.9")
            if method == "POST":
                body = kw.get("data") or kw.get("body") or {}
                if isinstance(body, dict):
                    data = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in body.items()).encode()
                else:
                    data = body.encode() if isinstance(body, str) else body
                headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            opener = self._opener or urllib.request
            try:
                resp = opener.open(req, timeout=timeout)
            except Exception:
                alt = self._failover(url)
                if not alt:
                    raise
                req = urllib.request.Request(alt, data=data, headers=headers, method=method)
                resp = opener.open(req, timeout=timeout)
                m = re.match(r'^(https?://[^/]+)', alt)
                if m:
                    self.host = m.group(1)
                    self._good_host = m.group(1)
            with resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
                code = resp.getcode() or 0
                try:
                    self._adopt_host(resp.geturl())
                except Exception:
                    pass
                return {"code": code, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _resp_dict(self, resp):
        if isinstance(resp, dict):
            return resp
        if isinstance(resp, str):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        return {"code": 0, "content": "", "headers": {}, "error": str(resp)}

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
            if content and str(url).startswith(self.host):
                self._good_host = self.host
            # 截断检测：完整 HTML 页以 doctype/html 开头且应含 </html>，缺失则重试
            low = content.strip().lower()
            if low.startswith(("<!doctype", "<html")) and "</html>" not in low:
                continue
            return content
        return content

    def _get_json(self, url, **kw):
        try:
            text = self._get_html(url, **kw)
            return json.loads(text) if text else {}
        except Exception:
            return {}