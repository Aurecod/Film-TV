# -*- coding: utf-8 -*-
# [黄果短剧¹⁸  更新于:2026-11-14 23:45]
import json
import re
import time
import threading
import base64
import ssl
import gzip
import zlib
import http.cookiejar
import urllib.request
import urllib.error
from urllib.parse import quote, unquote

try:
    from lxml import etree
except Exception:
    etree = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "黄果短剧"
PERMANENT_HOSTS = ["https://huangguoai.com", "https://huangguoai.ai"]
PUBLISH_PAGES = ["https://huang-guo.pages.dev", "https://huangguoai.pages.dev"]
SUBDOMAINS = ["thu", "pku", "fdu", "sjtu", "zju", "nju", "xmu", "sysu", "whu",
              "jlu", "scu", "ruc", "bnu", "nku", "tju", "sdu", "hust", "xjtu", "hit"]
UA = ("Mozilla/5.0 (Linux; Android 12; SM-G991B) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
PAGE_SIZE = 20
CACHE_TTL = 30
DEBUG = False

CHANNELS = [
    ("ai-duanju", "短剧", "/ai-duanju/", "/ai-duanju/{page}/"),
    ("ai-manju", "漫剧", "/ai-manju/", "/ai-manju/{page}/"),
    ("original", "原创", "/original/", "/original/{page}/"),
]
# 短剧排序子类（2026-11-14 约定：只留主分类，子分类做筛选）
CHANNEL_SORT = {
    "ai-duanju": {"hot": ("/ai-duanju/hot/", "/ai-duanju/hot/{page}/")},
}

IMG_AES_KEY = b"f5d965df75336270"
IMG_AES_IV = b"97b60394abc2fbe1"
ENCRYPTED_IMG_HOSTS = ("pic.drleao.cn", "new.drleao.cn", "new2.drleao.cn",
                       "image.drleao.cn", "pic.aluxvl.cn")

_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16]
_RSBOX = [
    0x52,0x09,0x6a,0xd5,0x30,0x36,0xa5,0x38,0xbf,0x40,0xa3,0x9e,0x81,0xf3,0xd7,0xfb,
    0x7c,0xe3,0x39,0x82,0x9b,0x2f,0xff,0x87,0x34,0x8e,0x43,0x44,0xc4,0xde,0xe9,0xcb,
    0x54,0x7b,0x94,0x32,0xa6,0xc2,0x23,0x3d,0xee,0x4c,0x95,0x0b,0x42,0xfa,0xc3,0x4e,
    0x08,0x2e,0xa1,0x66,0x28,0xd9,0x24,0xb2,0x76,0x5b,0xa2,0x49,0x6d,0x8b,0xd1,0x25,
    0x72,0xf8,0xf6,0x64,0x86,0x68,0x98,0x16,0xd4,0xa4,0x5c,0xcc,0x5d,0x65,0xb6,0x92,
    0x6c,0x70,0x48,0x50,0xfd,0xed,0xb9,0xda,0x5e,0x15,0x46,0x57,0xa7,0x8d,0x9d,0x84,
    0x90,0xd8,0xab,0x00,0x8c,0xbc,0xd3,0x0a,0xf7,0xe4,0x58,0x05,0xb8,0xb3,0x45,0x06,
    0xd0,0x2c,0x1e,0x8f,0xca,0x3f,0x0f,0x02,0xc1,0xaf,0xbd,0x03,0x01,0x13,0x8a,0x6b,
    0x3a,0x91,0x11,0x41,0x4f,0x67,0xdc,0xea,0x97,0xf2,0xcf,0xce,0xf0,0xb4,0xe6,0x73,
    0x96,0xac,0x74,0x22,0xe7,0xad,0x35,0x85,0xe2,0xf9,0x37,0xe8,0x1c,0x75,0xdf,0x6e,
    0x47,0xf1,0x1a,0x71,0x1d,0x29,0xc5,0x89,0x6f,0xb7,0x62,0x0e,0xaa,0x18,0xbe,0x1b,
    0xfc,0x56,0x3e,0x4b,0xc6,0xd2,0x79,0x20,0x9a,0xdb,0xc0,0xfe,0x78,0xcd,0x5a,0xf4,
    0x1f,0xdd,0xa8,0x33,0x88,0x07,0xc7,0x31,0xb1,0x12,0x10,0x59,0x27,0x80,0xec,0x5f,
    0x60,0x51,0x7f,0xa9,0x19,0xb5,0x4a,0x0d,0x2d,0xe5,0x7a,0x9f,0x93,0xc9,0x9c,0xef,
    0xa0,0xe0,0x3b,0x4d,0xae,0x2a,0xf5,0xb0,0xc8,0xeb,0xbb,0x3c,0x83,0x53,0x99,0x61,
    0x17,0x2b,0x04,0x7e,0xba,0x77,0xd6,0x26,0xe1,0x69,0x14,0x63,0x55,0x21,0x0c,0x7d]

