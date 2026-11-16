# -*- coding: utf-8 -*-
# [蓝果短剧¹⁸  更新于:2026-11-14 23:05]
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

NAME = "蓝果短剧"
HOSTS = ["https://languo.ai"]
UA = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 30
DEBUG = False
VOD_ID_PREFIX = ""

PERMANENT_HOSTS = ["https://languo.ai"]
RELEASE_PAGES = ["https://languoai.github.io", "https://languoai.pages.dev"]
TRANSFER_PAGES = ["https://languotv.com", "https://languo3.com"]
BASE_DOMAINS = ("vsvfwplvt.cc",)
UNIVERSITY_SUBS = ("thu", "pku", "fdu", "sjtu", "zju", "nju", "xmu", "sysu", "whu", "jlu",
                   "scu", "ruc", "bnu", "nku", "tju", "sdu", "hust", "xjtu", "hit")
HOST_TTL = 6 * 3600

CATEGORIES = [
    ("duanju", "男同短剧"),
    ("gv", "男同GV"),
    ("original", "蓝果原创"),
    ("ranking", "排行榜"),
]
TAG_FILTERS = {
    "duanju": [("all", "全部"), ("ai-drama", "AI短剧"), ("live-action", "真人短剧"), ("urban", "都市"),
               ("xiaoyuan", "校园"), ("qihuan", "奇幻"), ("zhichang", "职场"), ("sm", "sm"),
               ("gufeng", "古风"), ("xianxia", "仙侠"), ("rural", "乡村"), ("youth", "青春"),
               ("mystery", "悬疑"), ("dananzhu", "大男主")],
    "gv": [("all", "全部"), ("xiaoxianrou", "小鲜肉"), ("jirounan", "肌肉男"), ("shuaigeziwei", "帅哥自慰"),
           ("zhengzhuangxizhuang", "正装西装"), ("xiongnanbear", "熊男Bear"), ("oumeinanshen", "欧美男神"),
           ("tsweiniang", "TS伪娘"), ("zhunutiaojiao", "主奴调教")],
}
SORT_OPTIONS = [("latest", "最新更新"), ("hot", "当前热播")]
STYLE = {"type": "rect", "ratio": 1.33}

IMG_AES_KEY = b"f5d965df75336270"
IMG_AES_IV = b"97b60394abc2fbe1"
ENCRYPTED_IMG_HOSTS = ("drleao.cn",)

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


def _aes_xtime(a):
    a <<= 1
    if a & 0x100:
        a ^= 0x11b
    return a & 0xff


def _aes_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _aes_xtime(a)
        b >>= 1
    return r & 0xff


