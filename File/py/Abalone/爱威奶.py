# -*- coding: utf-8 -*-
"""爱威奶（AVNight）TVBox / 影视仓 / FongMi Python 源 —— 游客免登录版。

走 App 自带的「游客」注册接口（202306/visitor）拿临时 JWT，之后的
列表 / 分类 / 搜索 / 详情 / 播放源 都用这个游客票据请求，不需要登录账号。
详情接口返回的是 AES 加密体（key = md5("a@v*9$QAQ"+时间串)，iv = 时间串+"#"），
本文件用纯标准库解密，不依赖任何第三方包。

用法：把本文件放到能访问到的 HTTP 地址（或客户端支持的本地路径），
在 TVBox 配置里加一个站点：
    {"key":"aiwainai","name":"爱威奶(游客)","type":3,"api":"<本文件URL>",
     "searchable":1,"quickSearch":1,"filterable":0}
"""
import base64
import hashlib
import json
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

try:
    from base.spider import Spider as _Base
except Exception:
    try:
        import sys
        sys.path.append("..")
        from base.spider import Spider as _Base
    except Exception:
        _Base = object

NAME = "爱威奶"
UA = "okhttp/4.9.3"
TIMEOUT = 20

# cover hosts return "a" + base64(image) text; the shell cover loader does
# not dispatch proxy://, so covers are decoded in-script and inlined as
# data URIs. Oversize or failed fetches fall back to the proxy:// form.
_INLINE_MAX = 160 * 1024
_PIC_TIMEOUT = 8
_PIC_CACHE = {}
_PIC_CACHE_MAX = 400

HOSTS = [
    "https://apiw.shssukj.com/v3/",
    "https://apih4.shssukj.com/v3/",
    "https://apit.shssukj.com/v3/",
    "https://api.atzxyff.com/v3/",
]

# 固定分类（tid -> 名称）
CLASSES = [
    {"type_id": "new", "type_name": "最新更新"},
    {"type_id": "actors", "type_name": "演员库"},
    {"type_id": "top", "type_name": "热门排行"},
    {"type_id": "tagged", "type_name": "中字无码"},
    {"type_id": "rank", "type_name": "VIP榜单"},
    {"type_id": "wumi", "type_name": "WUMI动漫"},
    {"type_id": "g:2323:ngs", "type_name": "美少女"},
    {"type_id": "g:142:ngs", "type_name": "巨乳"},
    {"type_id": "g:1209:ngs", "type_name": "美女"},
    {"type_id": "g:1364:ngs", "type_name": "可爱"},
    {"type_id": "g:1658:ngs", "type_name": "性感"},
    {"type_id": "g:1597:ngs", "type_name": "素人"},
    {"type_id": "g:5301:ngs", "type_name": "丝袜"},
    {"type_id": "g:3227:ngs", "type_name": "高潮"},
    {"type_id": "g:135:ngs", "type_name": "人妻"},
    {"type_id": "g:105:ngs", "type_name": "乱伦"},
    {"type_id": "g:38:ngs", "type_name": "国产"},
    {"type_id": "g:515:ngs", "type_name": "学生"},
    {"type_id": "g:141:ngs", "type_name": "FC2"},
    {"type_id": "g:144:ngs", "type_name": "泳装"},
    {"type_id": "g:23772:ngs", "type_name": "YT精选"},
]


# ----------------------------------------------------------------------------
# 纯 Python AES（CBC + PKCS7），标准库实现，不依赖 cryptography / pycryptodome
# ----------------------------------------------------------------------------
def _gf_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _gf_pow(a, n):
    r = 1
    while n:
        if n & 1:
            r = _gf_mul(r, a)
        a = _gf_mul(a, a)
        n >>= 1
    return r


def _rotl8(x, s):
    return ((x << s) | (x >> (8 - s))) & 0xFF


def _make_sbox():
    table = []
    for i in range(256):
        x = _gf_pow(i, 254) if i else 0
        s = x ^ _rotl8(x, 1) ^ _rotl8(x, 2) ^ _rotl8(x, 3) ^ _rotl8(x, 4) ^ 0x63
        table.append(s)
    return table


_SBOX = _make_sbox()
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D]


