# -*- coding: utf-8 -*-
# [Vv视频¹⁸  更新于:2026-11-15 22:15]
import re, json, time, base64, hashlib, uuid, urllib.parse
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        pass

try:
    from Crypto.Cipher import AES as _AES
    HAS_AES = True
except Exception:
    HAS_AES = False

try:
    from lxml import etree
except Exception:
    etree = None

NAME = "Vv视频"
HOST = "https://apissss.xn--d9u11dw2l41at78afwi.xn--fiqs8s"
M3U8_HOST = "https://m338.xn--d9u11dw2l41at78afwi.xn--fiqs8s"
CHANNEL = "vvsp"
IMG_AES_KEY = b"H0Z%7n#k$H8*M7xSE^N@8xXZPG*RZ&wY"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 600
HOST_TTL = 3600


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOST
        self._cache = {}
        self._cache_time = {}
        self._tok = None
        self._tok_ts = 0
        self._cdn = None
        self._cdn_ts = 0
        self._lock = None
        try:
            import threading
            self._lock = threading.Lock()
        except Exception:
            self._lock = None

    def init(self, extend=""):
        pass

    def getDependence(self):
        return []

    def destroy(self):
        pass

    def isVideoFormat(self, url):
        return url.endswith(".m3u8") or ".m3u8" in url

    def manualVideoCheck(self):
        return False

    def action(self, action):
        if action == "player":
            return {"msg": "播放地址已复制，请手动打开"}
        if action == "toast":
            return {"msg": "ok"}

    def _resp_dict(self, resp):
        if isinstance(resp, dict):
            return resp
        if isinstance(resp, str):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        if isinstance(resp, (bytes, bytearray)):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        return {"code": 0, "content": "", "headers": {}, "error": str(resp)}

    def _req(self, url, **kw):
        net = getattr(self, 'net', None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "callTimeout", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                if (kw.get("method") == "POST" and isinstance(resp, dict)
                        and resp.get("code") in (400, 404, 405)):
                    return self._req_urllib(url, **kw)
                return self._resp_dict(resp)
            except Exception:
                return self._req_urllib(url, **kw)
        fetch = getattr(self, "fetch", None)
        if fetch is not None and callable(fetch):
            try:
                headers = dict(kw.get("headers") or {})
                timeout = (kw.get("timeout") or 15000) / 1000.0
                furl = url
                params = kw.get("params")
                if params:
                    sep = "&" if "?" in url else "?"
                    furl = url + sep + "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
                method = (kw.get("method") or "GET").upper()
                json_body = None
                form_body = None
                if method == "POST":
                    body = kw.get("data") or kw.get("body") or {}
                    pt = kw.get("postType") or "json"
                    if pt == "json" and isinstance(body, dict):
                        json_body = body
                    elif isinstance(body, dict):
                        form_body = body
                    else:
                        form_body = body
                rsp = fetch(furl, headers=headers, timeout=timeout, method=method,
                            data=form_body, json=json_body)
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
            import urllib.request, gzip, zlib
            timeout = (kw.get("timeout") or 15000) / 1000.0
            data = None
            method = (kw.get("method") or "GET").upper()
            params = kw.get("params")
            if params:
                sep = "&" if "?" in url else "?"
                url = url + sep + "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            if method == "POST":
                pt = (kw.get("postType") or "json")
                body = kw.get("data") or kw.get("body") or {}
                if pt == "json" and isinstance(body, (dict, list)):
                    data = json.dumps(body).encode()
                    headers.setdefault("Content-Type", "application/json; charset=utf-8")
                elif isinstance(body, dict):
                    data = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in body.items()).encode()
                    headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
                elif isinstance(body, str):
                    data = body.encode()
                else:
                    data = body
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
                if kw.get("buffer") == 3:
                    return {"code": resp.getcode() or 0, "content": raw, "headers": dict(resp.headers), "error": None}
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _xor_dec(self, data, key):
        if not data or not key:
            return None
        try:
            key = key.encode() if isinstance(key, str) else key
            raw = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
            return bytes([raw[i] ^ key[i % len(key)] for i in range(len(raw))])
        except Exception:
            return None

    def _token(self, force=False):
        now = time.time()
        if not force and self._tok and now - self._tok_ts < 1500:
            return self._tok
        try:
            seed = str(uuid.uuid4())
            fp = hashlib.sha256(("video-view:v1|" + seed).encode()).hexdigest()
            resp = self._req(HOST + "/api-user/v2/login/fingerprint?channel=" + CHANNEL,
                             method="POST", postType="json", data={"fingerprint": fp}, timeout=15000)
            if not resp or resp.get("error"):
                return self._tok
            ct = resp.get("content", ""); ct = ct.decode("utf-8", "replace") if isinstance(ct, (bytes, bytearray)) else ct; obj = json.loads(ct)
            data = obj.get("data")
            if isinstance(data, str):
                dec = self._xor_dec(data, obj.get("key", ""))
                if dec:
                    obj2 = json.loads(dec.decode("utf-8", "replace"))
                    tok = obj2.get("accessToken") or ""
                    if tok:
                        self._tok = tok
                        self._tok_ts = now
                        return tok
            return self._tok
        except Exception:
            return self._tok

    def _api_v2(self, path, params=None, method="GET", auth=False):
        params = dict(params or {})
        params.setdefault("channel", CHANNEL)
        url = HOST + path
        headers = {}
        if auth:
            tok = self._token()
            if tok:
                headers["Authorization"] = "Bearer " + tok
        if method == "POST":
            resp = self._req(url, method="POST", postType="json", data=params, headers=headers, timeout=15000)
        else:
            resp = self._req(url, params=params, headers=headers, timeout=15000)
        if not resp or resp.get("error"):
            return {}
        try:
            ct = resp.get("content", ""); ct = ct.decode("utf-8", "replace") if isinstance(ct, (bytes, bytearray)) else ct; obj = json.loads(ct)
        except Exception:
            return {}
        data = obj.get("data")
        if isinstance(data, str) and obj.get("key"):
            dec = self._xor_dec(data, obj["key"])
            if dec:
                try:
                    return json.loads(dec.decode("utf-8", "replace"))
                except Exception:
                    return {}
        return obj

    def _cdn_host(self):
        now = time.time()
        if self._cdn and now - self._cdn_ts < HOST_TTL:
            return self._cdn
        try:
            obj = self._api_v2("/api/v2/home/public/cdn/index", {})
            hosts = []
            for it in (obj.get("list") or []):
                u = it.get("videoUrl") or ""
                if u and u not in hosts:
                    hosts.append(u)
            if hosts:
                self._cdn = hosts
                self._cdn_ts = now
                return hosts
        except Exception:
            pass
        return ["https://ww988.sseyy2.uno"]

    def _cdn_pic(self, rel):
        if not rel:
            return ""
        rel = str(rel)
        if rel.startswith("http"):
            return rel
        hosts = self._cdn_host()
        return (hosts[0] if hosts else "https://ww988.sseyy2.uno") + "/encryption-ts" + rel
    def _classes(self):
        return [
            {"type_id": "video", "type_name": "视频"},
            {"type_id": "short", "type_name": "短视频"},
            {"type_id": "live", "type_name": "直播"},
        ]

    def _cate_long(self):
        obj = self._api_v2("/api/v2/home/public/video/cate/list", {"type": "long"})
        arr = []
        for it in (obj.get("list") or []):
            tid = str(it.get("id") or "")
            nm = it.get("title") or tid
            if tid and nm:
                arr.append({"n": nm, "v": tid})
        return arr

    def _cate_short(self):
        obj = self._api_v2("/api/v2/home/public/video/cate/list", {"type": "short"})
        arr = []
        for it in (obj.get("list") or []):
            tid = str(it.get("id") or "")
            nm = it.get("title") or tid
            if tid and nm:
                arr.append({"n": nm, "v": tid})
        return arr

    def _novel_cates(self):
        obj = self._api_v2("/api/v2/home/public/novel/cate/list", {})
        arr = []
        for it in (obj.get("list") or []):
            tid = str(it.get("id") or "")
            nm = it.get("title") or tid
            if tid and nm:
                arr.append({"n": nm, "v": tid})
        return arr

    def _live_countries(self):
        obj = self._api_v2("/api/v2/home/public/video/cate/list", {"type": "long"})
        return [{"n": "全部", "v": ""}]

    def _filters(self):
        order_v = [
            {"n": "最新", "v": "last"},
            {"n": "热门", "v": "hot"},
            {"n": "每日精选", "v": "good"},
        ]
        vf = {
            "key": "order", "name": "排序", "init": "last",
            "value": order_v,
        }
        tf = {
            "key": "type", "name": "类型", "init": "all",
            "value": [{"n": "全部", "v": "all"}] + self._cate_long(),
        }
        sf = {
            "key": "order", "name": "排序", "init": "last",
            "value": order_v,
        }
        stf = {
            "key": "type", "name": "类型", "init": "all",
            "value": [{"n": "全部", "v": "all"}] + self._cate_short(),
        }
        nf = {
            "key": "listType", "name": "排序", "init": "hot",
            "value": [{"n": "热门", "v": "hot"}, {"n": "最新", "v": "last"}, {"n": "精选", "v": "good"}],
        }
        ncf = {
            "key": "cate", "name": "分类", "init": "all",
            "value": [{"n": "全部", "v": "all"}] + self._novel_cates(),
        }
        ntf = {
            "key": "type", "name": "类型", "init": "all",
            "value": [{"n": "全部", "v": "all"}, {"n": "小说", "v": "novel"}, {"n": "漫画", "v": "cartoon"}],
        }
        lf = {
            "key": "country", "name": "国家", "init": "all",
            "value": [{"n": "全部", "v": "all"}],
        }
        return {
            "video": [vf, tf],
            "short": [sf, stf],
            "live": [lf],
        }

    def _pic(self, item):
        thumb = item.get("thumb") or ""
        if not thumb:
            return ""
        url = self._cdn_pic(thumb)
        if not url:
            return ""
        enc = urllib.parse.quote(base64.b64encode(url.encode("utf-8")).decode("utf-8"), safe="")
        return self._proxy_url({"type": "img", "url": enc})

    def _vod(self, item, prefix="v"):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        remarks = item.get("labelTitles") or item.get("classifyTitles") or item.get("remarks") or ""
        if isinstance(remarks, list):
            remarks = ",".join(str(x) for x in remarks)
        return {
            "vod_id": prefix + vid,
            "vod_name": item.get("title") or item.get("name") or vid,
            "vod_pic": self._pic(item),
            "vod_remarks": str(remarks or ""),
        }

    def _novel_vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        remarks = item.get("lastUpdateChapter") or item.get("pubStatus") or item.get("cateName") or ""
        return {
            "vod_id": "n" + vid,
            "vod_name": item.get("title") or vid,
            "vod_pic": self._pic(item),
            "vod_remarks": str(remarks or "")[:20],
        }

    def _live_vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        remarks = item.get("country") or ""
        return {
            "vod_id": "l" + vid,
            "vod_name": item.get("title") or item.get("username") or vid,
            "vod_pic": item.get("cover") or item.get("avatar") or "",
            "vod_remarks": "%s | %s人" % (remarks or "", item.get("viewerCount") or 0),
        }

    def _list(self, data):
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []
        for k in ("list", "items", "records", "lives"):
            v = data.get(k)
            if isinstance(v, list):
                return v
        d = data.get("data")
        if isinstance(d, dict):
            for k in ("list", "items", "records", "lives"):
                v = d.get(k)
                if isinstance(v, list):
                    return v
        return []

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

    def _pagecount(self, total, size=PAGE_SIZE):
        try:
            return max(1, (int(total) + size - 1) // size)
        except Exception:
            return 9999

    def homeContent(self, filter):
        try:
            classes = self._classes()
            return {"class": classes, "filters": self._filters()}
        except Exception:
            return {"class": self._classes(), "filters": {}}

    def homeVideoContent(self):
        return {}
    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid)
        pg = str(pg or "1")
        try:
            items = []
            pagecount = 9999
            if tid == "video":
                order = self._extend_val(extend, "order", "last")
                typeid = self._extend_val(extend, "type", "all")
                if typeid == "all":
                    typeid = "0"
                obj = self._api_v2("/api/v2/home/public/video/list", {
                    "page": pg, "limit": PAGE_SIZE, "type": order,
                    "videoType": "long", "typeId": typeid,
                })
                items = self._list(obj)
                pagecount = self._pagecount(obj.get("total"))
            elif tid == "short":
                order = self._extend_val(extend, "order", "last")
                typeid = self._extend_val(extend, "type", "all")
                if typeid == "all":
                    typeid = "0"
                obj = self._api_v2("/api/v2/home/public/video/list", {
                    "page": pg, "limit": PAGE_SIZE, "type": order,
                    "videoType": "short", "typeId": typeid,
                })
                items = self._list(obj)
                pagecount = self._pagecount(obj.get("total"))
            elif tid == "novel":
                lt = self._extend_val(extend, "listType", "hot")
                cate = self._extend_val(extend, "cate", "all")
                typ = self._extend_val(extend, "type", "all")
                params = {"page": pg, "limit": PAGE_SIZE, "listType": lt}
                if cate != "all":
                    params["listTypeId"] = cate
                if typ != "all":
                    params["type"] = typ
                obj = self._api_v2("/api/v2/home/public/novel/list", params)
                items = self._list(obj)
                pagecount = self._pagecount(obj.get("total"))
            elif tid == "live":
                country = self._extend_val(extend, "country", "all")
                body = {"page": self._int(pg, 1), "limit": PAGE_SIZE, "id": 0}
                if country != "all":
                    body["country"] = country
                obj = None
                for attempt in range(3):
                    obj = self._api_v2("/api/live/index", body, method="POST", auth=True)
                    if obj and obj.get("code") in (0, 200):
                        break
                    obj = None
                items = self._list(obj)
                d = obj.get("data") if isinstance(obj, dict) else None
                total = d.get("total") if isinstance(d, dict) else obj.get("total")
                pagecount = self._pagecount(total) if total else 9999
            if tid == "live":
                return {"list": [self._live_vod(it) for it in items], "pagecount": pagecount}
            pre = "v" if tid == "video" else "s"
            return {"list": [self._vod(it, pre) for it in items], "pagecount": pagecount}
        except Exception:
            return {"list": [], "pagecount": 0}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for vid in ids:
            vid = str(vid)
            try:
                if vid.startswith("v"):
                    r = self._video_detail(vid[1:])
                elif vid.startswith("s"):
                    r = self._video_detail(vid[1:])
                elif vid.startswith("n"):
                    r = self._novel_detail(vid[1:])
                elif vid.startswith("l"):
                    r = self._live_detail(vid[1:])
                else:
                    r = self._video_detail(vid)
            except Exception:
                r = {"list": []}
            responses.append(r)
        merged = {}
        for r in responses:
            if isinstance(r, dict):
                for k, v in r.items():
                    if k != "list" and v is not None:
                        merged.setdefault(k, v)
        merged["list"] = [it for r in responses for it in (r.get("list") or [])]
        return merged

    def _strip_html(self, t):
        t = re.sub(r"<img[^>]*>", "", t or "")
        t = re.sub(r"<[^>]+>", "", t or "")
        return re.sub(r"\s+", " ", t or "").strip()

    def _video_detail(self, vid):
        obj = self._api_v2("/api/v2/home/public/video/long/detail", {"id": vid})
        if not obj or not obj.get("id"):
            return {"list": []}
        remarks = obj.get("labelTitles") or obj.get("classifyTitles") or ""
        if isinstance(remarks, list):
            remarks = ",".join(str(x) for x in remarks)
        content = self._strip_html(obj.get("content") or "")
        year = (obj.get("createdAt") or "")[:4]
        actor = obj.get("actor") or obj.get("author") or ""
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": obj.get("title") or vid,
                "vod_pic": self._pic(obj),
                "vod_remarks": str(remarks or ""),
                "vod_year": str(year or ""),
                "vod_actor": str(actor or ""),
                "vod_content": content,
                "vod_play_from": "正片",
                "vod_play_url": "正片$%s" % vid,
            }]
        }

    def _novel_detail(self, vid):
        obj = self._api_v2("/api/v2/home/public/novel/detail", {"id": vid})
        if not obj or not obj.get("id"):
            return {"list": []}
        author = obj.get("author") or ""
        intro = self._strip_html(obj.get("intro") or "")
        chap = self._api_v2("/api/v2/home/public/novel/chapter/list",
                            {"pid": vid, "page": 1, "limit": 500, "order": "asc"})
        froms, urls = [], []
        eps = self._list(chap)
        if eps:
            froms.append("章节")
            parts = []
            for ep in eps:
                name = ep.get("title") or ""
                href = ep.get("href") or ""
                cid = str(ep.get("id") or "")
                typ = ep.get("type") or "novel"
                if href:
                    u = self._cdn_pic(href)
                    enc = urllib.parse.quote(base64.b64encode(u.encode("utf-8")).decode("utf-8"), safe="")
                    purl = self._proxy_url({"type": "text", "url": enc})
                    parts.append("%s$%s" % (name or cid, purl))
                else:
                    u = self._proxy_url({"type": "cartoon", "url": cid, "pid": vid})
                    parts.append("%s$%s" % (name or cid, u))
            if parts:
                urls.append("#".join(parts))
        vod_play_url = urls[0] if urls else ""
        vod_play_from = froms[0] if froms else ""
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": obj.get("title") or vid,
                "vod_pic": self._pic(obj),
                "vod_remarks": str(obj.get("pubStatus") or ""),
                "vod_actor": author,
                "vod_content": intro,
                "vod_play_from": vod_play_from,
                "vod_play_url": vod_play_url,
            }]
        }

    def _live_detail(self, vid):
        obj = self._api_v2("/api/live/detail", {"id": int(vid)}, method="POST", auth=True)
        if isinstance(obj, dict) and isinstance(obj.get("data"), dict):
            obj = obj["data"]
        if not obj or not obj.get("id"):
            return {"list": []}
        title = obj.get("title") or obj.get("username") or vid
        cover = obj.get("cover") or obj.get("avatar") or ""
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": cover,
                "vod_remarks": "%s人" % (obj.get("viewerCount") or 0),
                "vod_content": obj.get("description") or "",
                "vod_play_from": "",
                "vod_play_url": "",
            }]
        }

    def searchContent(self, key, quick, pg="1"):
        pg = str(pg or "1")
        try:
            obj = self._api_v2("/api/v2/home/public/video/search", {"keyword": key, "page": pg})
            items = self._list(obj)
            if items:
                return {"list": [self._vod(it, "v") for it in items]}
            obj = self._api_v2("/api/v2/home/public/novel/search", {"keyword": key, "page": pg})
            items = self._list(obj)
            if items:
                return {"list": [self._novel_vod(it) for it in items]}
        except Exception:
            pass
        return {"list": []}
    def playerContent(self, flag, id, vipFlags):
        try:
            id = str(id or "")
            if not id:
                return {}
            if id.startswith("http"):
                return {"parse": 0, "url": id}
            tok = self._token()
            if not tok:
                return {}
            master = ""
            for _ in range(3):
                obj = self._api_v2("/api/v2/home/user/video/play/url", {"id": id}, auth=True)
                master = (obj or {}).get("masterUrl") or ""
                if master:
                    break
            if not master:
                return {}
            if master.startswith("/"):
                master = M3U8_HOST + master
            enc = urllib.parse.quote(base64.b64encode(master.encode("utf-8")).decode("utf-8"), safe="")
            pu = self._proxy_url({"type": "hls", "url": enc})
            return {"parse": 0, "playUrl": pu, "url": pu}
        except Exception:
            return {}

    def liveContent(self, url):
        return ""

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _proxy_url(self, params):
        if hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "proxyUrl"):
            try:
                return net.proxyUrl(params, True)
            except Exception:
                pass
        gp = getattr(self, "getProxyUrl", None)
        if gp is not None:
            try:
                import inspect
                names = list(inspect.signature(gp).parameters.keys())
                if names and names[0] == "params":
                    return gp(params, True)
                base = str(gp(True))
                qs = ""
                if isinstance(params, dict) and params:
                    qs = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
                if "/proxy" in base:
                    return base + ("&" + qs if qs else "")
                base_np = base.split("?")[0].rstrip("/")
                return base_np + "/proxy?do=py" + ("&" + qs if qs else "")
            except Exception:
                pass
        qs = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

    def _get_hls(self, url):
        tok = self._token()
        headers = {"Authorization": "Bearer " + tok} if tok else {}
        for _ in range(3):
            resp = self._req(url, headers=headers, timeout=15000)
            if not resp or resp.get("error") or resp.get("code") != 200:
                resp = self._req_urllib(url, headers=headers, timeout=15000)
            if resp and not resp.get("error") and resp.get("code") == 200:
                ct = resp.get("content", "")
                return ct.decode("utf-8", "replace") if isinstance(ct, (bytes, bytearray)) else ct
        return ""

    def _hls_master(self, params):
        url = self._b64_url(params.get("url", ""))
        if not url:
            return [404, "text/plain", ""]
        text = self._get_hls(url)
        if not text:
            return [404, "text/plain", "master unavailable"]
        out = []
        for line in text.split("\n"):
            s = line.strip()
            if s and not s.startswith("#"):
                vurl = M3U8_HOST + s if s.startswith("/") else s
                enc = urllib.parse.quote(base64.b64encode(vurl.encode("utf-8")).decode("utf-8"), safe="")
                pu = self._proxy_url({"type": "hlsv", "url": enc})
                out.append(pu)
            else:
                out.append(line)
        body = "\n".join(out).encode("utf-8")
        return [200, "application/vnd.apple.mpegurl", body, {"Content-Type": "application/vnd.apple.mpegurl"}]

    def _hls_variant(self, params):
        url = self._b64_url(params.get("url", ""))
        if not url:
            return [404, "text/plain", ""]
        text = self._get_hls(url)
        if not text:
            return [404, "text/plain", "variant unavailable"]
        out = []
        for line in text.split("\n"):
            s = line.strip()
            if s.startswith("#EXT-X-KEY"):
                m = re.search(r'URI="([^"]+)"', line)
                if m:
                    ku = m.group(1)
                    if ku.startswith("/"):
                        ku = M3U8_HOST + ku
                    line = line.replace(m.group(1), ku)
            elif s and not s.startswith("#"):
                seg = s
                if seg.startswith("/"):
                    seg = self._seg_host() + seg
                enc = urllib.parse.quote(base64.b64encode(seg.encode("utf-8")).decode("utf-8"), safe="")
                line = self._proxy_url({"type": "ts", "url": enc})
            out.append(line)
        body = "\n".join(out).encode("utf-8")
        return [200, "application/vnd.apple.mpegurl", body, {"Content-Type": "application/vnd.apple.mpegurl"}]

    def _seg_host(self):
        return "https://ww988.sseyy2.uno"

    def _site_host(self):
        return "https://apissss.xn--d9u11dw2l41at78afwi.xn--fiqs8s"

    def _do_proxy_ts(self, params):
        url = self._b64_url(params.get("url", ""))
        if not url:
            return [404, "text/plain", ""]
        headers = {"User-Agent": UA, "Accept": "*/*"}
        ref = self._site_host()
        if ref:
            headers["Referer"] = ref
        resp = self._req(url, headers=headers, timeout=20000, buffer=3)
        if resp and not resp.get("error") and resp.get("code") == 200:
            raw = resp.get("content") or b""
            if raw:
                return [200, "video/mp2t", self._img_stream(raw), {}]
        raw = self._fetch_bytes(url)
        if raw:
            return [200, "video/mp2t", self._img_stream(raw), {}]
        return [404, "text/plain", ""]

    def _b64_url(self, v):
        if not v:
            return ""
        s = str(v)
        try:
            s = urllib.parse.unquote(s)
        except Exception:
            pass
        try:
            return base64.b64decode(s.encode("utf-8")).decode("utf-8")
        except Exception:
            return s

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

    def _detect_img(self, data):
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:4] in (b"GIF8",):
            return "image/gif"
        return ""

    def _fetch_bytes(self, url):
        if not url:
            return b""
        net = getattr(self, "net", None)
        if net is not None:
            try:
                resp = net.req(url, {"timeout": 20000, "buffer": 3, "headers": {"User-Agent": UA, "Accept": "*/*"}})
                if isinstance(resp, dict):
                    return resp.get("content") or b""
                if isinstance(resp, (bytes, bytearray)):
                    return bytes(resp)
                if isinstance(resp, str):
                    return resp.encode("utf-8", "replace")
                return b""
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate",
            })
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read()
        except Exception:
            return b""

    def _aes_dec(self, raw):
        if not raw or len(raw) <= 16:
            return None
        if HAS_AES:
            try:
                iv = raw[:16]
                ct = raw[16:]
                pt = _AES.new(IMG_AES_KEY, _AES.MODE_CBC, iv).decrypt(ct)
                pad = pt[-1]
                if 0 < pad <= 16:
                    pt = pt[:-pad]
                return pt
            except Exception:
                return None
        return None

    def _do_proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        t = params.get("type")
        if t == "img":
            url = urllib.parse.unquote(params.get("url", "")).strip()
            if not url:
                return [404, "text/plain", ""]
            try:
                url = base64.b64decode(url.encode("utf-8")).decode("utf-8")
            except Exception:
                pass
            raw = self._fetch_bytes(url)
            if not raw:
                return [404, "text/plain", ""]
            mime = self._detect_img(raw)
            if mime:
                return [200, mime, self._img_stream(raw), {}]
            dec = self._aes_dec(raw)
            if dec:
                mime = self._detect_img(dec)
                if mime:
                    return [200, mime, self._img_stream(dec), {}]
            return [404, "text/plain", "Image decrypt failed"]
        if t == "text":
            url = urllib.parse.unquote(params.get("url", "")).strip()
            if not url:
                return [404, "text/plain", ""]
            try:
                url = base64.b64decode(url.encode("utf-8")).decode("utf-8")
            except Exception:
                pass
            raw = self._fetch_bytes(url)
            if not raw:
                return [404, "text/plain", ""]
            dec = self._aes_dec(raw)
            if dec:
                return [200, "text/plain; charset=utf-8", dec, {}]
            mime = self._detect_img(raw)
            if mime:
                return [200, mime, self._img_stream(raw), {}]
            return [200, "text/plain; charset=utf-8", raw, {}]
        if t == "cartoon":
            return self._cartoon_proxy(params)
        if t == "hls":
            return self._hls_master(params)
        if t == "hlsv":
            return self._hls_variant(params)
        if t == "ts":
            return self._do_proxy_ts(params)
        return [404, "text/plain", ""]

    def _cartoon_proxy(self, params):
        pid = params.get("pid") or ""
        cid = params.get("url") or ""
        if not pid or not cid:
            return [404, "text/plain", ""]
        try:
            obj = self._api_v2("/api/v2/home/public/novel/chapter/detail", {"pid": pid, "id": cid})
            content = obj.get("contentList") or []
            lines = ["#EXTM3U", "#EXT-X-VERSION:3", "#EXT-X-TARGETDURATION:3"]
            for it in content:
                href = it.get("href") or ""
                if not href:
                    continue
                u = self._cdn_pic(href)
                enc = urllib.parse.quote(base64.b64encode(u.encode("utf-8")).decode("utf-8"), safe="")
                pu = self._proxy_url({"type": "img", "url": enc})
                lines.append("#EXTINF:3.000000,")
                lines.append(pu)
            lines.append("#EXT-X-ENDLIST")
            return [200, "application/vnd.apple.mpegurl", "\n".join(lines).encode("utf-8"), {}]
        except Exception:
            return [404, "text/plain", ""]