def _aes_key_expansion(key):
    rcon = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]
    w = [list(key[4 * i:4 * i + 4]) for i in range(4)]
    for i in range(4, 44):
        temp = list(w[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= rcon[i // 4 - 1]
        w.append([w[i - 4][j] ^ temp[j] for j in range(4)])
    return w


def _aes_decrypt_block(block, w):
    state = [[block[r + 4 * c] for c in range(4)] for r in range(4)]

    def add_round_key(s, rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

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
            s[0][c] = _aes_mul(a0, 0x0e) ^ _aes_mul(a1, 0x0b) ^ _aes_mul(a2, 0x0d) ^ _aes_mul(a3, 0x09)
            s[1][c] = _aes_mul(a0, 0x09) ^ _aes_mul(a1, 0x0e) ^ _aes_mul(a2, 0x0b) ^ _aes_mul(a3, 0x0d)
            s[2][c] = _aes_mul(a0, 0x0d) ^ _aes_mul(a1, 0x09) ^ _aes_mul(a2, 0x0e) ^ _aes_mul(a3, 0x0b)
            s[3][c] = _aes_mul(a0, 0x0b) ^ _aes_mul(a1, 0x0d) ^ _aes_mul(a2, 0x09) ^ _aes_mul(a3, 0x0e)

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


def _aes128_cbc_decrypt_py(ciphertext, key, iv):
    key = key if len(key) == 16 else key.encode("utf-8")
    iv = iv if len(iv) == 16 else iv.encode("utf-8")
    if len(ciphertext) % 16 != 0 or not ciphertext:
        return b""
    w = _aes_key_expansion(key)
    prev = list(iv)
    out = bytearray()
    for i in range(0, len(ciphertext), 16):
        block = ciphertext[i:i + 16]
        dec = _aes_decrypt_block(block, w)
        out.extend(bytes(dec[j] ^ prev[j] for j in range(16)))
        prev = list(block)
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and pad <= len(out):
            out = out[:-pad]
    return bytes(out)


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
            return {"msg": "这是测试 Toast"}
        return {"msg": "不支持此操作"}

    def _discover_hosts(self):
        hosts = []
        for h in PERMANENT_HOSTS:
            if h not in hosts:
                hosts.append(h)
        for tp in TRANSFER_PAGES:
            try:
                txt = self._raw_http(tp + "/", timeout=8)
                for m in re.finditer(r'href="(https://[a-z0-9]+\.(?:' + "|".join(BASE_DOMAINS) + r'))"', txt or ""):
                    h = m.group(1).rstrip("/")
                    if h not in hosts:
                        hosts.append(h)
            except Exception:
                pass
        for rp in RELEASE_PAGES:
            try:
                txt = self._raw_http(rp + "/publish.js", timeout=8) or ""
                sub_m = re.search(r'subdomains\s*=\s*\[(.*?)\]', txt, re.S)
                url_m = re.search(r'urls\s*=\s*\[(.*?)\]', txt, re.S)
                subs = re.findall(r"'([a-z]{3,6})'", sub_m.group(1)) if sub_m else []
                bases = re.findall(r"'([a-z0-9]+\.cc)'", url_m.group(1)) if url_m else []
                for b in bases:
                    for s in subs:
                        h = "https://%s.%s" % (s, b)
                        if h not in hosts:
                            hosts.append(h)
            except Exception:
                pass
        for b in BASE_DOMAINS:
            h = "https://" + b
            if h not in hosts:
                hosts.append(h)
            for s in UNIVERSITY_SUBS:
                h = "https://%s.%s" % (s, b)
                if h not in hosts:
                    hosts.append(h)
        return hosts

    def _hosts_ready(self, force=False):
        with self._lock:
            if not force and self._hosts and time.time() - self._hosts_ts < HOST_TTL:
                return list(self._hosts)
            self._hosts = self._discover_hosts()
            self._hosts_ts = time.time()
            return list(self._hosts)

    def _site_get(self, path):
        path = "/" + str(path).lstrip("/")
        hosts = self._hosts_ready()
        if self._good_host and self._good_host in hosts:
            hosts = [self._good_host] + [h for h in hosts if h != self._good_host]
        for h in hosts:
            url = h.rstrip("/") + path
            resp = self._req(url)
            if not resp or resp.get("error"):
                continue
            code = resp.get("code") or 0
            if code == 404:
                return ""
            if 200 <= code < 300:
                content = resp.get("content", "") or ""
                if content:
                    self._good_host = h
                    self.host = h
                    return content
        return ""

    def _raw_http(self, url, timeout=8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:
            return ""

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        try:
            from lxml import etree
            tree = etree.HTML(html)
            for a in tree.xpath('//a[contains(concat(" ", normalize-space(@class), " "), " ll-card__body ")]'):
                href = a.get("href", "") or ""
                m = re.search(r"/video/(\d+)/?", href)
                if not m:
                    continue
                vid = m.group(1)
                title = "".join(a.xpath('.//h3//text()')).strip()
                imgs = a.xpath('.//img')
                cover = (imgs[0].get("data-src") or imgs[0].get("src") or "") if imgs else ""
                cover = cover.split("#")[0].strip()
                ep = "".join(a.xpath('.//span[contains(concat(" ", normalize-space(@class), " "), " ll-card__ep ")]//text()')).strip()
                score = "".join(a.xpath('.//span[contains(concat(" ", normalize-space(@class), " "), " ll-card__score ")]//text()')).strip()
                remarks = ep
                if score and not remarks:
                    remarks = score
                items.append({"id": vid, "name": title, "pic": cover, "remarks": remarks})
        except Exception:
            pass
        return items

    def _parse_hero(self, html):
        items = []
        if not html:
            return items
        try:
            from lxml import etree
            tree = etree.HTML(html)
            for slide in tree.xpath('//div[contains(concat(" ", normalize-space(@class), " "), " lh-slide ")]'):
                a = slide.xpath('.//a[contains(@class, "lh-slide__bg")]')
                if not a:
                    continue
                m = re.search(r"/video/(\d+)/?", a[0].get("href", "") or "")
                if not m:
                    continue
                imgs = slide.xpath('.//img')
                cover = (imgs[0].get("data-hero-src") or imgs[0].get("data-src") or "") if imgs else ""
                title = "".join(slide.xpath('.//p[contains(concat(" ", normalize-space(@class), " "), " lh-hero__title ")]//text()')).strip()
                meta = "".join(slide.xpath('.//div[contains(concat(" ", normalize-space(@class), " "), " lh-meta ")]//text()')).strip()
                items.append({"id": m.group(1), "name": title, "pic": cover.split("#")[0].strip(), "remarks": meta})
        except Exception:
            pass
        return items

    def _parse_ranking(self, html):
        items = []
        if not html:
            return items
        try:
            from lxml import etree
            tree = etree.HTML(html)
            for li in tree.xpath('//li[contains(concat(" ", normalize-space(@class), " "), " llb-rank-item ")]'):
                link = li.xpath('.//div[contains(concat(" ", normalize-space(@class), " "), " llb-rank-item__link ")]')
                if not link:
                    continue
                a = link[0].xpath('.//a[contains(@class, "llb-rank-item__main")]')
                if not a:
                    continue
                m = re.search(r"/video/(\d+)/?", a[0].get("href", "") or "")
                if not m:
                    continue
                title = "".join(a[0].xpath('.//text()')).strip()
                imgs = link[0].xpath('.//img')
                cover = (imgs[0].get("data-src") or imgs[0].get("src") or "") if imgs else ""
                small = "".join(link[0].xpath('.//small//text()')).strip()
                score = "".join(link[0].xpath('.//span[contains(concat(" ", normalize-space(@class), " "), " llb-rank-score ")]//text()')).strip()
                items.append({"id": m.group(1), "name": title, "pic": cover.split("#")[0].strip(),
                              "remarks": small or ("%s分" % score if score else "")})
        except Exception:
            pass
        return items

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}


        if tid.startswith("actor/") or tid.startswith("director/"):
            name = unquote(tid.split("/", 1)[1])
            items = self._fetch_search(name, pg)
            return self._page(items, pg)

        if tid.startswith("tag/"):
            name = unquote(tid.replace("tag/", "", 1))
            items = self._fetch_search(name, pg)
            return self._page(items, pg)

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

        eps = data.get("episodes") or []
        if eps:
            play_from_parts = []
            play_url_parts = []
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
            "vod_director": self._clickable("director", data.get("director") or ""),
            "vod_actor": "、".join(self._clickable("actor", a) for a in data.get("actors") or []),
            "vod_content": data.get("description") or "",
            "vod_play_from": play_from,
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
        url = self._fetch_play(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        result = {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA, "Referer": self.host + "/"}),
        }
        return result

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
            url = self.host.rstrip("/") + url
        clean = url.split("#")[0].strip()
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


    def _rewrite_m3u8(self, text, base_url, ad_filter=False):
        if not text:
            return text
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        if "#EXT-X-STREAM-INF" in text:
            return self._rewrite_master_m3u8(text, base_url)
        out = []
        in_ad = False
        pending_extinf = None
        pending_discontinuity = False
        has_ad_removed = False
        for line in text.split("\n"):
            s = line.strip()
            if not s:
                out.append(line)
                continue
            up = s.upper()
            if up.startswith("#DISC-NOISE") or "PPVOD-AD-INJECTED" in up:
                continue
            if ad_filter:
                if re.search(r"#EXT-X-CUE-OUT(-CONT)?([^:]*:|\s)", s, re.I):
                    in_ad = True
                    continue
                if re.search(r"#EXT-X-CUE-IN", s, re.I):
                    in_ad = False
                    continue
                if in_ad:
                    continue
                if up.startswith("#EXT-X-KEY"):
                    if self._ad_is_key(s, base_url):
                        has_ad_removed = True
                        continue
                    if "METHOD=NONE" in up:
                        continue
                if self._ad_is_ad_line(s, base_url):
                    pending_extinf = None
                    has_ad_removed = True
                    continue
            if s.startswith("#"):
                if up.startswith("#EXT-X-DISCONTINUITY"):
                    pending_discontinuity = True
                    continue
                if up.startswith("#EXT-X-KEY"):
                    if pending_discontinuity or has_ad_removed:
                        self._push_discontinuity(out)
                        pending_discontinuity = False
                        has_ad_removed = False
                    out.append(self._rewrite_m3u8_tag(line, base_url))
                    continue
                if up.startswith("#EXTINF"):
                    pending_extinf = self._rewrite_m3u8_tag(line, base_url)
                    continue
                out.append(self._rewrite_m3u8_tag(line, base_url))
            else:
                if pending_discontinuity or has_ad_removed:
                    self._push_discontinuity(out)
                    pending_discontinuity = False
                    has_ad_removed = False
                if pending_extinf:
                    out.append(pending_extinf)
                    pending_extinf = None
                kind = "m3u8" if (s.endswith(".m3u8") or s.endswith(".m3u")) else "media"
                out.append(self._proxy_media_url(base_url, s, kind))
        return "\n".join(out) + "\n"

    @staticmethod
    def _push_discontinuity(out):
        if out and out[-1].strip().upper().startswith("#EXT-X-DISCONTINUITY"):
            return
        out.append("#EXT-X-DISCONTINUITY")

    def _rewrite_master_m3u8(self, text, base_url):
        out = []
        for line in text.split("\n"):
            s = line.strip()
            if s and not s.startswith("#"):
                kind = "m3u8" if (s.endswith(".m3u8") or s.endswith(".m3u")) else "media"
                out.append(self._proxy_media_url(base_url, s, kind))
            else:
                out.append(self._rewrite_m3u8_tag(line, base_url))
        return "\n".join(out) + "\n"

    def _ad_is_key(self, line, base_url=None):
        return self._ad_is_ad_line(line, base_url)

    def _rewrite_m3u8_tag(self, line, base_url):
        def replace_uri(m):
            raw = m.group(1)
            kind = "m3u8" if (raw.endswith(".m3u8") or raw.endswith(".m3u")) else "media"
            return 'URI="%s"' % self._proxy_media_url(base_url, raw, kind)
        return re.sub(r'URI="([^"]+)"', replace_uri, line)

    def _proxy_media_url(self, base_url, seg, kind="media"):
        from urllib.parse import urljoin
        abs_url = urljoin(base_url, seg)
        return self._proxy_url({"type": kind, "url": abs_url})

    def _ad_is_ad_line(self, line, base_url=None):
        s = line.strip()
        if s.startswith("#"):
            if re.search(r"#EXT-X-.*(AD|ADVERT|BREAK)", s, re.I):
                return True
            return False
        low = s.lower()
        if base_url:
            from urllib.parse import urljoin
            low = urljoin(base_url, low).lower()
        for pat in ("/ad/", "/ads/", "/advert", "advertisement", "-ad-", "_ad_", ".ad.",
                    "ad_bumper", "preroll", "pre-roll", "postroll", "bumper"):
            if pat in low:
                return True
        return False



    def _safe_label(self, text: str) -> str:
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _vod_id(self, site_id: str) -> str:
        return f"{VOD_ID_PREFIX}{site_id}" if VOD_ID_PREFIX else str(site_id)

    def _folder_id(self, type_: str, value: str) -> str:
        return f"folder/{type_}/{quote(value, safe='')}"

    def _folder_vod(self, type_: str, value: str, name: str, count=None):
        card = {
            "vod_id": self._folder_id(type_, value),
            "vod_name": str(name or value or ""),
            "vod_pic": "",
            "vod_remarks": ("%s部" % count) if count else "",
            "vod_tag": "folder",
        }
        return card

    def _actor_id(self, name: str) -> str:
        return f"actor/{quote(name, safe='')}"

    def _director_id(self, name: str) -> str:
        return f"director/{quote(name, safe='')}"

    def _action_id(self, value: str) -> str:
        return f"action/{value}"

    def _play_id(self, site_id: str, ep_idx: int, source: str) -> str:
        return f"play/{site_id}/{ep_idx}/{source}"

    def _clickable(self, kind: str, name: str) -> str:
        if not name:
            return ""
        ident = f"{kind}/{quote(name, safe='')}"
        payload = json.dumps(
            {"id": ident, "name": name, "type_flag": "0"},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return f"[a=cr:{payload}/]{name}[/a]"

    def _resp_dict(self, resp):
        if isinstance(resp, dict):
            return resp
        if isinstance(resp, str):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        if isinstance(resp, (bytes, bytearray)):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        return {"code": 0, "content": "", "headers": {}, "error": str(resp)}

    def _api(self, path, params=None, method="GET"):
        path = "/" + str(path).lstrip("/")
        ck = path + json.dumps(params or {}, sort_keys=True)
        with self._lock:
            hit = self._cache.get(ck)
            if hit and time.time() - self._cache_time.get(ck, 0) < CACHE_TTL:
                return hit

        hosts = list(self.hosts)
        if self._good_host in hosts:
            hosts.remove(self._good_host)
            hosts.insert(0, self._good_host)

        for h in hosts:
            try:
                url = h + "/api" + path
                opts = {"params": params or {}, "timeout": 10000}
                if method == "POST":
                    opts["method"] = "POST"
                    opts["postType"] = "form"
                    opts["data"] = params or {}
                resp = self.net.req(url, opts)
                resp = self._resp_dict(resp)
                if resp.get("error"):
                    continue
                if not 200 <= (resp.get("code") or 0) < 300:
                    continue
                if DEBUG:
                    print("[Quss DEBUG] %s -> %d bytes host=%s" % (url, len(resp.get("content", "")), h))
                obj = json.loads(resp.get("content", ""))
                self._good_host = h
                if h != self.host:
                    self.host = h
                with self._lock:
                    self._cache[ck] = obj
                    self._cache_time[ck] = time.time()
                return obj
            except Exception:
                continue
        return {}

    def _classes(self):
        hit = self._cache.get("__cls")
        if hit and time.time() - self._cache_time.get("__cls", 0) < CACHE_TTL:
            return hit[0]
        arr = [{"type_id": tid, "type_name": nm} for tid, nm in CATEGORIES]
        with self._lock:
            self._cache["__cls"] = (arr, time.time())
        return arr

    def _filters(self, classes):
        filters = {}
        for tid in ("duanju", "gv"):
            tag = {"key": "tag", "name": "标签", "init": "all",
                   "value": [{"n": n, "v": v} for v, n in TAG_FILTERS.get(tid, [])]}
            sort = {"key": "sort", "name": "排序", "init": "latest",
                    "value": [{"n": n, "v": v} for v, n in SORT_OPTIONS]}
            filters[tid] = [tag, sort]
        return filters

    def _home_items(self):
        html = self._site_get("/")
        if not html:
            return []
        items = self._parse_cards(html) + self._parse_hero(html)
        seen = set()
        out = []
        for it in items:
            if not it.get("id"):
                continue
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            out.append(it)
        return out

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": self._pic(item),
            "vod_remarks": item.get("remarks") or item.get("update_label") or item.get("duration") or "",
        }

    def _pic(self, item):
        for k in ("img_y", "cover", "pic", "img", "thumb", "vod_pic"):
            v = item.get(k)
            if v:
                return self._pic_proxy(v)
        return ""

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


    def _fetch_bytes(self, url, referer=None):
        if not url:
            return b""
        try:
            headers = {
                "User-Agent": UA,
                "Referer": referer or (self.host + "/"),
                "Accept": "image/*,application/octet-stream,*/*",
                "Accept-Encoding": "gzip, deflate",
                "Accept-Language": "zh-CN,zh;q=0.9",
            }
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
        if str(url).startswith("http"):
            resp = self._req(url, **kw)
            if resp.get("error"):
                return None
            code = resp.get("code") or 0
            if not 200 <= code < 300:
                return None
            return resp.get("content", "")
        return self._site_get(url)

    def _get_json(self, url, **kw):
        try:
            text = self._get_html(url, **kw)
            return json.loads(text) if text else {}
        except Exception:
            return {}

    def _post_html(self, url, data=None, **kw):
        resp = self._req(url, method="POST", postType="form", data=data or {}, **kw)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return resp.get("content", "")

    def _fix_url(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/") and self.host:
            return self.host.rstrip("/") + u
        return u

    def _extract_m3u8(self, html):
        if not html:
            return ""
        patterns = [
            r'var\s+now\s*=\s*["\']([^"\']+)["\']',
            r'var\s+player_data\s*=\s*(\{.*?\})',
            r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'var\s+playurl\s*=\s*["\']([^"\']+)["\']',
            r'(https?://[^\s"\']+\.m3u8[^\s"\']*)',
            r'(https?://[^\s"\']+\.mp4[^\s"\']*)',
        ]
        for p in patterns:
            m = re.search(p, html)
            if m:
                val = m.group(1)
                if "{" in val:
                    m2 = re.search(r'"(?:url|play_url|m3u8)"\s*:\s*"(https?://[^"]+)"', val)
                    if m2:
                        return self._fix_url(m2.group(1))
                    m3 = re.search(r'(https?://[^"\s]+\.m3u8[^"\s]*)', val)
                    return self._fix_url(m3.group(1)) if m3 else ""
                return self._fix_url(val)
        return ""

    def _parse_iframe(self, html):
        m = re.search(r'<iframe[^>]+src=["\']([^"\']+)', html, re.I)
        if m:
            iframe_url = self._fix_url(m.group(1))
            iframe_html = self._get_html(iframe_url)
            if iframe_html:
                url = self._extract_m3u8(iframe_html)
                if url:
                    return url
        return ""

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

    def _get_pagecount(self, html, xpath='//a[contains(@class,"page") and text()[normalize-space()]]'):
        if not html:
            return 1
        try:
            from lxml import etree
            tree = etree.HTML(html)
            pages = tree.xpath(xpath)
            if pages:
                nums = []
                for p in pages:
                    txt = p.text_content().strip() if hasattr(p, 'text_content') else str(p).strip()
                    if txt.isdigit():
                        nums.append(int(txt))
                if nums:
                    return max(nums)
        except Exception:
            pass
        m = re.search(r'共\s*(\d+)\s*页', html)
        if m:
            return int(m.group(1))
        return 1


    def _fetch_list(self, tid, pg, extend):
        tid = str(tid or "").strip("/")
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid == "ranking":
            html = self._site_get("/ranking/")
            return self._parse_ranking(html) if html else []
        tag = str(extend.get("tag") or "all")
        sort = str(extend.get("sort") or "latest")
        path = "/%s/" % tid
        if tag and tag != "all":
            path = "/%s/tags/%s/" % (tid, tag)
        if sort and sort == "hot":
            path = path.rstrip("/") + "/hot/"
        if pg > 1:
            path = path.rstrip("/") + "/%d/" % pg
        html = self._site_get(path)
        return self._parse_cards(html) if html else []

    def _fetch_detail(self, vid):
        vid = str(vid or "").split("/")[-1]
        if not vid.isdigit():
            return None
        html = self._site_get("/video/%s/" % vid)
        if not html:
            return None
        m = re.search(r'<script id="videoInitialData" type="application/json">(.*?)</script>', html, re.S)
        if not m:
            return None
        try:
            d = json.loads(m.group(1))
        except Exception:
            return None
        title = d.get("title") or vid
        eps = []
        epsrc = d.get("epPlaySrcs") or {}
        if isinstance(epsrc, dict):
            for ep in sorted(epsrc.keys(), key=lambda x: (int(x) if str(x).isdigit() else 0, str(x))):
                u = epsrc[ep] or ""
                if u:
                    eps.append({"name": "第%s集" % ep, "url": u})
        cat = ""
        bc = d.get("breadcrumb") or []
        if bc:
            cat = bc[-1].get("name", "") if isinstance(bc[-1], dict) else ""
        views = d.get("views") or ""
        remarks = ("%s集" % d.get("ep", "")) if d.get("ep") else ""
        return {
            "name": title,
            "pic": d.get("coverSrc") or d.get("posterSrc") or "",
            "category": cat,
            "description": d.get("description") or "",
            "episodes": eps,
            "source_name": "正片",
            "remarks": remarks or ("播放 %s" % views if views else ""),
            "url": (eps[0]["url"] if eps else ""),
            "year": "", "area": "", "director": "", "actors": [],
        }

    def _fetch_search(self, keyword, pg):
        keyword = str(keyword or "").strip()
        if not keyword:
            return []
        kw = quote(keyword, safe="")
        pg = self._int(pg, 1)
        items = []
        for typ in ("video", "gv"):
            path = "/search/%s/%s/%d/" % (typ, kw, pg) if pg > 1 else "/search/%s/%s/" % (typ, kw)
            html = self._site_get(path)
            if html:
                items.extend(self._parse_cards(html))
        seen = set()
        out = []
        for it in items:
            if it.get("id") and it["id"] not in seen:
                seen.add(it["id"])
                out.append(it)
        return out

    def _fetch_folder_entries(self, type_):
        raise NotImplementedError

    def _fetch_folder(self, type_, value, pg):
        raise NotImplementedError

    def _fetch_play(self, play_id):
        play_id = str(play_id or "").strip()
        if play_id.startswith("http"):
            return play_id
        d = self._fetch_detail(play_id)
        if d and d.get("episodes"):
            return d["episodes"][0]["url"]
        return ""