def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    rounds = []
    for r in range(nr + 1):
        blk = []
        for c in range(4):
            blk.extend(w[4 * r + c])
        rounds.append(blk)
    return rounds, nr


def _xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


def _inv_shift_rows(s):
    s[1], s[5], s[9], s[13] = s[13], s[1], s[5], s[9]
    s[2], s[6], s[10], s[14] = s[10], s[14], s[2], s[6]
    s[3], s[7], s[11], s[15] = s[7], s[11], s[15], s[3]


def _inv_mix_columns(s):
    for c in range(4):
        i = 4 * c
        a0, a1, a2, a3 = s[i], s[i + 1], s[i + 2], s[i + 3]
        u = _xtime(_xtime(a0 ^ a2))
        v = _xtime(_xtime(a1 ^ a3))
        a0 ^= u
        a1 ^= v
        a2 ^= u
        a3 ^= v
        t = a0 ^ a1 ^ a2 ^ a3
        s[i] = a0 ^ t ^ _xtime(a0 ^ a1)
        s[i + 1] = a1 ^ t ^ _xtime(a1 ^ a2)
        s[i + 2] = a2 ^ t ^ _xtime(a2 ^ a3)
        s[i + 3] = a3 ^ t ^ _xtime(a3 ^ a0)


def _decrypt_block(block, rounds, nr):
    s = list(block)
    rk = rounds[nr]
    for i in range(16):
        s[i] ^= rk[i]
    for r in range(nr - 1, 0, -1):
        _inv_shift_rows(s)
        for i in range(16):
            s[i] = _INV_SBOX[s[i]]
        rk = rounds[r]
        for i in range(16):
            s[i] ^= rk[i]
        _inv_mix_columns(s)
    _inv_shift_rows(s)
    for i in range(16):
        s[i] = _INV_SBOX[s[i]]
    rk = rounds[0]
    for i in range(16):
        s[i] ^= rk[i]
    return bytes(s)