def _xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11b
    return a & 0xff

def _mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r & 0xff

def _key_expansion(key):
    rcon = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]
    w = [list(key[4*i:4*i+4]) for i in range(4)]
    for i in range(4, 44):
        temp = list(w[i-1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= rcon[i//4 - 1]
        w.append([w[i-4][j] ^ temp[j] for j in range(4)])
    return w

def _decrypt_block(block, w):
    state = [[block[r + 4*c] for c in range(4)] for r in range(4)]
    def add_round_key(s, rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd*4 + c][r]
    def inv_shift_rows(s):
        row = list(s[1]); s[1][0], s[1][1], s[1][2], s[1][3] = row[3], row[0], row[1], row[2]
        row = list(s[2]); s[2][0], s[2][1], s[2][2], s[2][3] = row[2], row[3], row[0], row[1]
        row = list(s[3]); s[3][0], s[3][1], s[3][2], s[3][3] = row[1], row[2], row[3], row[0]
    def inv_sub_bytes(s):
        for r in range(4):
            for c in range(4):
                s[r][c] = _RSBOX[s[r][c]]
    def inv_mix_columns(s):
        for c in range(4):
            a0, a1, a2, a3 = s[0][c], s[1][c], s[2][c], s[3][c]
            s[0][c] = _mul(a0, 0x0e) ^ _mul(a1, 0x0b) ^ _mul(a2, 0x0d) ^ _mul(a3, 0x09)
            s[1][c] = _mul(a0, 0x09) ^ _mul(a1, 0x0e) ^ _mul(a2, 0x0b) ^ _mul(a3, 0x0d)
            s[2][c] = _mul(a0, 0x0d) ^ _mul(a1, 0x09) ^ _mul(a2, 0x0e) ^ _mul(a3, 0x0b)
            s[3][c] = _mul(a0, 0x0b) ^ _mul(a1, 0x0d) ^ _mul(a2, 0x09) ^ _mul(a3, 0x0e)
    add_round_key(state, 10)
    for rnd in range(9, 0, -1):
        inv_shift_rows(state)
        inv_sub_bytes(state)
        add_round_key(state, rnd)
        inv_mix_columns(state)
    inv_shift_rows(state)
    inv_sub_bytes(state)
    add_round_key(state, 0)
    return bytes(state[r][c] for c in range(4) for r in range(4))

_HAVE_CRYPTO = False
try:
    from Crypto.Cipher import AES as _PyCryptoAES
    _HAVE_CRYPTO = True
except Exception:
    _PyCryptoAES = None


def aes128_cbc_decrypt(ciphertext, key, iv):
    if not ciphertext or len(ciphertext) % 16 != 0:
        return b""
    if isinstance(key, str):
        key = key.encode("utf-8")
    if isinstance(iv, str):
        iv = iv.encode("utf-8")
    n = len(ciphertext) - (len(ciphertext) % 16)
    if n <= 0:
        return b""
    try:
        if _HAVE_CRYPTO:
            dec = _PyCryptoAES.new(key, _PyCryptoAES.MODE_CBC, iv).decrypt(ciphertext[:n])
            pad = dec[-1]
            if 0 < pad <= 16 and dec[-pad:] == bytes([pad]) * pad:
                dec = dec[:-pad]
            return dec
    except Exception:
        pass
    return _aes128_cbc_decrypt_py(ciphertext[:n], key, iv)


def _aes128_cbc_decrypt_py(ciphertext, key, iv):
    key = key if len(key) == 16 else key.encode("utf-8")
    iv = iv if len(iv) == 16 else iv.encode("utf-8")
    if len(ciphertext) % 16 != 0 or not ciphertext:
        return b""
    w = _key_expansion(key)
    prev = list(iv)
    out = bytearray()
    for i in range(0, len(ciphertext), 16):
        block = ciphertext[i:i+16]
        dec = _decrypt_block(block, w)
        xored = bytes(dec[j] ^ prev[j] for j in range(16))
        out.extend(xored)
        prev = list(block)
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and pad <= len(out):
            out = out[:-pad]
    return bytes(out)


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(PERMANENT_HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._good_host = None
        self._discovered = False
        self._lock = threading.Lock()
        self._cache = {}
        self._cache_time = {}
        self._tag_cache = None
        self._topic_cache = None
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
        self._tag_cache = None
        self._topic_cache = None

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": [self._vod(x) for x in self._home_items()]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        tid = str(tid or "")
        if tid.startswith("actor/"):
            name = unquote(tid.split("/", 1)[1])
            return self._search_result(name, pg)
        if tid.startswith("tag/"):
            name = unquote(tid.replace("tag/", "", 1))
            return self._search_result(name, pg)
        if tid.startswith("folder/"):
            return self._folder(tid, pg)
        return self._channel(tid, pg, extend or {})

    def _channel(self, tid, pg, extend=None):
        extend = extend or {}
        base = None
        jump = None
        for cid, cname, cpath, cjump in CHANNELS:
            if cid == tid:
                base, jump = cpath, cjump
                break
        # 2026-11-14：排序筛选（热播）→ 子路径
        sort = extend.get("sort")
        if sort and tid in CHANNEL_SORT and sort in CHANNEL_SORT[tid]:
            base, jump = CHANNEL_SORT[tid][sort]
        if base is None:
            base = "/%s/" % tid
            jump = "/%s/{page}/" % tid
        url = base if pg <= 1 else base.rstrip("/") + "/%d/" % pg
        html = self._get_page(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE}
        items = self._parse_listing(html)
        pages = self._pagecount(html, jump)
        return {"list": [self._vod(x) for x in items], "page": pg,
                "pagecount": pages, "limit": PAGE_SIZE, "total": pages * PAGE_SIZE}

    def _folder(self, tid, pg):
        parts = tid.split("/", 2)
        if len(parts) < 3:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE}
        f_type, f_value = parts[1], unquote(parts[2])
        if not f_value or f_value == "_":
            entries = self._folder_entries(f_type)
            return {"list": entries, "page": pg, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": len(entries)}
        if f_type == "tag":
            url = "/tag/%s/page/%d/" % (f_value, pg) if pg > 1 else "/tag/%s/" % f_value
            jump = "/tag/%s/page/{page}/" % f_value
        elif f_type == "topic":
            url = "/topics/%s/" % f_value if pg <= 1 else "/topics/%s/%d/" % (f_value, pg)
            jump = "/topics/%s/{page}/" % f_value
        else:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE}
        html = self._get_page(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE}
        items = self._parse_listing(html)
        pages = self._pagecount(html, jump)
        return {"list": [self._vod(x) for x in items], "page": pg,
                "pagecount": pages, "limit": PAGE_SIZE, "total": pages * PAGE_SIZE}

    def _folder_entries(self, f_type):
        if f_type == "tag":
            if self._tag_cache is None:
                self._tag_cache = self._fetch_tag_entries()
            return self._tag_cache
        if f_type == "topic":
            if self._topic_cache is None:
                self._topic_cache = self._fetch_topic_entries()
            return self._topic_cache
        return []

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(v)) for v in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for r in responses for item in (r.get("list") or [])]
        return merged

    def _detail(self, vid):
        vid = vid.replace("vod/", "", 1)
        data = self._api_json("/api/videos/" + vid)
        if not data or not isinstance(data, dict):
            return {"list": [], "msg": "未找到此影片"}
        title = data.get("title") or ""
        cover = data.get("cover") or ""
        desc = data.get("description") or ""
        eps = data.get("episodes") or []
        remarks = ""
        total_ep = data.get("episode_count") or data.get("total_episodes") or len(eps)
        if data.get("is_finished"):
            remarks = "全%d集" % total_ep
        elif total_ep:
            remarks = "更新至%d集" % total_ep
        # 黄果短剧无演员数据：API actors 字段对所有视频恒为空数组，
        # 详情页 facts 也无「演员/主演」区（只有 出品=author）。
        # author 是出品人/创作者，不是演员，不能放进 vod_actor。
        actors = []
        tags = [t.get("name") for t in (data.get("tag_links") or []) if isinstance(t, dict) and t.get("name")]
        if not tags:
            tags = [t for t in (data.get("tags") or []) if t]
        play_lines = []
        for ep in eps:
            ep_num = ep.get("ep_num") or ep.get("episode") or len(play_lines) + 1
            play_lines.append("第%d集$%s/%d" % (ep_num, vid, ep_num))
        if not play_lines:
            play_lines.append("正片$%s/1" % vid)
        year = ""
        created = data.get("created_at") or ""
        m = re.search(r"(\d{4})", created)
        if m:
            year = m.group(1)
        vod = {
            "vod_id": self._vod_id(vid),
            "vod_name": title,
            "vod_pic": self._pic_proxy(cover),
            "type_name": "AI短剧",
            "vod_year": year,
            "vod_area": "大陆",
            "vod_remarks": remarks,
            "vod_director": "",
            "vod_actor": "、".join(self._clickable("actor", a) for a in actors),
            "vod_content": desc,
            "vod_play_from": "正片",
            "vod_play_url": "#".join(play_lines),
        }
        if tags:
            vod["vod_tag"] = "、".join(self._clickable("tag", t) for t in tags)
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        kw = str(key or "").strip()
        return self._search_result(kw, pg)

    def _search_result(self, kw, pg):
        data = self._api_json("/api/search", {"q": kw, "page": pg})
        items = (data or {}).get("items") or []
        pag = (data or {}).get("pagination") or {}
        pages = int(pag.get("pages") or 0)
        return {"list": [self._vod(x) for x in items], "page": pg,
                "pagecount": pages if pages > 0 else (pg if len(items) < PAGE_SIZE else 9999),
                "limit": PAGE_SIZE, "total": int(pag.get("total") or 0)}

    def playerContent(self, flag, id, vipFlags):
        vid, ep = self._parse_play_id(str(id or ""))
        if not vid:
            return {"parse": 0, "msg": "无效的播放参数"}
        data = self._api_json("/api/videos/%s/episodes/%s/playback" % (vid, ep), {}, "POST")
        streams = (data or {}).get("streams") or {}
        url = streams.get("main") or streams.get("hevc") or ""
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {"parse": 0, "jx": 0, "url": url,
                "header": self._string_map({"User-Agent": UA, "Referer": self.host + "/"})}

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
        t = params.get("type")
        if t == "img":
            url = unquote(params.get("url", "")).strip()
            if not url:
                return [404, "text/plain", ""]
            try:
                url = base64.b64decode(unquote(url).encode("utf-8")).decode("utf-8")
            except Exception:
                pass
            raw = self._fetch_bytes(url)
            if not raw:
                return [404, "text/plain", ""]
            mime = self._detect_img(raw)
            if mime:
                return [200, mime, self._img_stream(raw), {}]
            dec = aes128_cbc_decrypt(raw, IMG_AES_KEY, IMG_AES_IV)
            if dec:
                mime = self._detect_img(dec)
                if mime:
                    return [200, mime, self._img_stream(dec), {}]
            return [404, "text/plain", "Image decrypt failed"]
        return [404, "text/plain", ""]
        return [404, "text/plain", ""]

    def _proxy_url(self, params):
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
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

    def _fetch_bytes(self, url):
        if not url:
            return b""
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Accept": "image/*,application/octet-stream,*/*",
                "Accept-Encoding": "gzip, deflate",
                "Accept-Language": "zh-CN,zh;q=0.9",
            })
            opener = self._opener or urllib.request
            with opener.open(req, timeout=15) as resp:
                raw = resp.read()
                enc = (getattr(resp, "headers", {}) or {}).get("Content-Encoding", "") if hasattr(resp, "headers") else ""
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
        if data[:4] in (b"GIF8", b"\x47\x49\x46"):
            return "image/gif"
        return ""

    def _pic_proxy(self, url):
        if not url:
            return ""
        url = url.strip()
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = "https://pic.drleao.cn" + url
        clean = url.split("?")[0].strip()
        if not clean:
            return ""
        host = ""
        try:
            from urllib.parse import urlparse
            host = (urlparse(clean).hostname or "").lower()
        except Exception:
            host = ""
        if any(host.endswith(h) for h in ENCRYPTED_IMG_HOSTS):
            enc = quote(base64.b64encode(clean.encode("utf-8")).decode("utf-8"), safe="")
            return self._proxy_url({"type": "img", "url": enc})
        return clean

    def _req(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body",
                          "buffer", "redirect", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                return resp or {}
            except Exception:
                return {}
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        try:
            import urllib.request
            import gzip as _gzip
            import zlib as _zlib
            timeout = (kw.get("timeout") or 15000) / 1000.0
            method = (kw.get("method") or "GET").upper()
            params = kw.get("params")
            if params:
                sep = "&" if "?" in url else "?"
                url = url + sep + "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            data = None
            if method == "POST":
                body = kw.get("data") or kw.get("body") or {}
                if isinstance(body, dict):
                    if (kw.get("postType") or "json") == "json":
                        data = json.dumps(body).encode("utf-8")
                        headers.setdefault("Content-Type", "application/json")
                    else:
                        data = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in body.items()).encode()
                        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
                elif isinstance(body, str):
                    data = body.encode("utf-8")
                else:
                    data = body
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = _gzip.decompress(raw)
                elif enc == "deflate":
                    raw = _zlib.decompress(raw)
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _iter_hosts(self):
        seen = []
        if self._good_host:
            seen.append(self._good_host)
        for h in self.hosts:
            if h not in seen:
                seen.append(h)
        return seen

    def _mark_good(self, h):
        self._good_host = h
        self.host = h

    def _request_any(self, path, params=None, method="GET", validator=None):
        for attempt in range(2):
            for h in self._iter_hosts():
                try:
                    url = h.rstrip("/") + path
                    if method == "POST":
                        resp = self._req(url, method="POST", postType="json", data=params or {},
                                         headers={"Content-Type": "application/json"}, timeout=12000)
                    else:
                        resp = self._req(url, params=params or {}, timeout=12000)
                    if resp.get("error"):
                        continue
                    if not 200 <= (resp.get("code") or 0) < 300:
                        continue
                    content = resp.get("content", "")
                    if content is None:
                        continue
                    if validator and not validator(content):
                        continue
                    self._mark_good(h)
                    return content
                except Exception:
                    continue
            if attempt == 0:
                self._discover_hosts()
        return None

    def _discover_hosts(self):
        if self._discovered:
            return
        self._discovered = True
        new_hosts = []
        for pub in PUBLISH_PAGES:
            resp = self._req(pub.rstrip("/") + "/publish.js", timeout=12000)
            js = resp.get("content", "") if resp else ""
            if not js:
                continue
            m = re.search(r"urls\s*=\s*\[(.*?)\]", js, re.S)
            if not m:
                continue
            bases = re.findall(r"['\"]([a-zA-Z0-9][a-zA-Z0-9.\-]*\.[a-zA-Z]{2,})", m.group(1))
            for base in bases:
                base = base.strip().rstrip("/")
                for sub in SUBDOMAINS:
                    cand = "https://%s.%s" % (sub, base)
                    if cand not in self.hosts and cand not in new_hosts:
                        new_hosts.append(cand)
            if new_hosts:
                break
        with self._lock:
            self.hosts = self.hosts + new_hosts

    def _get_page(self, path):
        ck = "page:" + path
        with self._lock:
            if ck in self._cache and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return self._cache[ck]
        html = self._request_any(path, validator=lambda c: "黄果" in c)
        if html:
            with self._lock:
                self._cache[ck] = html
                self._cache_time[ck] = time.time()
        return html

    def _api_json(self, path, params=None, method="GET"):
        if not params:
            params = {}
        ck = "api:" + path + ":" + json.dumps(params, sort_keys=True)
        with self._lock:
            if ck in self._cache and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return self._cache[ck]
        content = self._request_any(path, params=params, method=method,
                                    validator=lambda c: c.lstrip().startswith("{"))
        obj = {}
        if content:
            try:
                obj = json.loads(content)
            except Exception:
                obj = {}
        if isinstance(obj, dict) and obj.get("status") in (0, None) and obj.get("data") is None:
            obj = {}
        if isinstance(obj, dict) and obj.get("data") is not None:
            with self._lock:
                self._cache[ck] = obj.get("data")
                self._cache_time[ck] = time.time()
            return obj.get("data")
        with self._lock:
            self._cache[ck] = obj
            self._cache_time[ck] = time.time()
        return obj

    def _classes(self):
        hit = self._cache.get("__cls")
        if hit and time.time() - self._cache_time.get("__cls", 0) < CACHE_TTL:
            return hit
        arr = []
        for cid, cname, _p, _j in CHANNELS:
            arr.append({"type_id": cid, "type_name": cname})
        arr.append({"type_id": "folder/tag/_", "type_name": "分类"})
        arr.append({"type_id": "folder/topic/_", "type_name": "专题"})
        with self._lock:
            self._cache["__cls"] = arr
            self._cache_time["__cls"] = time.time()
        return arr

    def _filters(self, classes):
        filters = {c["type_id"]: [] for c in classes}
        # 2026-11-14：短剧加排序筛选（最新/热播）
        for tid in CHANNEL_SORT:
            if tid in filters:
                filters[tid] = [{"key": "sort", "name": "排序", "init": "latest",
                                 "value": [{"n": "最新更新", "v": "latest"},
                                           {"n": "当前热播", "v": "hot"}]}]
        return filters

    def _home_items(self):
        data = self._api_json("/api/home/latest", {"page": 1, "size": PAGE_SIZE})
        return (data or {}).get("items") or []

    def _fetch_tag_entries(self):
        data = self._api_json("/api/tags")
        entries = []
        seen = set()
        for cat in (data or {}).get("categories") or []:
            for t in cat.get("tags") or []:
                name = t.get("name")
                slug = t.get("slug")
                if name and slug and slug not in seen:
                    seen.add(slug)
                    entries.append(self._folder_vod("tag", slug, name, ""))
        return entries

    def _fetch_topic_entries(self):
        html = self._get_page("/topics/")
        entries = []
        if not html or etree is None:
            return entries
        try:
            tree = etree.HTML(html)
            cards = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' hg-topic-card ')]")
            for c in cards:
                href = ""
                if c.tag == "a":
                    href = c.get("href") or ""
                if not href:
                    a = c.xpath(".//a[1]")
                    if a:
                        href = a[0].get("href") or ""
                slug = href.rstrip("/").split("/")[-1] if href else ""
                title = self._txt(c.xpath(".//*[contains(@class,'hg-topic-card__title')]"))
                if not title:
                    title = self._txt(c)
                meta = self._txt(c.xpath(".//*[contains(@class,'hg-topic-card__meta')]"))
                img = c.xpath(".//img")
                pic = ""
                if img:
                    pic = img[0].get("data-src") or img[0].get("src") or ""
                if slug:
                    entries.append(self._folder_vod("topic", slug, title, meta, pic))
        except Exception:
            pass
        return entries

    def _parse_listing(self, html):
        items = []
        if not html or etree is None:
            return items
        try:
            tree = etree.HTML(html)
            grid = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' hg-card-grid ') "
                              "and contains(concat(' ',normalize-space(@class),' '),' is-active ')]")
            if not grid:
                grid = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' hg-card-grid ')]")
            cards = []
            if grid:
                cards = grid[0].xpath(".//*[contains(concat(' ',normalize-space(@class),' '),' hg-drama-card ')]")
            else:
                cards = tree.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' hg-drama-card ')]")
            seen = set()
            for c in cards:
                v = self._parse_card(c)
                if v and v.get("vod_id") not in seen:
                    seen.add(v["vod_id"])
                    items.append(v)
        except Exception:
            pass
        return items

    def _parse_card(self, c):
        def cls(x, name):
            return x.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' %s ')]" % name)
        a = c.xpath(".//a[contains(@class,'hg-drama-card__cover-link')]")
        if not a:
            a = c.xpath(".//a[contains(@class,'hg-drama-card__title')]//a")
        if not a:
            a = c.xpath(".//a[contains(@href,'/video/')]")
        if not a:
            return None
        href = a[0].get("href") or ""
        vid = href.rstrip("/").split("/")[-1]
        if not vid.isdigit():
            return None
        img = c.xpath(".//img")
        pic = ""
        if img:
            pic = img[0].get("data-src") or img[0].get("src") or ""
        title_links = c.xpath(".//*[contains(concat(' ',normalize-space(@class),' '),' hg-drama-card__title ')]//a")
        title = ""
        if title_links:
            title = self._txt(title_links[0])
            title = re.sub(r"\s*全集在线观看\s*$", "", title).strip()
        if not title:
            title = self._txt(a[0])
        score = self._txt(c.xpath(".//*[contains(@class,'hg-drama-card__score')]"))
        ep = self._txt(c.xpath(".//*[contains(@class,'hg-drama-card__episode')]"))
        remarks = ep or score
        return {"vod_id": self._vod_id(vid), "vod_name": title, "vod_pic": self._pic_proxy(pic),
                "vod_remarks": remarks}

    def _pagecount(self, html, jump):
        if not html:
            return 1
        if jump:
            for m in re.finditer(r"data-pages=\"(\d+)\"[^>]*data-jump-tpl=\"([^\"]+)\"|"
                                 r"data-jump-tpl=\"([^\"]+)\"[^>]*data-pages=\"(\d+)\"", html):
                pages = m.group(1) or m.group(4)
                tpl = m.group(2) or m.group(3)
                if tpl == jump:
                    return int(pages)
        m = re.search(r"data-pages=\"(\d+)\"", html)
        if m:
            return int(m.group(1))
        return 9999

    def _vod(self, item):
        item = item or {}
        if "vod_id" in item:
            return item
        vid = str(item.get("id") or item.get("vod_id") or "")
        title = item.get("name") or item.get("title") or vid
        pic = item.get("cover") or item.get("vod_pic") or item.get("img_y") or ""
        remarks = item.get("remarks") or ""
        if not remarks:
            total = item.get("episode_count") or item.get("total_episodes") or 0
            if item.get("is_finished"):
                remarks = "全%d集" % total if total else "全剧"
            elif total:
                remarks = "更新至%d集" % total
        if not remarks:
            score = item.get("score")
            if score:
                remarks = "%s分" % score
        return {"vod_id": self._vod_id(vid), "vod_name": title, "vod_pic": self._pic_proxy(pic),
                "vod_remarks": remarks}

    def _folder_vod(self, f_type, value, name, count="", pic=""):
        enc = quote(str(value), safe="")
        v = {"vod_id": self._vod_id("folder/%s/%s" % (f_type, enc)),
             "vod_name": name, "vod_pic": self._pic_proxy(pic),
             "vod_remarks": count, "vod_tag": "folder"}
        return v

    def _parse_play_id(self, play_id):
        play_id = play_id.replace("vod/", "", 1)
        if "/" in play_id:
            v, e = play_id.rsplit("/", 1)
            return v, e
        return play_id, "1"

    def _vod_id(self, site_id):
        return "vod/" + str(site_id)

    def _clickable(self, kind, name):
        if not name:
            return ""
        if kind == "tag":
            return "[a=cr:tag/%s]%s[/a]" % (quote(str(name), safe=""), name)
        return "[a=cr:%s/%s]%s[/a]" % (kind, quote(str(name), safe=""), name)

    def _txt(self, el):
        if el is None:
            return ""
        try:
            if isinstance(el, (list, tuple)):
                return "".join(self._txt(x) for x in el).strip()
            return "".join(el.itertext()).strip()
        except Exception:
            return str(el).strip()

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _string_map(self, value, name="headers"):
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            return {}
        return {str(k): str(v) for k, v in value.items() if v is not None}

    def _int(self, x, d=0):
        try:
            return int(x)
        except Exception:
            return d

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url):
        return "[]"

    def action(self, action):
        return {"msg": "不支持此操作"}
