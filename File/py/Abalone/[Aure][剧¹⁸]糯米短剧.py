# -*- coding: utf-8 -*-
# [糯米短剧¹⁸  更新于:2026-11-19 10:02]
import json
import re
import time
import random
import hashlib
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

NAME = "糯米短剧"
HOSTS = ["https://nuomi.tv"]
SPA_BASES = ["https://ndddjk456132.jsltqz.com/pc/"]
API_HOSTS = ["https://4561gs65dg41dsg.shyslz.com"]
API_PREFIX = "/api/web/v1"
AES_KEY = "eC2gG2gM0bH4aF1l"
RSET = "useandom-26T198340PX75pxJACKVERYMINDBUSHWOLF_GQZbfghjklqvwyzrict"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 600
CFG_TTL = 1800
DEBUG = False

_SBOX = [0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
         0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
         0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
         0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
         0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
         0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
         0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
         0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
         0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
         0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
         0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
         0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
         0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
         0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
         0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
         0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16]
_ISBOX = [0x52, 0x09, 0x6a, 0xd5, 0x30, 0x36, 0xa5, 0x38, 0xbf, 0x40, 0xa3, 0x9e, 0x81, 0xf3, 0xd7, 0xfb,
          0x7c, 0xe3, 0x39, 0x82, 0x9b, 0x2f, 0xff, 0x87, 0x34, 0x8e, 0x43, 0x44, 0xc4, 0xde, 0xe9, 0xcb,
          0x54, 0x7b, 0x94, 0x32, 0xa6, 0xc2, 0x23, 0x3d, 0xee, 0x4c, 0x95, 0x0b, 0x42, 0xfa, 0xc3, 0x4e,
          0x08, 0x2e, 0xa1, 0x66, 0x28, 0xd9, 0x24, 0xb2, 0x76, 0x5b, 0xa2, 0x49, 0x6d, 0x8b, 0xd1, 0x25,
          0x72, 0xf8, 0xf6, 0x64, 0x86, 0x68, 0x98, 0x16, 0xd4, 0xa4, 0x5c, 0xcc, 0x5d, 0x65, 0xb6, 0x92,
          0x6c, 0x70, 0x48, 0x50, 0xfd, 0xed, 0xb9, 0xda, 0x5e, 0x15, 0x46, 0x57, 0xa7, 0x8d, 0x9d, 0x84,
          0x90, 0xd8, 0xab, 0x00, 0x8c, 0xbc, 0xd3, 0x0a, 0xf7, 0xe4, 0x58, 0x05, 0xb8, 0xb3, 0x45, 0x06,
          0xd0, 0x2c, 0x1e, 0x8f, 0xca, 0x3f, 0x0f, 0x02, 0xc1, 0xaf, 0xbd, 0x03, 0x01, 0x13, 0x8a, 0x6b,
          0x3a, 0x91, 0x11, 0x41, 0x4f, 0x67, 0xdc, 0xea, 0x97, 0xf2, 0xcf, 0xce, 0xf0, 0xb4, 0xe6, 0x73,
          0x96, 0xac, 0x74, 0x22, 0xe7, 0xad, 0x35, 0x85, 0xe2, 0xf9, 0x37, 0xe8, 0x1c, 0x75, 0xdf, 0x6e,
          0x47, 0xf1, 0x1a, 0x71, 0x1d, 0x29, 0xc5, 0x89, 0x6f, 0xb7, 0x62, 0x0e, 0xaa, 0x18, 0xbe, 0x1b,
          0xfc, 0x56, 0x3e, 0x4b, 0xc6, 0xd2, 0x79, 0x20, 0x9a, 0xdb, 0xc0, 0xfe, 0x78, 0xcd, 0x5a, 0xf4,
          0x1f, 0xdd, 0xa8, 0x33, 0x88, 0x07, 0xc7, 0x31, 0xb1, 0x12, 0x10, 0x59, 0x27, 0x80, 0xec, 0x5f,
          0x60, 0x51, 0x7f, 0xa9, 0x19, 0xb5, 0x4a, 0x0d, 0x2d, 0xe5, 0x7a, 0x9f, 0x93, 0xc9, 0x9c, 0xef,
          0xa0, 0xe0, 0x3b, 0x4d, 0xae, 0x2a, 0xf5, 0xb0, 0xc8, 0xeb, 0xbb, 0x3c, 0x83, 0x53, 0x99, 0x61,
          0x17, 0x2b, 0x04, 0x7e, 0xba, 0x77, 0xd6, 0x26, 0xe1, 0x69, 0x14, 0x63, 0x55, 0x21, 0x0c, 0x7d]
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xtime(a):
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff


def _gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        a = _xtime(a)
        b >>= 1
    return p


_MUL2 = [_xtime(x) for x in range(256)]
_MUL3 = [x ^ _xtime(x) for x in range(256)]
_MUL9 = [_gmul(x, 9) for x in range(256)]
_MUL11 = [_gmul(x, 11) for x in range(256)]
_MUL13 = [_gmul(x, 13) for x in range(256)]
_MUL14 = [_gmul(x, 14) for x in range(256)]


def _aes_round_keys(key):
    w = [list(key[4 * i:4 * i + 4]) for i in range(4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[x] for x in t]
            t[0] ^= _RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def _aes_encrypt_block(block, rk):
    s = [[block[r + 4 * c] for r in range(4)] for c in range(4)]
    for c in range(4):
        for r in range(4):
            s[c][r] ^= rk[c][r]
    for rnd in range(1, 10):
        for c in range(4):
            for r in range(4):
                s[c][r] = _SBOX[s[c][r]]
        for r in range(1, 4):
            row = [s[c][r] for c in range(4)]
            row = row[r:] + row[:r]
            for c in range(4):
                s[c][r] = row[c]
        for c in range(4):
            a0, a1, a2, a3 = s[c][0], s[c][1], s[c][2], s[c][3]
            s[c][0] = _MUL2[a0] ^ _MUL3[a1] ^ a2 ^ a3
            s[c][1] = a0 ^ _MUL2[a1] ^ _MUL3[a2] ^ a3
            s[c][2] = a0 ^ a1 ^ _MUL2[a2] ^ _MUL3[a3]
            s[c][3] = _MUL3[a0] ^ a1 ^ a2 ^ _MUL2[a3]
        for c in range(4):
            for r in range(4):
                s[c][r] ^= rk[rnd * 4 + c][r]
    for c in range(4):
        for r in range(4):
            s[c][r] = _SBOX[s[c][r]]
    for r in range(1, 4):
        row = [s[c][r] for c in range(4)]
        row = row[r:] + row[:r]
        for c in range(4):
            s[c][r] = row[c]
    for c in range(4):
        for r in range(4):
            s[c][r] ^= rk[40 + c][r]
    out = bytearray(16)
    for c in range(4):
        for r in range(4):
            out[4 * c + r] = s[c][r]
    return bytes(out)


def _aes_decrypt_block(block, rk):
    s = [[block[r + 4 * c] for r in range(4)] for c in range(4)]
    for c in range(4):
        for r in range(4):
            s[c][r] ^= rk[40 + c][r]
    for rnd in range(9, 0, -1):
        for r in range(1, 4):
            row = [s[c][r] for c in range(4)]
            row = row[-r:] + row[:-r]
            for c in range(4):
                s[c][r] = row[c]
        for c in range(4):
            for r in range(4):
                s[c][r] = _ISBOX[s[c][r]]
        for c in range(4):
            for r in range(4):
                s[c][r] ^= rk[rnd * 4 + c][r]
        for c in range(4):
            a0, a1, a2, a3 = s[c][0], s[c][1], s[c][2], s[c][3]
            s[c][0] = _MUL14[a0] ^ _MUL11[a1] ^ _MUL13[a2] ^ _MUL9[a3]
            s[c][1] = _MUL9[a0] ^ _MUL14[a1] ^ _MUL11[a2] ^ _MUL13[a3]
            s[c][2] = _MUL13[a0] ^ _MUL9[a1] ^ _MUL14[a2] ^ _MUL11[a3]
            s[c][3] = _MUL11[a0] ^ _MUL13[a1] ^ _MUL9[a2] ^ _MUL14[a3]
    for r in range(1, 4):
        row = [s[c][r] for c in range(4)]
        row = row[-r:] + row[:-r]
        for c in range(4):
            s[c][r] = row[c]
    for c in range(4):
        for r in range(4):
            s[c][r] = _ISBOX[s[c][r]]
    for c in range(4):
        for r in range(4):
            s[c][r] ^= rk[c][r]
    out = bytearray(16)
    for c in range(4):
        for r in range(4):
            out[4 * c + r] = s[c][r]
    return bytes(out)


_HAVE_CRYPTO = False
try:
    from Crypto.Cipher import AES as _CAES
    _HAVE_CRYPTO = True
except Exception:
    _CAES = None


def _pkcs7_pad(data):
    p = 16 - len(data) % 16
    return data + bytes([p]) * p


def _pkcs7_unpad(data):
    if not data:
        return data
    p = data[-1]
    if 1 <= p <= 16 and len(data) >= p and data[-p:] == bytes([p]) * p:
        return data[:-p]
    return data


def _aes_ecb_encrypt(plain, key):
    if isinstance(key, str):
        key = key.encode("utf-8")
    if _HAVE_CRYPTO:
        try:
            return _CAES.new(key, _CAES.MODE_ECB).encrypt(_pkcs7_pad(plain))
        except Exception:
            pass
    rk = _aes_round_keys(key)
    out = bytearray()
    data = _pkcs7_pad(plain)
    for i in range(0, len(data), 16):
        out += _aes_encrypt_block(data[i:i + 16], rk)
    return bytes(out)


def _aes_ecb_decrypt(cipher_bytes, key):
    if isinstance(key, str):
        key = key.encode("utf-8")
    if _HAVE_CRYPTO:
        try:
            return _pkcs7_unpad(_CAES.new(key, _CAES.MODE_ECB).decrypt(cipher_bytes))
        except Exception:
            pass
    rk = _aes_round_keys(key)
    out = bytearray()
    for i in range(0, len(cipher_bytes) - 15, 16):
        out += _aes_decrypt_block(cipher_bytes[i:i + 16], rk)
    return _pkcs7_unpad(bytes(out))


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self.options = {}
        self._api_bases = [h.rstrip('/') + API_PREFIX for h in API_HOSTS]
        self._good_api = None
        self._spa_v = None
        self._prefix = API_PREFIX
        self._key = AES_KEY
        self._cfg = {}
        self._tags = None
        self._boot_ts = 0
        self._cfg_ts = 0
        self._pic_host = None
        self._vid_host = None
        self._line = "in"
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
            cfg = {}
        self.options = cfg
        site = str(cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
        if site:
            with self._lock:
                self.hosts = [site] + [h for h in self.hosts if h != site]
                self.host = self.hosts[0]
        api = str(cfg.get("api") or "").strip()
        if api:
            if not api.startswith("http"):
                api = "https://" + api.lstrip("/")
            api = api.rstrip("/")
            prefix = self._prefix or API_PREFIX
            if not api.endswith(prefix):
                api = api + prefix
            with self._lock:
                self._api_bases = [api]
                self._good_api = api.rstrip("/")
                self._boot_ts = time.time()
        pic = str(cfg.get("pic") or "").strip()
        if pic:
            self._pic_host = pic if pic.startswith("http") else "https://" + pic
        vid = str(cfg.get("vid") or "").strip()
        if vid:
            self._vid_host = vid if vid.startswith("http") else "https://" + vid
        line = str(cfg.get("line") or "").strip().lower()
        if line in ("in", "out"):
            self._line = line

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
        return {"msg": ""}

    def _token(self):
        return "".join(random.choice(RSET) for _ in range(21))

    def _enc_param(self, v):
        out = []
        for b in str(v).encode("utf-8"):
            c = chr(b)
            if (c.isascii() and c.isalnum()) or c in "-._*":
                out.append(c)
            elif c == " ":
                out.append("+")
            else:
                out.append("%%%02X" % b)
        return "".join(out)

    def _qs(self, data):
        parts = []

        def walk(path, val):
            if isinstance(val, dict) and val:
                for k in sorted(val.keys()):
                    walk(("%s[%s]" % (path, k)) if path else str(k), val[k])
            elif isinstance(val, (list, tuple)):
                for i, x in enumerate(val):
                    walk("%s[%d]" % (path, i), x)
            elif isinstance(val, bool):
                parts.append("%s=%s" % (self._enc_param(path), self._enc_param("true" if val else "false")))
            elif val is None:
                parts.append("%s=" % self._enc_param(path))
            else:
                parts.append("%s=%s" % (self._enc_param(path), self._enc_param(val)))

        for k in sorted(data.keys()):
            walk(k, data[k])
        return "&".join(parts)

    def _sign(self, data, token, key):
        qs = self._qs(data)
        ts = int(time.time() * 1000)
        t = int("%d%03d" % (ts, random.randint(0, 999)))
        raw = "%s%d%s%s" % (qs, t, token or "", key)
        s = hashlib.md5(raw.encode("utf-8")).hexdigest().lower()
        return json.dumps({"t": t, "s": s}, separators=(",", ":"), ensure_ascii=False)

    def _enc_body(self, payload, key):
        text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        ct = _aes_ecb_encrypt(text.encode("utf-8"), key)
        return {"encrypt_data": base64.b64encode(ct).decode("ascii")}

    def _dec_data(self, value, key):
        if not value:
            return {}
        if isinstance(value, (dict, list)):
            return value
        try:
            raw = base64.b64decode(str(value))
        except Exception:
            return {}
        try:
            text = _aes_ecb_decrypt(raw, key).decode("utf-8", "replace")
        except Exception:
            return {}
        try:
            return json.loads(text)
        except Exception:
            m = re.search(r"\{.*\}|\[.*\]", text, re.S)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    return {}
            return {}

    def _get_text(self, url, headers=None, timeout=15000):
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                resp = net.req(url, {"headers": headers or {}, "timeout": timeout, "method": "GET"})
                resp = self._resp_dict(resp)
                if not resp.get("error") and resp.get("content"):
                    return resp.get("content")
            except Exception:
                pass
        resp = self._req_urllib(url, headers=headers or {}, timeout=timeout)
        if resp.get("error") or not resp.get("content"):
            return ""
        return resp.get("content")

    def _post_json(self, url, body, token="", timeout=20000):
        headers = {
            "Content-Type": "application/json;charset=utf-8",
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Origin": self._spa_origin(),
            "Referer": self._spa_url() + "/",
        }
        if token:
            headers["Authorization"] = "Bearer " + token
        raw_body = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
        net = getattr(self, "net", None)
        if net is not None and hasattr(net, "req"):
            try:
                resp = self._resp_dict(net.req(url, {
                    "method": "POST", "postType": "json", "data": body,
                    "headers": headers, "timeout": timeout}))
                content = resp.get("content")
                code = resp.get("code") or 0
                if not resp.get("error") and content and 200 <= int(code) < 300:
                    if isinstance(content, bytes):
                        content = content.decode("utf-8", "replace")
                    if isinstance(content, dict):
                        return content
                    try:
                        return json.loads(content)
                    except Exception:
                        pass
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, data=raw_body.encode("utf-8"), headers=headers, method="POST")
            opener = self._opener or urllib.request
            with opener.open(req, timeout=timeout / 1000.0) as r:
                data = r.read()
                enc = (r.headers.get("Content-Encoding") or "").lower() if hasattr(r, "headers") else ""
                if data[:2] == b"\x1f\x8b" or enc == "gzip":
                    try:
                        data = gzip.decompress(data)
                    except Exception:
                        pass
                elif enc == "deflate":
                    try:
                        data = zlib.decompress(data)
                    except Exception:
                        data = zlib.decompress(data, -zlib.MAX_WBITS)
                return json.loads(data.decode("utf-8", "replace"))
        except Exception:
            return {}

    def _resp_dict(self, resp):
        if isinstance(resp, dict):
            return resp
        if isinstance(resp, str):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        if isinstance(resp, (bytes, bytearray)):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        return {"code": 0, "content": "", "headers": {}, "error": str(resp)}

    def _req_urllib(self, url, **kw):
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", UA)
            headers.setdefault("Accept", "*/*")
            params = kw.get("params")
            if params:
                sep = "&" if "?" in url else "?"
                url = url + sep + "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
            req = urllib.request.Request(url, headers=headers, method="GET")
            opener = self._opener or urllib.request
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    raw = zlib.decompress(raw)
                return {"code": resp.getcode() or 200, "content": raw.decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _spa_url(self):
        v = getattr(self, "_spa_v", None)
        return (v or SPA_BASES[0]).rstrip("/")

    def _spa_origin(self):
        base = self._spa_url()
        m = re.match(r"^(https?://[^/]+)", base)
        return m.group(1) if m else base

    def _boot(self, force=False):
        now = time.time()
        with self._lock:
            if not force and self._boot_ts and now - self._boot_ts < CFG_TTL:
                return
            if not self._api_bases:
                self._api_bases = [h.rstrip("/") + API_PREFIX for h in API_HOSTS]
        api = None
        prefix = None
        key = None
        found = None
        for entry in list(self.hosts) + list(HOSTS):
            html = self._get_text(entry.rstrip("/") + "/")
            if not html:
                continue
            m = re.search(r"""['"]?(https?://[^'"\s]+/pc/)['"]?""", html)
            if not m:
                continue
            spa = m.group(1).rstrip("/")
            jm = re.search(r"(static/js/index\.[0-9a-zA-Z]+\.js)", html)
            js_name = jm.group(1) if jm else "static/js/index.d8ac82a3.js"
            js = self._get_text(spa + "/" + js_name, timeout=20000)
            if not js:
                continue
            dm = self._resolve_domain(js)
            pm = re.search(r'API_PREFIX:"([^"]+)"', js)
            km = ""
            ei = js.find("AES.encrypt")
            if ei > 0:
                seg = js[max(0, ei - 400):ei]
                kmm = re.findall(r'"([0-9A-Za-z]{16})"', seg)
                if kmm:
                    km = kmm[-1]
            if dm:
                api = "https://" + dm.strip("/")
                prefix = pm.group(1) if pm else API_PREFIX
                found = spa
                if km:
                    key = km
                break
        with self._lock:
            self._boot_ts = now
            if found:
                self._spa_v = found
            if api:
                base = api + (prefix or API_PREFIX)
                self._prefix = prefix or API_PREFIX
                if key:
                    self._key = key
                self._api_bases = [base] + [b for b in self._api_bases if b != base]
                self._good_api = base
            elif not self._api_bases:
                self._api_bases = [h.rstrip("/") + API_PREFIX for h in API_HOSTS]
        if api:
            self._store_boot()

    def _resolve_domain(self, js):
        try:
            m = re.search(r'[{,]\s*DOMAIN:\s*([A-Za-z_$][\w$]*)\s*[,}]', js)
            name = m.group(1) if m else ""
            seen = set()
            for _ in range(6):
                if not name or name in seen:
                    break
                seen.add(name)
                dm = re.search(r'\b' + re.escape(name) + r'\s*=\s*"([^"]*)"', js)
                if not dm:
                    break
                val = dm.group(1).strip()
                if val.startswith("//"):
                    return val[2:].split("/")[0]
                if re.fullmatch(r'[A-Za-z_$][\w$]*', val):
                    name = val
                    continue
                return val.split("/")[0]
            sm = re.search(r'STATIC_DOMAIN:"//([^"/]+)', js)
            if sm:
                return sm.group(1)
        except Exception:
            return None
        return None

    def _store_boot(self):
        try:
            loc = getattr(self, "local", None)
            if loc is None or not hasattr(loc, "set"):
                return
            loc.set("nuomi_boot", json.dumps({"api": self._api_bases[0] if self._api_bases else "",
                                              "spa": self._spa_v or "",
                                              "key": self._key,
                                              "prefix": self._prefix,
                                              "ts": int(time.time())}))
        except Exception:
            pass

    def _restore_boot(self):
        try:
            loc = getattr(self, "local", None)
            if loc is None or not hasattr(loc, "get"):
                return False
            raw = loc.get("nuomi_boot")
            if not raw:
                return False
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            obj = json.loads(raw)
            if not isinstance(obj, dict) or not obj.get("api"):
                return False
            if time.time() - self._int(obj.get("ts"), 0) > CFG_TTL:
                return False
            with self._lock:
                self._api_bases = [obj["api"]] + [b for b in
                                                  [h.rstrip("/") + API_PREFIX for h in API_HOSTS]
                                                  if b != obj["api"]]
                self._good_api = obj["api"]
                self._spa_v = obj.get("spa") or self._spa_v
                self._key = obj.get("key") or self._key
                self._prefix = obj.get("prefix") or API_PREFIX
                self._boot_ts = time.time()
            return True
        except Exception:
            return False

    def _api(self, path, data=None, order=None):
        src = data or {}
        payload = {}
        for k in (order or list(src.keys())):
            if k in src:
                payload[k] = src[k]
        key = self._key
        token = self._token()
        signed = dict(payload)
        signed["signature"] = self._sign(payload, token, key)
        body = self._enc_body(signed, key)
        path = str(path).lstrip("/")
        for attempt in range(2):
            bases = list(self._api_bases) or [h.rstrip("/") + API_PREFIX for h in API_HOSTS]
            if self._good_api in bases:
                bases.remove(self._good_api)
                bases.insert(0, self._good_api)
            for base in bases:
                obj = self._post_json(base + "/" + path, body, token)
                if isinstance(obj, dict) and obj.get("code"):
                    self._good_api = base
                    if obj.get("code") == 10000:
                        return self._dec_data(obj.get("data"), key) or {}
                    return {}
            if attempt == 0:
                if not self._restore_boot():
                    self._boot(force=True)
        return {}

    def _config(self):
        now = time.time()
        with self._lock:
            if self._cfg and now - self._cfg_ts < CFG_TTL:
                return self._cfg
        data = self._api("/config/load", {"plat": "pc"})
        cfg = (data or {}).get("config") or {}
        if cfg:
            with self._lock:
                self._cfg = cfg
                self._cfg_ts = now
            return cfg
        with self._lock:
            if not self._cfg:
                self._cfg = {}
        return self._cfg

    def _video_domain(self):
        if self._vid_host:
            return self._vid_host.rstrip("/")
        cfg = self._config()
        d = (cfg.get("video_domain_out") or "") if self._line == "out" else ""
        d = d or cfg.get("video_domain") or ""
        if not d:
            for cand in ("https://666996.drephjq.com", "https://98991.cg22d.com"):
                d = cand
                break
        if d.startswith("//"):
            d = "https:" + d
        return d.rstrip("/")

    def _static_domain(self):
        if self._pic_host:
            return self._pic_host.rstrip("/")
        cfg = self._config()
        d = cfg.get("static_domain") or ""
        if d.startswith("//"):
            d = "https:" + d
        return d.rstrip("/")

    def _join(self, base, path):
        path = str(path or "")
        if not path:
            return ""
        if re.match(r"^(https?:|//)", path):
            return path if not path.startswith("//") else "https:" + path
        if not base:
            return path
        b = base.rstrip("/")
        return b + "/" + path.lstrip("/")

    def _tags_list(self):
        if self._tags is not None:
            return self._tags
        data = self._api("/tags/list")
        lst = (data or {}).get("list") or []
        out = []
        for it in lst:
            if str(it.get("s")) != "1":
                continue
            out.append({"id": str(it.get("id")), "name": str(it.get("t") or ""), "board": str(it.get("b") or "0")})
        self._tags = out
        return out

    def _tag_name(self, tid):
        for t in self._tags_list():
            if t["id"] == str(tid):
                return t["name"]
        return ""

    BOARD = {"ai": "1", "tv": "0"}

    def _classes(self):
        return [
            {"type_id": "ai", "type_name": "糯米原创"},
            {"type_id": "tv", "type_name": "绿色短剧"},
            {"type_id": "vip", "type_name": "会员专享"},
            {"type_id": "new", "type_name": "最新上映"},
            {"type_id": "rank", "type_name": "排行榜"},
        ]

    def _over_filter(self):
        return {"key": "over", "name": "剧集", "init": "all",
                "value": [{"n": "全部", "v": "all"}, {"n": "完结", "v": "1"}, {"n": "连载中", "v": "0"}]}

    def _rank_filter(self):
        return {"key": "rank", "name": "榜单", "init": "hot",
                "value": [{"n": "热播榜", "v": "hot"}, {"n": "口碑榜", "v": "rating"},
                          {"n": "热搜榜", "v": "search"}, {"n": "新剧榜", "v": "new"}]}

    def _board_filter(self, key="board", name="板块", init="all"):
        return {"key": key, "name": name, "init": init,
                "value": [{"n": "全部", "v": "all"}, {"n": "糯米原创", "v": "1"}, {"n": "绿色短剧", "v": "0"}]}

    def _sort_filter(self, tid):
        if tid == "ai":
            vals = [{"n": "最新", "v": "new"}, {"n": "7天最热", "v": "day7"},
                    {"n": "点赞最多", "v": "like"}, {"n": "收藏最多", "v": "collect"}]
        elif tid == "tv":
            vals = [{"n": "最新", "v": "new"}, {"n": "VIP专享", "v": "vip"},
                    {"n": "点赞最多", "v": "like"}, {"n": "收藏最多", "v": "collect"}]
        else:
            vals = [{"n": "最新", "v": "new"}, {"n": "7天最热", "v": "day7"},
                    {"n": "点赞最多", "v": "like"}, {"n": "收藏最多", "v": "collect"}]
        return {"key": "type", "name": "筛选", "init": "new", "value": vals}

    def _tag_filter(self, board):
        vals = [{"n": "全部", "v": "all"}]
        for t in self._tags_list():
            if t["board"] == board and t["name"]:
                vals.append({"n": t["name"], "v": t["id"]})
        if len(vals) <= 1:
            return None
        return {"key": "tag", "name": "分类", "init": "all", "value": vals}

    def _filters(self, classes):
        out = {}
        for c in classes:
            tid = c["type_id"]
            arr = []
            if tid in ("ai", "tv"):
                arr.append(self._sort_filter(tid))
                tf = self._tag_filter(self.BOARD[tid])
                if tf:
                    arr.append(tf)
                arr.append(self._over_filter())
            elif tid == "vip":
                arr.append(self._board_filter())
            elif tid == "rank":
                arr.append(self._rank_filter())
            out[tid] = arr
        return out

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            try:
                result["filters"] = self._filters(classes)
            except Exception:
                pass
        lst = []
        data = self._api("/pc-video/home")
        for k in ("aiList", "tvList"):
            for it in (data or {}).get(k) or []:
                lst.append(self._vod(it))
        result["list"] = lst
        return result

    def homeVideoContent(self):
        return {"list": []}

    def _video_list(self, pg, tag="", type_="", board="", over="all"):
        data = self._api("/video/list",
                         {"pageNum": pg, "tag": tag, "type": type_, "board": board, "over": over},
                         order=["pageNum", "tag", "type", "board", "over"])
        return data

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend if isinstance(extend, dict) else {}
        tid = str(tid or "")

        if tid.startswith("tag/"):
            tag = unquote(tid.split("/", 1)[1])
            over = self._extend_val(extend, "over", "all")
            data = self._video_list(pg, tag=tag, type_="new", board="", over=over)
            return self._result(data, pg, 24)

        if tid == "rank":
            kind = self._extend_val(extend, "rank", "hot")
            path = "/rank/" + (kind if kind in ("hot", "rating", "search", "new") else "hot")
            data = self._api(path, {"pageNum": pg})
            return self._result(data, pg, 15)

        if tid == "vip":
            board = self._extend_val(extend, "board", "all")
            board = "" if board == "all" else board
            over = self._extend_val(extend, "over", "all")
            data = self._video_list(pg, tag="", type_="vip", board=board, over=over)
            return self._result(data, pg, 24)

        if tid == "new":
            type_ = self._extend_val(extend, "type", "new")
            over = self._extend_val(extend, "over", "all")
            data = self._video_list(pg, tag="", type_=type_ or "new", board="", over=over)
            return self._result(data, pg, 24)

        board = self.BOARD.get(tid, "")
        tag = self._extend_val(extend, "tag", "all")
        tag = "" if tag == "all" else tag
        type_ = self._extend_val(extend, "type", "new")
        over = self._extend_val(extend, "over", "all")
        data = self._video_list(pg, tag=tag, type_=type_ or "new", board=board, over=over)
        return self._result(data, pg, 24)

    def _result(self, data, pg, dsize):
        data = data if isinstance(data, dict) else {}
        items = data.get("list") or []
        size = self._int(data.get("pageSize"), dsize) or dsize
        total = self._int(data.get("total"), 0)
        has_more = bool(data.get("hasMore"))
        pagecount = max(1, int((total + size - 1) // size)) if total else (pg if not has_more else pg + 1)
        if has_more and pagecount <= pg:
            pagecount = pg + 1
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pagecount,
            "limit": size,
            "total": total,
        }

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

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _vid_enc(self, vid):
        return quote(str(vid), safe="")

    def _remarks(self, it):
        sets = self._int(it.get("sets"), 0)
        over = str(it.get("is_over") or "")
        if sets <= 0:
            return ""
        label = ("全%d集" % sets) if over == "1" else ("更新至%d集" % sets)
        if str(it.get("is_vip") or "") == "1":
            label = "VIP·" + label
        return label

    def _year(self, ts):
        try:
            return time.strftime("%Y", time.localtime(int(ts)))
        except Exception:
            return ""

    def _pic(self, cover):
        return self._join(self._static_domain(), cover)

    def _tag_names(self, tags):
        names = []
        for t in str(tags or "").split(","):
            t = t.strip()
            if not t:
                continue
            nm = self._tag_name(t)
            if nm:
                names.append((t, nm))
        return names

    def _clickable_tag(self, tid, name):
        payload = json.dumps({"id": "tag/" + self._vid_enc(tid), "name": name, "type_flag": "0"},
                             ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        names = [nm for _, nm in self._tag_names(item.get("tags"))]
        return {
            "vod_id": "vod/" + self._vid_enc(vid),
            "vod_name": self._safe_label(item.get("title") or ""),
            "vod_pic": self._pic(item.get("cover") or ""),
            "type_name": " / ".join(names[:6]),
            "vod_year": self._year(item.get("start_time") or 0),
            "vod_remarks": self._remarks(item),
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        out = []
        for raw in ids:
            out.append(self._detail(str(raw)))
        merged = {k: v for k, v in (out[0] or {}).items() if k != "list"}
        merged["list"] = [v for r in out for v in (r.get("list") or [])]
        return merged

    def _detail(self, raw_id):
        vid = unquote(raw_id)
        if vid.startswith("vod/"):
            vid = unquote(vid[4:])
        data = self._api("/video/detail-info", {"id": vid, "from": "list"}, order=["id", "from"])
        info = (data or {}).get("info") or {}
        if not info:
            return {"list": []}
        sets = self._int(info.get("sets"), 0)
        set_list = info.get("setList") or []
        eps = []
        for it in set_list:
            i = self._int(it.get("i"), 0)
            if i > 0:
                eps.append(i)
        if not eps:
            eps = list(range(1, sets + 1))
        lines = []
        for i in eps:
            lines.append("%s$%s" % (self._safe_label("第%d集" % i), "play/%s/%d" % (self._vid_enc(vid), i)))
        names = self._tag_names(info.get("tags"))
        vod = {
            "vod_id": "vod/" + self._vid_enc(vid),
            "vod_name": self._safe_label(info.get("title") or ""),
            "vod_pic": self._pic(info.get("cover") or ""),
            "type_name": " / ".join(n for _, n in names[:8]),
            "vod_year": self._year(info.get("start_time") or 0),
            "vod_remarks": self._remarks(info),
            "vod_actor": "、".join(self._clickable_tag(t, n) for t, n in names),
            "vod_director": "",
            "vod_content": str(info.get("summary") or ""),
            "vod_play_from": "正片",
            "vod_play_url": "#".join(lines),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        kw = str(key or "").strip()
        pg = self._int(pg, 1)
        if len(kw) < 2:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 12, "total": 0,
                    "msg": "搜索词至少2个字"}
        data = self._api("/search/list", {"text": kw, "pageNum": pg}, order=["text", "pageNum"])
        return self._result(data, pg, 12)

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        vid = ""
        idx = 1
        if raw.startswith("play/"):
            parts = raw.split("/")
            if len(parts) >= 3:
                vid = unquote(parts[1])
                idx = self._int(parts[2], 1) or 1
        if not vid:
            vid = unquote(raw)
            if vid.startswith("vod/"):
                vid = unquote(vid[4:])
        data = self._api("/video/set-info", {"id": vid, "set": idx}, order=["id", "set"])
        info = (data or {}).get("info") or {}
        m3u8 = self._join(self._video_domain(), info.get("url_m3u8") or "")
        if not m3u8:
            return {"parse": 0, "jx": 0, "url": "", "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": m3u8,
            "header": {"User-Agent": UA, "Referer": self._spa_origin() + "/"},
        }

    def liveContent(self, url):
        return "[]"

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        return [404, "text/plain", ""]