def aes_cbc_decrypt(data, key, iv):
    rounds, nr = _expand_key(key)
    if len(data) % 16:
        data = data[:len(data) // 16 * 16]
    out = bytearray()
    prev = bytes(iv)
    for off in range(0, len(data), 16):
        blk = data[off:off + 16]
        dec = _decrypt_block(blk, rounds, nr)
        out.extend(bytes(a ^ b for a, b in zip(dec, prev)))
        prev = blk
    return bytes(out)


def _pkcs7_unpad(data):
    if not data:
        return data
    pad = data[-1]
    if 1 <= pad <= 16 and data[-pad:] == bytes([pad]) * pad:
        return data[:-pad]
    return data


# ----------------------------------------------------------------------------
class Spider(_Base):
    def __init__(self, *args, **kwargs):
        self.host = HOSTS[0]
        self.device_id = uuid.uuid4().hex[:16]
        self.token = ""
        self._cursor = {}      # tid -> {page: cursor}
        self._cache = {}
        self.last_error = ""
        try:
            self.init("")
        except Exception:
            pass

    # ---- TVBox 接口基础 ----
    def getName(self):
        return NAME

    def getDependence(self):
        return []

    def init(self, extend=""):
        cfg = {}
        try:
            if isinstance(extend, str) and extend.strip():
                cfg = json.loads(extend)
            elif isinstance(extend, dict):
                cfg = extend
        except Exception:
            cfg = {}
        host = str(cfg.get("host") or "").strip()
        if host:
            self.host = host if host.endswith("/") else host + "/"
        dev = str(cfg.get("device_id") or "").strip()
        if dev:
            self.device_id = dev
        return self

    def destroy(self):
        self._cache = {}

    def _headers(self, auth=True):
        h = {"User-Agent": UA, "Accept": "application/json"}
        if auth and self.token:
            h["Authorization"] = "Bearer " + self.token
        return h

    def _http(self, path, headers, host=None):
        base = host or self.host
        req = Request(base + path, headers=headers)
        with urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read()
            ts = resp.headers.get("X-AVNIGHT-TIME")
        return ts, body

    def _visitor_token(self):
        """App 自带的游客注册接口：设备号换临时 JWT（account_type=temp）。"""
        last = None
        for host in [self.host] + [h for h in HOSTS if h != self.host]:
            path = ("202306/visitor?device_id=%s&platform=android&channel_code=&version=8.4.4"
                    % self.device_id)
            try:
                ts, body = self._http(path, self._headers(auth=False), host)
                data = json.loads(body.decode("utf-8", "replace"))
                tok = data.get("token") or (data.get("data") or {}).get("token")
                if tok:
                    self.host = host
                    self.token = tok
                    return tok
                last = "no token"
            except Exception as exc:  # noqa
                last = str(exc)
                continue
        self.last_error = str(last or "")
        return ""

    def _ensure_token(self):
        if not self.token:
            self._visitor_token()
        return self.token

    def _decrypt(self, ts, body):
        """服务端加密体：key=md5("a@v*9$QAQ"+yyyyMMdd-HHmmss)，IV=时间串+"#"（GMT+8）。"""
        stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime(int(ts) + 8 * 3600))
        key = hashlib.md5(("a@v*9$QAQ" + stamp).encode("utf-8")).hexdigest().encode("utf-8")
        iv = (stamp + "#").encode("utf-8")
        raw = base64.b64decode(body)
        plain = _pkcs7_unpad(aes_cbc_decrypt(raw, key, iv))
        return plain.decode("utf-8", "replace")

    def _api(self, path, retry=True):
        self._ensure_token()
        last = None
        for host in [self.host] + [h for h in HOSTS if h != self.host]:
            try:
                ts, body = self._http(path, self._headers(True), host)
                text = body.decode("utf-8", "replace")
                if ts:
                    text = self._decrypt(ts, text)
                return json.loads(text)
            except HTTPError as exc:
                if exc.code in (401, 403) and retry:
                    self.token = ""
                    self._visitor_token()
                    return self._api(path, retry=False)
                last = "HTTP %s" % exc.code
            except Exception as exc:  # noqa
                last = str(exc)
            if host != self.host:
                self.host = host
        self.last_error = str(last or "")
        return {}

    # ---- 列表项转换 ----
    @staticmethod
    def _dur(sec):
        try:
            sec = int(sec)
        except Exception:
            return ""
        if sec <= 0:
            return ""
        m, s = divmod(sec, 60)
        h, m = divmod(m, 60)
        return ("%d:%02d:%02d" % (h, m, s)) if h else ("%d:%02d" % (m, s))


    _PIC_KEYS = ("cover64", "thumb64", "img64", "cover", "thumb", "thumbnail", "pic",
                 "picture", "image", "img", "poster", "cover_url", "thumb_url",
                 "pic_url", "image_url", "img_url", "poster_url", "coverUrl",
                 "thumbUrl", "picUrl", "imageUrl", "imgUrl", "posterUrl",
                 "vod_pic", "preview", "screenshot", "snap", "still")

    def _pic_norm(self, val):
        # returns a raw image URL (inlined later), a data URI, or ""
        val = str(val or "").strip()
        if not val:
            return ""
        if val.startswith("data:image"):
            return val
        if val.startswith("//"):
            val = "https:" + val
        if val.startswith("http://") or val.startswith("https://"):
            return val
        if val.startswith("/"):
            return self.host.split("/v3/")[0] + val
        # base64 wrapped url or raw base64 image bytes
        try:
            pad = "=" * (-len(val) % 4)
            raw = base64.b64decode(val + pad, validate=False)
            text = raw.decode("utf-8", "ignore").strip()
            if text.startswith("http://") or text.startswith("https://"):
                return text
            mime = self._img_mime(raw)
            if mime:
                return "data:%s;base64,%s" % (
                    mime, base64.b64encode(raw).decode("ascii"))
        except Exception:
            pass
        if "." in val and " " not in val and "/" in val:
            return "https://" + val.lstrip("/")
        return ""

    @staticmethod
    def _proxy_pic(url):
        return "proxy://do=py&siteKey=aiwainai&u=" + quote(url, safe="")

    def _fetch_pic_data(self, url):
        hit = _PIC_CACHE.get(url)
        if hit:
            return hit
        req = Request(url, headers={"User-Agent": UA})
        with urlopen(req, timeout=_PIC_TIMEOUT) as resp:
            body = resp.read(_INLINE_MAX * 2)
        mime, raw = self._decode_img_body(body)
        if not mime or not raw or len(raw) > _INLINE_MAX:
            return ""
        uri = "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))
        if len(_PIC_CACHE) >= _PIC_CACHE_MAX:
            _PIC_CACHE.clear()
        _PIC_CACHE[url] = uri
        return uri

    def _inline_pics(self, items):
        todo = {}
        for it in items:
            pic = str(it.get("vod_pic") or "")
            if pic.startswith("http://") or pic.startswith("https://"):
                if pic.endswith("/favicon.ico"):
                    continue
                todo.setdefault(pic, []).append(it)
        if not todo:
            return items
        done = {}
        pool = ThreadPoolExecutor(max_workers=10)
        try:
            futs = {pool.submit(self._fetch_pic_data, u): u for u in todo}
            try:
                for fut in as_completed(futs, timeout=20):
                    url = futs[fut]
                    try:
                        done[url] = fut.result() or ""
                    except Exception:
                        done[url] = ""
            except Exception:
                pass
        finally:
            pool.shutdown(wait=False)
        for url, cards in todo.items():
            uri = done.get(url) or _PIC_CACHE.get(url) or ""
            # oversize / timeout / failure: proxy form, never block the list
            final = uri if uri else self._proxy_pic(url)
            for it in cards:
                it["vod_pic"] = final
        return items

    def _pic(self, v):
        if not isinstance(v, dict):
            return ""
        for k in self._PIC_KEYS:
            pic = self._pic_norm(v.get(k))
            if pic:
                return pic
        for val in v.values():
            if isinstance(val, dict):
                pic = self._pic(val)
                if pic:
                    return pic
            elif isinstance(val, list):
                for it in val:
                    if isinstance(it, dict):
                        pic = self._pic(it)
                        if pic:
                            return pic
                    else:
                        pic = self._pic_norm(it)
                        if pic and ("/" in pic):
                            return pic
        return self.host.split("/v3/")[0] + "/favicon.ico"

    def _item(self, v):
        code = str(v.get("code") or "")
        title = str(v.get("title") or code)
        return {
            "vod_id": code,
            "vod_name": title,
            "vod_pic": self._pic(v),
            "vod_remarks": self._dur(v.get("duration")),
        }

    def _video_list(self, d):
        out = []
        for v in (d.get("videos") or []):
            if isinstance(v, dict) and v.get("code"):
                out.append(self._item(v))
        return self._inline_pics(out)

    # ---- 游标分页 ----
    def _cursor_for(self, tid, pg, step=20):
        if pg <= 1:
            return 0
        m = self._cursor.get(tid) or {}
        if pg in m:
            return m[pg]
        nxt = m.get(pg - 1)
        if nxt is None:
            nxt = (pg - 1) * step
        return nxt

    def _remember_cursor(self, tid, pg, d):
        nxt = d.get("next")
        if nxt is None:
            return
        m = self._cursor.setdefault(tid, {})
        m[pg + 1] = nxt
        m[pg] = m.get(pg, max(0, (pg - 1) * 20))

    # ---- TVBox 方法 ----
    def homeContent(self, filter=False):
        return {"class": [dict(c) for c in CLASSES], "filters": {},
                "list": self.homeVideoContent().get("list", [])}

    def homeVideoContent(self):
        d = self._api("new/videos?next=0")
        return {"list": self._video_list(d)[:48]}

    # ---- actor library: no list endpoint, aggregate actors[] from lists ----
    _ACTOR_SOURCES = (
        "videos/tagged?next=%d",
        "new/videos?next=%d",
        "new/top/videos?next=%d",
        "genre/142/videos?video_type=ngs&video_origin=ALL&next=%d",
        "genre/1209/videos?video_type=ngs&video_origin=ALL&next=%d",
        "genre/1658/videos?video_type=ngs&video_origin=ALL&next=%d",
    )

    def _actors_page(self, page, size=30):
        st = self._cache.get("actors")
        if not st:
            st = {"list": [], "seen": set(), "src": 0, "cursor": 0, "done": False}
            self._cache["actors"] = st
        need = page * size
        tries = 0
        while len(st["list"]) < need and not st["done"] and tries < 8:
            tries += 1
            path = self._ACTOR_SOURCES[st["src"]] % st["cursor"]
            d = self._api(path)
            for v in (d.get("videos") or []):
                if not isinstance(v, dict):
                    continue
                for a in (v.get("actors") or []):
                    if not isinstance(a, dict):
                        continue
                    sid = a.get("sid")
                    if sid is None or sid in st["seen"] or not a.get("name"):
                        continue
                    st["seen"].add(sid)
                    st["list"].append(a)
            nxt = d.get("next")
            if nxt is None:
                st["src"] += 1
                st["cursor"] = 0
                if st["src"] >= len(self._ACTOR_SOURCES):
                    st["done"] = True
            else:
                st["cursor"] = nxt
        chunk = st["list"][(page - 1) * size: page * size]
        items = []
        for a in chunk:
            items.append({
                "vod_id": "actor:%s" % a.get("sid"),
                "vod_name": str(a.get("name") or ""),
                "vod_pic": self._pic(a),
                "vod_remarks": ("%s部" % a.get("video_count")) if a.get("video_count") else "",
                "vod_tag": "folder",
            })
        more = (not st["done"]) or len(st["list"]) > page * size
        return {"page": page, "pagecount": page + 1 if more else page,
                "limit": max(1, len(items)), "total": 0,
                "list": self._inline_pics(items)}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        tid = str(tid or "")
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        step = 20

        if tid == "actors":
            return self._actors_page(page)

        if tid.startswith("actor:"):
            sid = tid.split(":", 1)[1]
            cur = self._cursor_for(tid, page, step=step)
            d = self._api("actor/%s/videos?next=%d" % (quote(sid), cur))
            items = self._video_list(d)
            self._remember_cursor(tid, page, d)
            return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                    "limit": max(1, len(items)), "total": 0, "list": items}

        if tid == "new":
            cur = self._cursor_for(tid, page, step=10)
            d = self._api("new/videos?next=%d" % cur)
            items = self._video_list(d)
            self._remember_cursor(tid, page, d)
            return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                    "limit": max(1, len(items)), "total": 0, "list": items}

        if tid == "top":
            cur = self._cursor_for(tid, page, step=step)
            d = self._api("new/top/videos?next=%d" % cur)
            items = self._video_list(d)
            self._remember_cursor(tid, page, d)
            return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                    "limit": max(1, len(items)), "total": 0, "list": items}

        if tid == "tagged":
            cur = self._cursor_for(tid, page, step=step)
            d = self._api("videos/tagged?next=%d" % cur)
            items = self._video_list(d)
            self._remember_cursor(tid, page, d)
            return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                    "limit": max(1, len(items)), "total": 0, "list": items}

        if tid == "wumi":
            cur = self._cursor_for(tid, page, step=step)
            d = self._api("vip/wumi/videos?next=%d" % cur)
            items = self._video_list(d)
            self._remember_cursor(tid, page, d)
            return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                    "limit": max(1, len(items)), "total": 0, "list": items}

        if tid == "rank":
            if page > 1:
                return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}
            d = self._api("vip/ranking/videos")
            items, seen = [], set()
            for key in ("niche", "popularity", "quality"):
                for v in (d.get(key) or []):
                    if isinstance(v, dict) and v.get("code") and v["code"] not in seen:
                        seen.add(v["code"])
                        items.append(self._item(v))
            return {"page": 1, "pagecount": 1, "limit": max(1, len(items)),
                    "total": len(items), "list": self._inline_pics(items)}

        if tid.startswith("g:"):
            parts = tid.split(":")
            if len(parts) == 3:
                sid, vtype = parts[1], parts[2]
            elif len(parts) == 2:
                sid, vtype = parts[1], "ngs"
            else:
                sid, vtype = "", ""
            if sid:
                cur = self._cursor_for(tid, page, step=step)
                d = self._api("genre/%s/videos?video_type=%s&video_origin=ALL&next=%d"
                              % (quote(sid), quote(vtype), cur))
                items = self._video_list(d)
                self._remember_cursor(tid, page, d)
                return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                        "limit": max(1, len(items)), "total": 0, "list": items}

        return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}

    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        code = str(raw or "").strip()
        if not code:
            return {"list": []}
        d = self._api("video/%s/info" % quote(code))
        v = d.get("video") or {}
        if not v:
            return {"list": []}

        actors = v.get("actors") or []
        genres = v.get("genres") or []
        pubs = v.get("publishers") or []
        actor_names = [a.get("name") for a in actors if isinstance(a, dict) and a.get("name")]
        genre_names = [g.get("name") for g in genres if isinstance(g, dict) and g.get("name")]
        pub_names = [p.get("name") for p in pubs if isinstance(p, dict) and p.get("name")]

        content = str(v.get("content") or "").strip()
        desc = content or " / ".join(x for x in (", ".join(genre_names), ", ".join(actor_names)) if x)
        if pub_names:
            desc += "\n厂商：" + ", ".join(pub_names)

        vod = {
            "vod_id": code,
            "vod_name": str(v.get("title") or code),
            "vod_pic": self._pic(v),
            "vod_actor": ", ".join(actor_names),
            "type_name": ", ".join(genre_names),
            "vod_content": desc,
            "vod_remarks": self._dur(v.get("duration")),
            "vod_play_from": "爱威奶",
            "vod_play_url": "正片$" + code,
        }
        return {"list": self._inline_pics([vod])}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1
        kw = str(key or "").strip()
        if not kw:
            return {"page": page, "pagecount": page, "limit": 0, "total": 0, "list": []}
        tid = "search"
        cur = self._cursor_for(tid, page, step=20)
        d = self._api("search?q=%s&next=%d" % (quote(kw), cur))
        items = self._video_list(d)
        self._remember_cursor(tid, page, d)
        total = d.get("total") or 0
        return {"page": page, "pagecount": page + 1 if d.get("next") else page,
                "limit": max(1, len(items)), "total": total, "list": items}

    def playerContent(self, flag, id, vipFlags=None):
        code = str(id or "").strip()
        if "$" in code:
            code = code.split("$")[-1]
        if not code:
            return {"parse": 0, "jx": 0, "playUrl": "", "url": ""}
        d = self._api("video/%s/info" % quote(code))
        v = d.get("video") or {}
        src = v.get("sources") or {}

        url = ""
        for q in ("1080", "720", "480", "360", "240"):
            u = str(src.get(q) or "")
            if u.startswith("http"):
                url = u
                break
        if not url:
            intro = str(src.get("intro") or "")
            if intro.startswith("http"):
                url = intro

        if not url:
            return {"parse": 0, "jx": 0, "playUrl": "", "url": "",
                    "header": {"User-Agent": UA}}

        return {"parse": 0, "jx": 0, "playUrl": "", "url": url,
                "header": {"User-Agent": UA}}


    @staticmethod
    def _img_mime(raw):
        if raw[:4] == b"\x89PNG":
            return "image/png"
        if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return "image/webp"
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:4] == b"GIF8":
            return "image/gif"
        return ""

    def _decode_img_body(self, body):
        mime = self._img_mime(body)
        if mime:
            return mime, body
        text = body.strip()
        # hosts return one prefix byte + base64(image)
        for cand in (text[1:], text):
            try:
                raw = base64.b64decode(cand)
            except Exception:
                continue
            mime = self._img_mime(raw)
            if mime:
                return mime, raw
        return "", b""

    def localProxy(self, param=None, *args, **kwargs):
        try:
            from urllib.parse import unquote
            q = param if isinstance(param, dict) else {}
            url = str(q.get("u") or "")
            if url:
                req = Request(unquote(url), headers={"User-Agent": UA})
                with urlopen(req, timeout=TIMEOUT) as resp:
                    body = resp.read()
                mime, raw = self._decode_img_body(body)
                if mime:
                    return [200, mime, raw, {}]
                return [502, "text/plain", b"", {}]
            b64 = str(q.get("b64") or "")
            if b64:
                raw = base64.b64decode(unquote(b64))
                mime = self._img_mime(raw) or "image/jpeg"
                return [200, mime, raw, {}]
        except Exception:
            pass
        return [404, "text/plain", b"", {}]

    def action(self, *args, **kwargs):
        return {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(?:m3u8|mp4)(?:\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False
