# -*- coding: utf-8 -*-
# [看剧AI 更新于:2026-12-07]
import json
import re
import time
import hmac
import hashlib
import os
import ssl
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

NAME = "看剧AI"
HOSTS = ["https://kanju.ai", "https://kanju93.com"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 30
SECRET = "557d0e4ae929f438da6bd84412374e6086b8af09b3fed54bf22601d5bf8c54a0"
BUILD_VERSION = "dianyingtiantang-v2026.12.06.1-home-hot-films-cc69ce4aa947-web"
PROTOCOL_VERSION = "2026-07-05.library-v2.playback-v1"
CLIENT_NAME = "dianyingtiantang-frontend"
CLIENT_VERSION = "1.0.0"

CLASSES = [
    {"type_id": "latest", "type_name": "最新"},
    {"type_id": "hot", "type_name": "最热"},
]

GENRES = [
    ("爱情", "爱情"), ("古装", "古装"), ("都市", "都市"), ("悬疑", "悬疑"),
    ("喜剧", "喜剧"), ("奇幻", "奇幻"), ("动作", "动作"), ("科幻", "科幻"),
    ("战神", "战神"), ("逆袭", "逆袭"), ("萌宝", "萌宝"), ("穿越", "穿越"),
    ("重生", "重生"), ("古风", "古风"), ("家庭", "家庭"), ("青春", "青春"),
    ("犯罪", "犯罪"), ("武侠", "武侠"), ("玄幻", "玄幻"), ("系统", "系统"),
    ("宫斗", "宫斗"), ("职场", "职场"), ("末世", "末世"), ("仙侠", "仙侠"),
]
AREAS = [("大陆", "大陆"), ("香港", "香港"), ("台湾", "台湾"), ("日本", "日本"), ("韩国", "韩国"), ("欧美", "欧美")]
LANGS = [("国语", "国语"), ("粤语", "粤语"), ("英语", "英语"), ("韩语", "韩语")]
YEARS = [("2026", "2026"), ("2025", "2025"), ("2024", "2024")]


class Spider(BaseSpider):

    def __init__(self):
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self.options = {}
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self._opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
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
            cfg = {}
        self.options = cfg
        site = (cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
        if site:
            with self._lock:
                self.hosts = [site] + [h for h in self.hosts if h != site]
                self.host = self.hosts[0]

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
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                if hasattr(net, "_native"):
                    resp = net.req(url, opts)
                else:
                    resp = net.req(url, json.dumps(opts))
                if isinstance(resp, dict):
                    return resp
                return {"content": resp or "", "error": None}
            except Exception as e:
                return {"content": "", "error": str(e)}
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
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            if method == "POST":
                body = kw.get("data") or kw.get("body") or {}
                if isinstance(body, dict):
                    data = json.dumps(body).encode()
                elif isinstance(body, str):
                    data = body.encode()
                else:
                    data = body
                headers.setdefault("Content-Type", "application/json")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            opener = self._opener or urllib.request
            with opener.open(req, timeout=timeout) as resp:
                return {"code": resp.getcode() or 0, "content": resp.read().decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _sign_headers(self, method, pathq):
        ts = str(int(time.time() * 1000))
        nonce = os.urandom(16).hex()
        payload = "%s\n%s\n%s\n%s" % (method, pathq, ts, nonce)
        sig = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return {
            "x-ai-movie-timestamp": ts,
            "x-ai-movie-nonce": nonce,
            "x-ai-movie-signature": sig,
            "x-ai-movie-build-version": BUILD_VERSION,
            "x-ai-movie-client-name": CLIENT_NAME,
            "x-ai-movie-client-version": CLIENT_VERSION,
            "x-ai-movie-protocol-version": PROTOCOL_VERSION,
            "Accept": "application/json",
            "User-Agent": UA,
        }

    def _discover_hosts(self):
        try:
            vid = "device:" + os.urandom(8).hex()
            pq = "/v1/sites/home-address?host=kanju.ai"
            h = self._sign_headers("GET", pq)
            h["x-ai-movie-home-address-id"] = vid
            r = self._req("https://kanju.ai" + pq, headers=h, timeout=8000)
            if not r.get("error"):
                d = json.loads(r.get("content", "") or "{}")
                if d.get("enabled") and d.get("domain"):
                    dom = str(d.get("domain") or "")
                    if dom and ("https://" + dom) not in self.hosts:
                        with self._lock:
                            self.hosts.insert(0, "https://" + dom)
        except Exception:
            pass
        try:
            pq = "/v1/runtime/bootstrap"
            r = self._req("https://kanju.ai" + pq, headers=self._sign_headers("GET", pq), timeout=8000)
            if not r.get("error"):
                d = json.loads(r.get("content", "") or "{}")
                ch = str(d.get("canonical_host") or "")
                if ch and ("https://" + ch) not in self.hosts:
                    with self._lock:
                        self.hosts.insert(0, "https://" + ch)
        except Exception:
            pass

    def _hosts_ready(self, force=False):
        with self._lock:
            now = time.time()
            ts = self._cache.get("__hosts_ts") or 0
            if not force and now - ts < 300:
                return
            self._cache["__hosts_ts"] = now
        self._discover_hosts()

    def _api(self, pathq, timeout=20000):
        self._hosts_ready()
        for host in self.hosts:
            url = host.rstrip("/") + pathq
            r = self._req(url, headers=self._sign_headers("GET", pathq), timeout=timeout)
            if r.get("error"):
                continue
            txt = r.get("content", "") or ""
            if isinstance(txt, (bytes, bytearray)):
                txt = txt.decode("utf-8", "replace")
            if not txt:
                continue
            try:
                return json.loads(txt)
            except Exception:
                continue
        return None

    @staticmethod
    def _strip(s):
        return re.sub(r"<[^>]*>", "", str(s or "")).strip()

    def _vod(self, it):
        it = it or {}
        vid = str(it.get("selected_variant_id") or it.get("id") or it.get("variant_id") or "")
        title = it.get("title") or it.get("normalized_title") or vid
        pic = it.get("poster_url") or it.get("vertical_poster") or it.get("cover") or ""
        genres = it.get("genres") or []
        rem = it.get("episode_progress_text") or ""
        if not rem:
            eps = it.get("current_episode_count") or it.get("episode_count")
            if eps:
                rem = "更新至%s集" % eps
        if not rem and genres:
            rem = genres[0]
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": rem,
        }

    def _detail(self, vid):
        d = self._api("/v1/catalog/%s?episodes=window&episode_limit=1" % urllib.parse.quote(vid))
        if not d:
            return {"list": [], "msg": "未找到此影片"}
        eps_data = self._api("/v1/catalog/%s/episodes?limit=300&offset=0&fallback=default" % urllib.parse.quote(vid)) or {}
        episodes = eps_data.get("episodes") or []
        lines = []
        for ep in episodes:
            tok = ep.get("token") or ep.get("id") or ""
            num = ep.get("number") or (len(lines) + 1)
            if not tok:
                continue
            lines.append("第%s集$%s" % (num, tok))
        if not lines:
            lines.append("正片$%s" % vid)
        genres = d.get("genres") or []
        actors = d.get("actors") or []
        m_desc = re.search(r'og:description"\s+content="([^"]*)"', "")
        vod = {
            "vod_id": vid,
            "vod_name": d.get("title") or vid,
            "vod_pic": d.get("poster_url") or "",
            "type_name": d.get("content_kind") or "",
            "vod_year": str(d.get("year") or ""),
            "vod_area": d.get("area") or "",
            "vod_remarks": d.get("episode_progress_text") or ("全%s集" % len(episodes)),
            "vod_director": "",
            "vod_actor": " ".join(actors),
            "vod_content": " / ".join(genres),
            "vod_play_from": "正片",
            "vod_play_url": "#".join(lines),
        }
        return {"list": [vod]}

    def _classes(self):
        return [dict(c) for c in CLASSES]

    def _filters(self):
        gv = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in GENRES]
        av = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in AREAS]
        lv = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in LANGS]
        yv = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in YEARS]
        f = [
            {"key": "genre", "name": "题材", "init": "", "value": gv},
            {"key": "area", "name": "地区", "init": "", "value": av},
            {"key": "language", "name": "语言", "init": "", "value": lv},
            {"key": "year", "name": "年份", "init": "", "value": yv},
        ]
        return {c["type_id"]: [dict(x) for x in f] for c in CLASSES}

    def homeContent(self, filter):
        d = self._api("/v1/browse/catalog?content_kind=short_drama&sort=heat_desc&limit=%d&page=1" % PAGE_SIZE) or {}
        items = d.get("cards") or d.get("items") or []
        result = {"class": self._classes(), "list": [self._vod(x) for x in items]}
        if filter:
            result["filters"] = self._filters()
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = str(tid or "latest")
        extend = extend or {}
        sort = "updated_desc" if tid == "latest" else "heat_desc"
        params = ["content_kind=short_drama", "sort=" + sort, "limit=%d" % PAGE_SIZE, "page=%d" % pg]
        genre = self._extend_val(extend, "genre", "")
        if genre:
            params.append("genre=" + urllib.parse.quote(genre))
        area = self._extend_val(extend, "area", "")
        if area:
            params.append("area=" + urllib.parse.quote(area))
        lang = self._extend_val(extend, "language", "")
        if lang:
            params.append("language=" + urllib.parse.quote(lang))
        year = self._extend_val(extend, "year", "")
        if year:
            params.append("year=" + urllib.parse.quote(year))
        pathq = "/v1/browse/catalog?" + "&".join(params)
        d = self._api(pathq) or {}
        cards = d.get("cards") or d.get("items") or []
        pag = d.get("pagination") or {}
        total = pag.get("total") or 0
        pagecount = pag.get("next_page") or (pg + 1 if pag.get("has_more") else pg)
        return {"list": [self._vod(x) for x in cards], "page": pg, "pagecount": pagecount,
                "limit": PAGE_SIZE, "total": total or 999999}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {}
        for k, v in (responses[0] or {}).items():
            if k != "list":
                merged[k] = v
        merged["list"] = [item for r in responses for item in (r.get("list") or [])]
        return merged

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        kw = urllib.parse.quote(str(key or "").strip())
        if not kw:
            return {"list": [], "page": pg, "pagecount": 1}
        pathq = "/v1/browse/catalog?q=%s&limit=%d&page=%d&intent=catalog_search" % (kw, PAGE_SIZE, pg)
        d = self._api(pathq) or {}
        cards = d.get("cards") or d.get("items") or []
        pag = d.get("pagination") or {}
        pagecount = pag.get("next_page") or (pg + 1 if pag.get("has_more") else pg)
        return {"list": [self._vod(x) for x in cards], "page": pg, "pagecount": pagecount,
                "limit": PAGE_SIZE, "total": pag.get("total") or 999999}

    def playerContent(self, flag, id, vipFlags):
        tok = str(id or "").strip()
        if not tok:
            return {"parse": 0, "msg": "无效播放ID"}
        d = self._api("/v1/playback/resolve/%s" % urllib.parse.quote(tok)) or {}
        url = ""
        for lo in (d.get("line_options") or []):
            u = str(lo.get("url") or "")
            if lo.get("resolved") and u.startswith("http"):
                url = u
                break
        if not url:
            for lo in (d.get("line_options") or []):
                u = str(lo.get("url") or "")
                if u.startswith("http"):
                    url = u
                    break
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {"parse": 0, "jx": 0, "url": url, "header": {"User-Agent": UA}}

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        return [404, "text/plain", ""]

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