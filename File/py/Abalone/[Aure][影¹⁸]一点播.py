# -*- coding: utf-8 -*-
# [Aure][影¹⁸]一点播.py  —  复刻自 One.jar (com.github.catvod.spider.One)
# 机制: 引导配置(box config AES+zlib) → bootstrap 现拿 token → API 加密请求(AES-CBC key=z iv=A + 签名 header) → MP4 直链 / pics:// 图集
# 关键: bootstrap 只需签名 header(空token+ip=0.0.0.0+任意uuid 也200)，返回新 user.token + domain
import json
import re
import time
import threading
import base64
import ssl
import zlib
import hashlib
import urllib.request
import urllib.error
import urllib.parse
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

# ============================================================
# 纯 Python AES-128-CBC (无外部依赖, FongMi/AVBox 内置 Python 可用)
# ============================================================
_SBOX = [0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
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
_ISBOX = [0x52,0x09,0x6a,0xd5,0x30,0x36,0xa5,0x38,0xbf,0x40,0xa3,0x9e,0x81,0xf3,0xd7,0xfb,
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
_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]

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


# 预计算 GF 乘法查表 (加速 MixColumns / InvMixColumns)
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


try:
    from Crypto.Cipher import AES as _CAES
    _HAS_CRYPTO = True
except Exception:
    _CAES = None
    _HAS_CRYPTO = False


def _aes_cbc_encrypt(plain, key, iv):
    if _HAS_CRYPTO:
        try:
            from Crypto.Util.Padding import pad as _pad
            return _CAES.new(key, _CAES.MODE_CBC, iv).encrypt(_pad(plain, 16))
        except Exception:
            pass
    rk = _aes_round_keys(key)
    pad_len = 16 - (len(plain) % 16)
    padded = plain + bytes([pad_len]) * pad_len
    out = bytearray()
    prev = iv
    for i in range(0, len(padded), 16):
        blk = bytes([padded[i + j] ^ prev[j] for j in range(16)])
        c = _aes_encrypt_block(blk, rk)
        out += c
        prev = c
    return bytes(out)


def _aes_cbc_decrypt(ct, key, iv):
    if len(ct) % 16 != 0:
        return b""
    if _HAS_CRYPTO:
        try:
            pt = _CAES.new(key, _CAES.MODE_CBC, iv).decrypt(ct)
        except Exception:
            pt = b""
        if pt:
            pad_len = pt[-1]
            if 1 <= pad_len <= 16 and pad_len <= len(pt):
                return bytes(pt[:-pad_len])
            return bytes(pt)
    rk = _aes_round_keys(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(ct), 16):
        blk = ct[i:i + 16]
        p = _aes_decrypt_block(blk, rk)
        out += bytes([p[j] ^ prev[j] for j in range(16)])
        prev = blk
    if not out:
        return b""
    pad_len = out[-1]
    if 1 <= pad_len <= 16 and pad_len <= len(out):
        return bytes(out[:-pad_len])
    return bytes(out)


# ============================================================
# 常量
# ============================================================
NAME = "一点播"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
PAGE_SIZE = 20
CACHE_TTL = 900
DEBUG = False

KEY_API = b"l*bv%Ziq000Biaog"      # z  (API 请求/响应 AES key)
IV_API = b"8597506002939249"       # A  (API 请求/响应 AES iv)
SIGN_SALT = "m4n2hjPeYWkD6tFpqKF^3HO^h24P@idT"  # B (签名 salt)
KEY_BOX = b"dnf45as45fs1ace1"      # x  (box config AES key)
IV_BOX = b"dn5as4fs1ac5f4e1"       # y  (box config AES iv)
KEY_IMG = b"saIZXc4yMvq0Iz56"      # C  (加密图 AES key)
IV_IMG = b"kbJYtBJUECT0oyjo"       # D  (加密图 AES iv)
APP_VERSION = "1.6.0"

# 内置 API 域名 (v[] 6 个) + one 引导默认
API_FALLBACK = [
    "https://api.2b37894.com/", "https://api.3459381.com/", "https://api.35a46dd.com/",
    "https://api.43b8477.com/", "https://api.5ce3771.com/", "https://api.61c76a0.com/",
    "https://api.em1oifd0.com/",
]
# 引导线路 (box config)
LINE_HOSTS = [
    "http://198.44.248.102:9672/", "http://198.44.248.101:9672/", "http://122.10.20.249:9672/",
]
IMG_FALLBACK = ["https://imgpw807.s7n7ue8.com", "https://imgpw807.2u7qzt7.com", "https://img807.hkq57tt.com"]
VIDEO_FALLBACK = ["https://46e9nz.mfpt8g.com", "https://f86xxm.upmf83.com", "https://bcem5f.scycjz.com"]
HLS_FALLBACK = ["https://ydp25q92808jv.gdliren123.com", "https://eyf08pws05jv.gdliren123.com", "https://6wcci2k701117jv.fuyonglin.com"]
AUDIO_FALLBACK = ["https://ydp25q92808jv.gdliren123.com", "https://eyf08pws05jv.gdliren123.com", "https://6wcci2k701117jv.fuyonglin.com"]
# 站点域名 (用于识别完整 URL 是否可直链)
SITE_DOMAINS = ["gdliren123.com", "u3wwetf.com", "m6qzbb4.com", "bdsy56.com", "k8b3rsp.com", "gzjsqx.com"]

# 8 分类 (type_id → 名称); manga→漫画, album→写真
CLASSES = [
    ("6_3", "国产"), ("6_2", "日本"), ("6_1", "欧美"), ("6_5", "新作"),
    ("3_3", "4K独播"), ("6_4", "直播"), ("manga", "漫画"), ("album", "写真"),
]


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.name = NAME
        self._cache = {}
        self._cache_ts = {}
        self._lock = threading.Lock()
        self.options = {}
        self._api_host = ""        # 当前 API 域名
        self._api_hosts = []       # 候选 api 域名（bootstrap 后更新）
        self._token = ""           # user.token
        self._domain = {}          # bootstrap data.domain
        self._token_ts = 0
        self._ready = False
        self._cooldown = 0
        self._cooldown_msg = ""
        self._good_api = ""        # 最近成功的 api 域
        self._bad_api = set()      # 黑名单
        self._ua = UA
        self._ref = ""             # Referer (one 域)
        self._months = 12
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
        # ext: api= line= proxy= months= mediaua= playref= ua= host= imgtimeout= cooldown= net=
        api = str(cfg.get("api") or "").strip()
        if api:
            self._api_hosts = [api.rstrip("/") + "/"]
            self._api_host = api.rstrip("/") + "/"
        self._ua = str(cfg.get("mediaua") or cfg.get("ua") or UA)
        try:
            self._months = max(1, int(str(cfg.get("months") or 12)))
        except Exception:
            self._months = 12
        self._playref = str(cfg.get("playref") or "") == "1"
        self._host_extra = [x for x in str(cfg.get("host") or "").split(",") if x.strip()]
        return {}

    # ---------- HTTP 请求 (FongMi net / AVBox fetch / urllib 三级回退) ----------
    def _req(self, url, **kw):
        net = getattr(self, "net", None)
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
                rsp = fetch(furl, headers=headers, timeout=timeout, method=method, data=form_body, json=json_body)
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
                url = url + sep + "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in params.items())
            headers = dict(kw.get("headers") or {})
            headers.setdefault("User-Agent", self._ua)
            headers.setdefault("Accept", "*/*")
            body = kw.get("data") or kw.get("body") or {}
            if method == "POST":
                if isinstance(body, (bytes, bytearray)):
                    data = bytes(body)
                elif isinstance(body, str):
                    data = body.encode()
                elif isinstance(body, dict):
                    data = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="")) for k, v in body.items()).encode()
                    headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
                else:
                    data = b""
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            opener = self._opener if self._opener is not None else urllib.request
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read()
                if kw.get("buffer") == 3:
                    return {"code": resp.getcode() or 0, "content": raw, "headers": dict(resp.headers), "error": None}
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _resp_dict(self, resp):
        if not isinstance(resp, dict):
            if hasattr(resp, "getcode"):
                return {"code": resp.getcode() or 0, "content": "", "headers": {}, "error": None}
            return {"code": 0, "content": "", "headers": {}, "error": None}
        return {"code": resp.get("code") or 0, "content": resp.get("content", ""),
                "headers": resp.get("headers", {}) or {}, "error": resp.get("error")}

    def _fetch_bytes(self, url, headers=None, timeout=20):
        resp = self._req(url, headers=headers or {}, timeout=timeout * 1000, buffer=3)
        if resp and not resp.get("error") and resp.get("code") == 200:
            return resp.get("content") or b""
        return b""

    # ---------- 工具 ----------
    def _jwt_payload(self, token):
        if not token:
            return {}
        try:
            parts = token.split(".")
            if len(parts) < 2:
                return {}
            p = parts[1] + "=" * (-len(parts[1]) % 4)
            return json.loads(base64.urlsafe_b64decode(p).decode("utf-8", "replace"))
        except Exception:
            return {}

    def _sign_headers(self, token, ip="0.0.0.0", uuid=""):
        ts = str(int(time.time()))
        plat = "3"
        uk = ""
        s1 = hashlib.md5(("%s.%s.%s.%s.%s" % (ip, plat, ts, uk, uuid)).encode("utf-8")).hexdigest()
        sign = hashlib.md5((s1 + SIGN_SALT).encode("utf-8")).hexdigest()
        return {
            "ip": ip, "uuid": uuid, "timestamp": ts, "platform": plat, "token": token,
            "sign": sign, "user-key": uk, "app-version": APP_VERSION,
            "User-Agent": self._ua, "Accept": "*/*",
            "Content-Type": "application/x-www-form-urlencoded",
        }

    def _identity(self):
        pl = self._jwt_payload(self._token)
        ip = str(pl.get("ip") or self.options.get("ip") or "0.0.0.0")
        uuid = str(pl.get("uuid") or self.options.get("uuid") or "")
        return ip, uuid

    # ---------- box config 引导 (可选: 拿 one 域名/备用) ----------
    def _box_config(self):
        """POST {line}/box/api/config?channel=Channel → AES(x/y)+zlib → JSON"""
        for line in LINE_HOSTS:
            try:
                resp = self._req(line + "box/api/config?channel=Channel", method="POST", postType="form",
                                 data={}, timeout=15000, buffer=3)
                if not resp or resp.get("error") or resp.get("code") != 200:
                    continue
                raw = resp.get("content") or b""
                if not raw:
                    continue
                dec = _aes_cbc_decrypt(raw, KEY_BOX, IV_BOX)
                if not dec:
                    continue
                js = json.loads(zlib.decompress(dec).decode("utf-8", "replace"))
                data = js.get("data") or {}
                apis = {}
                for it in data.get("api") or []:
                    if isinstance(it, dict) and it.get("name") and it.get("host"):
                        apis[str(it["name"])] = str(it["host"]).strip()
                one = apis.get("one") or ""
                token_one = ""
                for it in data.get("token") or []:
                    if isinstance(it, dict) and it.get("name") == "token_one":
                        token_one = str(it.get("token") or "")
                        break
                if one:
                    return {"one": one, "token_one": token_one, "apis": apis}
            except Exception:
                continue
        return {}

    # ---------- bootstrap: 现拿 token + domain ----------
    def _bootstrap(self, force=False):
        now = time.time()
        if not force and self._ready and self._token and (now - self._token_ts) < 7 * 3600:
            return True
        if not force and now < self._cooldown:
            return False
        cands = []
        for h in (self._api_hosts + API_FALLBACK):
            h = h.rstrip("/") + "/"
            if h not in cands and h not in self._bad_api:
                cands.append(h)
        # box config 补 one 域名
        if not self._api_host:
            bc = self._box_config()
            if bc and bc.get("one"):
                one = bc["one"].rstrip("/") + "/"
                if one not in cands:
                    cands.insert(0, one)
                if bc.get("token_one") and not self._token:
                    self._token = bc["token_one"]
        ip, uuid = self._identity()
        if not uuid:
            uuid = "%08x-%04x-4%03x-%04x-%012x" % (
                int(time.time()) & 0xffffffff, 0, 0, 0, int(time.time() * 1000) & 0xffffffffffff)
        errs = []
        for host in cands:
            try:
                hdrs = self._sign_headers(self._token, ip, uuid)
                resp = self._req(host + "v2.5/bootstrap", method="POST", postType="form",
                                 data=b"", headers=hdrs, timeout=20000, buffer=3)
                if not resp or resp.get("error") or resp.get("code") != 200:
                    errs.append(host + " HTTP " + str(resp.get("code") if resp else 0))
                    continue
                raw = resp.get("content") or b""
                js = self._dec_resp(raw)
                if not isinstance(js, dict):
                    errs.append(host + " bad resp")
                    continue
                if str(js.get("code")) != "200":
                    errs.append(host + " code " + str(js.get("code")))
                    continue
                data = js.get("data") or {}
                tok = ""
                user = data.get("user") or {}
                if isinstance(user, dict):
                    tok = str(user.get("token") or "")
                if not tok:
                    errs.append(host + " no user.token")
                    continue
                self._token = tok
                self._token_ts = now
                self._domain = data.get("domain") or {}
                # 后续 API 优先用 domain.api 里第一个不在黑名单的域
                da = self._domain.get("api")
                first = ""
                if isinstance(da, list) and da:
                    for d in da:
                        dd = str(d).rstrip("/") + "/"
                        if dd and dd not in self._bad_api:
                            first = dd
                            break
                if first:
                    self._api_host = first
                else:
                    self._api_host = host
                if first and first not in self._api_hosts:
                    self._api_hosts = [first] + self._api_hosts
                self._good_api = host
                self._ready = True
                self._cooldown = 0
                self._cooldown_msg = ""
                if DEBUG:
                    print("[one] bootstrap ok via", host, "token", tok[:24], "...")
                return True
            except Exception as e:
                errs.append(host + " " + str(e))
        self._ready = False
        self._cooldown = now + 30
        self._cooldown_msg = " / ".join(errs[:3])[:200]
        return False

    def _ensure_ready(self):
        if self._ready and self._token:
            return True
        return self._bootstrap()

    def _dec_resp(self, raw):
        """响应: base64密文 → AES-CBC(KEY_API,IV_API) → JSON; 或明文 JSON"""
        if not raw:
            return None
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "replace")
        raw = raw.strip()
        if raw[:1] in (b"{", b"["):
            try:
                return json.loads(raw.decode("utf-8", "replace"))
            except Exception:
                return None
        try:
            ct = base64.b64decode(raw)
            if len(ct) % 16 != 0:
                return None
            pt = _aes_cbc_decrypt(ct, KEY_API, IV_API)
            return json.loads(pt.decode("utf-8", "replace"))
        except Exception:
            return None

    # ---------- API 加密请求 ----------
    def _api(self, path, params=None, timeout=900, retry=True):
        if not self._ensure_ready():
            return {}
        params = dict(params or {})
        form = "&".join("%s=%s" % (urllib.parse.quote(str(k), safe="-_.~"),
                                   urllib.parse.quote(str(v), safe="-_.~"))
                        for k, v in params.items() if str(v) != "")
        body = base64.b64encode(_aes_cbc_encrypt(form.encode("utf-8"), KEY_API, IV_API))
        ip, uuid = self._identity()
        host = self._api_host if self._api_host else (self._api_hosts[0] if self._api_hosts else API_FALLBACK[0])
        host = host.rstrip("/") + "/"
        hdrs = self._sign_headers(self._token, ip, uuid)
        try:
            resp = self._req(host + path, method="POST", postType="form", data=body,
                             headers=hdrs, timeout=20000, buffer=3)
        except Exception:
            resp = None
        if not resp or resp.get("error") or resp.get("code") not in (200,):
            # 换下一个候选
            return self._api_next(path, params, host)
        raw = resp.get("content") or b""
        js = self._dec_resp(raw)
        if not isinstance(js, dict):
            return self._api_next(path, params, host)
        code = str(js.get("code") or "")
        if code == "401" or "expired" in str(js.get("message") or "").lower() or "登录" in str(js.get("message") or ""):
            # token 失效 → 重新 bootstrap → 重试一次
            if retry:
                self._ready = False
                self._token = ""
                if self._bootstrap(force=True):
                    return self._api(path, params, timeout, retry=False)
            return {}
        if code not in ("200", "0"):
            return self._api_next(path, params, host)
        return js

    def _api_next(self, path, params, bad):
        # 标记坏域, 换下一个候选重新 bootstrap
        self._bad_api.add(bad.rstrip("/") + "/")
        self._ready = False
        if self._bootstrap(force=True):
            return self._api(path, params, retry=False)
        return {}

    def _api_cache(self, path, params=None, timeout=CACHE_TTL):
        key = path + "|" + "&".join("%s=%s" % (k, params[k]) for k in sorted(params or {}))
        now = time.time()
        if key in self._cache and now - self._cache_ts.get(key, 0) < timeout:
            return self._cache[key]
        js = self._api(path, params)
        self._cache[key] = js
        self._cache_ts[key] = now
        return js

    # ---------- 域名/URL ----------
    def _domain_list(self, key, fallback):
        v = self._domain.get(key)
        if isinstance(v, list):
            lst = [str(x).strip().rstrip("/") for x in v if str(x).strip()]
            if lst:
                return lst
        elif isinstance(v, str) and v.strip():
            return [v.strip().rstrip("/")]
        return list(fallback)

    def _full(self, rel, kind):
        """相对路径拼域名; http 完整 URL: 站点域→img 域取 path, 否则原样"""
        rel = (rel or "").strip()
        if not rel:
            return ""
        if rel.startswith("http://") or rel.startswith("https://"):
            if any(d in rel for d in SITE_DOMAINS):
                # 站点域 → 取 path 拼图片域
                from urllib.parse import urlparse
                path = urlparse(rel).path or "/"
                imgs = self._domain_list("flutter_img", IMG_FALLBACK)
                if imgs:
                    return imgs[0].rstrip("/") + (path if path.startswith("/") else "/" + path)
            return rel
        if kind == "video":
            doms = self._domain_list("video", VIDEO_FALLBACK)
        elif kind == "hls":
            doms = self._domain_list("video_hls", HLS_FALLBACK)
        elif kind == "audio":
            doms = self._domain_list("audio_hls", AUDIO_FALLBACK)
        else:
            doms = self._domain_list("flutter_img", IMG_FALLBACK)
        if doms:
            d = doms[0].rstrip("/")
            return d + (rel if rel.startswith("/") else "/" + rel)
        return rel

    def _pic(self, rel):
        return self._full(rel, "img")

    def _play_headers(self):
        hdrs = {"User-Agent": self._ua, "Accept": "*/*"}
        if self._playref:
            ref = self._domain.get("one") or self._api_host
            if not isinstance(ref, str):
                ref = ""
            ref = str(ref).strip().rstrip("/")
            if ref:
                hdrs["Referer"] = ref
                hdrs["Origin"] = ref
        return hdrs

    # ---------- 卡构造 ----------
    def _build_card(self, item):
        if not isinstance(item, dict):
            return None
        vid = item.get("id")
        if vid is None or str(vid) == "":
            return None
        card = {
            "vod_id": str(vid),
            "vod_name": self._clip(str(item.get("title") or ""), 80),
            "vod_pic": self._pic(str(item.get("thumb") or item.get("thumbnail") or "")),
            "vod_remarks": self._clip(str(item.get("video_length") or ""), 20),
            "vod_year": self._clip(str(item.get("published_at") or ""), 4),
            "vod_content": str(item.get("description") or ""),
            "vod_play_from": "One",
            "vod_play_url": "正片$" + str(vid),
        }
        return card

    def _manga_card(self, kind, item):
        if not isinstance(item, dict):
            return None
        vid = item.get("id")
        if vid is None or str(vid) == "":
            return None
        prefix = "m:" if kind == "manga" else "a:"
        return {
            "vod_id": prefix + str(vid),
            "vod_name": self._clip(str(item.get("title") or ""), 80),
            "vod_pic": self._pic(str(item.get("thumb") or item.get("thumbnail") or "")),
            "vod_remarks": self._clip(str(item.get("latest_at") or ""), 10),
            "vod_year": self._clip(str(item.get("first_at") or ""), 4),
            "vod_content": "作者: " + self._clip(str(item.get("author") or ""), 40),
            "vod_play_from": "漫画" if kind == "manga" else "写真",
            "vod_play_url": "全篇$" + prefix + str(vid),
        }

    def _clip(self, s, n):
        s = (s or "").replace("$", " ").replace("#", " ").replace("\r", " ").replace("\n", " ").strip()
        if n > 0 and len(s) > n:
            return s[:n]
        return s

    # ---------- 播放列表提取 (P) ----------
    def _play_list(self, item):
        out = []
        vd = str(item.get("video_download") or "")
        vf = str(item.get("video_file") or "")
        if vd:
            out.append(["完整片", self._full(vd, "video"), "完整版 MP4 · 可拖动"])
        if vf and vf != vd:
            is_trailer = self._is_trailer(item, vf)
            out.append(["预告" if is_trailer else "正片", self._full(vf, "video"),
                        "预告片（非完整版）" if is_trailer else "MP4 · 可拖动"])
        if not out or self._is_trailer(item, vf):
            for k, label in (("video_hls", "HLS 备用"), ("video_hls_h265", "HLS H265 备用")):
                hv = str(item.get(k) or "")
                if hv:
                    out.append([label, self._full(hv, "hls"), "加密清单，可能播不了"])
        af = str(item.get("audio_file") or "")
        if af:
            out.append(["音频", self._full(af, "audio"), "音频"])
        if not out:
            pv = str(item.get("preview_video") or "")
            if pv:
                out.append(["预览", self._full(pv, "video"), "预览片段"])
        seen, res = set(), []
        for o in out:
            if o[1] and o[1] not in seen:
                seen.add(o[1])
                res.append(o)
        return res

    def _is_trailer(self, item, vf):
        if str(item.get("video_download") or ""):
            return False
        m = str(item.get("preview_video") or "")
        if m and m == vf:
            return True
        vf = vf.lower()
        for kw in ("preview", "trailer", "sample", "_pv.", "pv_"):
            if kw in vf:
                return True
        return False

    # ---------- 图集提取 (J) ----------
    def _gallery(self, item):
        imgs = []
        content = str(item.get("content") or item.get("description") or "")
        for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', content):
            u = m.group(1)
            if u:
                imgs.append(self._pic(u))
        if not imgs:
            for k in ("multiple_pic", "multi_pic_thumbnail800", "multi_pic_thumbnail"):
                v = item.get(k)
                if isinstance(v, list):
                    lst = [str(x) for x in v if str(x)]
                elif isinstance(v, str):
                    lst = re.findall(r'["\']([^"\']*)["\']', v) or ([v] if v.strip() else [])
                else:
                    lst = []
                for u in lst:
                    u2 = self._pic(u)
                    if u2 and u2 not in imgs:
                        imgs.append(u2)
                if imgs:
                    break
        imgs = [u for u in imgs if u]
        if not imgs:
            return ""
        return "pics://" + "&&".join(imgs)

    # ---------- homeContent ----------
    def homeContent(self, filter):
        try:
            if not self._ensure_ready():
                return self._diag_home()
            classes = [{"type_id": tid, "type_name": name} for tid, name in CLASSES]
            return {"class": classes, "filters": {}, "list": []}
        except Exception:
            return {"class": [{"type_id": tid, "type_name": name} for tid, name in CLASSES], "filters": {}, "list": []}

    def _diag_home(self):
        return {"class": [{"type_id": tid, "type_name": name} for tid, name in CLASSES], "filters": {},
                "list": [{"vod_id": "diag", "vod_name": "【诊断】源未就绪", "vod_pic": "",
                          "vod_remarks": "看简介", "vod_year": "", "vod_content":
                          "▸ " + (self._cooldown_msg or "初始化失败") +
                          "\n\n修复：ext 填 api=https://有效API域名/ 或 net=proxy,proxy=http://ip:端口",
                          "vod_play_from": "", "vod_play_url": ""}]}

    # ---------- 跨月 discovery ----------
    def _month(self, offset):
        now = time.localtime()
        y, m = now.tm_year, now.tm_mon - int(offset)
        while m <= 0:
            m += 12
            y -= 1
        return "%04d-%02d" % (y, m)

    def _discovery(self, model, tag, published_at, max_rows):
        key = "mi|%s|%s|%s" % (model, tag, published_at)
        now = time.time()
        cache = self._cache.get(key)
        if cache and now - self._cache_ts.get(key, 0) < CACHE_TTL:
            rows = cache.get("rows") or []
            if cache.get("done") or len(rows) >= max_rows:
                return rows
        rows = list((cache or {}).get("rows") or [])
        pages = int((cache or {}).get("pages") or 0)
        max_pages = min(4, (max_rows + 100 - 1) // 100)
        while len(rows) < max_rows and pages < max_pages:
            pages += 1
            js = self._api("v2.5/article/discovery", {
                "demand_tag_id": str(tag), "model_id": str(model), "page": str(pages),
                "published_at": published_at, "size": "100", "sort": "published_at",
            })
            data = js.get("data") if isinstance(js, dict) else None
            batch = data if isinstance(data, list) else []
            if not batch:
                break
            rows.extend(batch)
            if len(batch) < 100:
                break
        self._cache[key] = {"rows": rows, "pages": pages, "done": True}
        self._cache_ts[key] = now
        return rows

    def _category_video(self, model, tag, page):
        page = max(1, page)
        need = (page - 1) * 20
        target = need + 20
        got = []
        empty_run = 0
        for off in range(self._months):
            rows = self._discovery(model, tag, self._month(off), target)
            if rows:
                got.extend(rows)
                empty_run = 0
            else:
                empty_run += 1
                if off > 0 and empty_run >= 3:
                    break
            if len(got) >= target:
                break
        if not got:
            return []
        return got[need:need + 20]

    def _category_manga(self, kind, page):
        path = "v2.5/series/manga/list" if kind == "manga" else "v2.5/series/album/list"
        js = self._api(path, {"page": str(page), "size": "20"})
        data = js.get("data") if isinstance(js, dict) else None
        rows = data if isinstance(data, list) else []
        cards, seen = [], set()
        for it in rows:
            c = self._manga_card(kind, it)
            if c and c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                cards.append(c)
        pagecount = page + 1 if len(cards) >= 20 else page
        return {"page": page, "pagecount": pagecount, "limit": 20, "total": len(cards), "list": cards}

    # ---------- categoryContent ----------
    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = max(1, int(pg or "1"))
        except Exception:
            pg = 1
        if not self._ensure_ready():
            return self._diag_list(pg)
        tids = [c[0] for c in CLASSES]
        if tid not in tids:
            tid = tids[0]
        if tid in ("manga", "album"):
            return self._category_manga(tid, pg)
        try:
            model, tag = tid.split("_")
        except Exception:
            model, tag = "6", "3"
        rows = self._category_video(model, tag, pg)
        cards, seen = [], set()
        for it in rows:
            if it.get("id") is None:
                continue
            c = self._build_card(it)
            if c and c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                cards.append(c)
        pagecount = pg + 1 if len(cards) >= 20 else pg
        return {"page": pg, "pagecount": pagecount, "limit": 20, "total": len(cards), "list": cards}

    def _diag_list(self, pg):
        return {"page": pg, "pagecount": pg, "limit": 20, "total": 1,
                "list": [{"vod_id": "diag", "vod_name": "【诊断】" + (self._cooldown_msg or "列表拉取失败"),
                          "vod_pic": "", "vod_remarks": "看简介", "vod_year": "", "vod_content":
                          "▸ " + (self._cooldown_msg or "初始化失败"), "vod_play_from": "", "vod_play_url": ""}]}

    # ---------- searchContent ----------
    def searchContent(self, key, quick, pg="1"):
        try:
            pg = max(1, int(pg or "1"))
        except Exception:
            pg = 1
        if not self._ensure_ready():
            return self._diag_list(pg)
        js = self._api("v2.5/article/search", {"keyword": key or "", "page": str(pg), "size": "20"})
        data = js.get("data") if isinstance(js, dict) else None
        rows = data if isinstance(data, list) else []
        cards, seen = [], set()
        for it in rows:
            if it.get("id") is None:
                continue
            c = self._build_card(it)
            if c and c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                cards.append(c)
        pagecount = pg + 1 if len(cards) >= 20 else pg
        return {"page": pg, "pagecount": pagecount, "limit": 20, "total": len(cards), "list": cards}

    # ---------- detailContent ----------
    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        result = []
        for vid in ids:
            r = self._detail_one(str(vid or ""))
            lst = r.get("list") if isinstance(r, dict) else None
            if isinstance(lst, list):
                result.extend(lst)
        return {"list": result}

    def _detail_one(self, vid):
        if not self._ensure_ready():
            return {"list": [self._diag_item("源未就绪", self._cooldown_msg or "初始化失败")]}
        prefix = ""
        if vid.startswith("m:") or vid.startswith("a:"):
            prefix = vid[0]
            vid = vid[2:]
        if not vid.isdigit():
            return {"list": [self._diag_item("详情参数不对", "id=" + vid, "换个条目再点一次")]}
        if prefix:
            return self._series_detail(int(vid), prefix)
        js = self._api("v2.5/article/detail", {"id": vid})
        data = js.get("data") if isinstance(js, dict) else None
        if not isinstance(data, dict):
            return {"list": [self._diag_item("详情请求失败", "空响应", "换个分类再点一次")]}
        card = self._build_card(data) or {}
        card["vod_id"] = vid
        card["vod_director"] = "小迷弟的小弟"
        plays = self._play_list(data)
        gallery = self._gallery(data)
        play_from, play_url = [], []
        if plays:
            play_from.append("One")
            play_url.append("#".join(["%s$%s" % (n, u) for n, u, _ in plays]))
        if gallery:
            play_from.append("图集")
            play_url.append("图集$" + gallery)
        if not play_from:
            card["vod_remarks"] = "无视频源"
        card["vod_play_from"] = "$$$".join(play_from)
        card["vod_play_url"] = "$$$".join(play_url)
        return {"list": [card]}

    def _diag_item(self, title, reason, hint=""):
        return {"vod_id": "diag", "vod_name": "【诊断】" + self._clip(title, 40), "vod_pic": "",
                "vod_remarks": "看简介", "vod_year": "", "vod_content": "▸ " + self._clip(title, 120) +
                "\n\n原因：" + self._clip(reason, 200) + "\n\n" + (hint or ""),
                "vod_play_from": "", "vod_play_url": ""}

    def _series_detail(self, sid, prefix):
        js = self._api("v2.5/series/chapters", {"series_id": str(sid)})
        data = js.get("data") if isinstance(js, dict) else None
        chapters = (data.get("chapters") or []) if isinstance(data, dict) else []
        items = []
        for ch in chapters:
            cid = ch.get("id")
            if cid is None or str(cid) == "":
                continue
            name = self._clip(str(ch.get("title") or ""), 40) or ("第" + str(ch.get("chapter") or "") + "话")
            items.append("%s$%s" % (name, str(cid)))
        card = {
            "vod_id": str(sid),
            "vod_name": self._clip(str((data or {}).get("title") or ""), 80),
            "vod_pic": self._pic(str((data or {}).get("thumb") or "")),
            "vod_year": self._clip(str((data or {}).get("first_at") or ""), 4),
            "vod_area": "", "vod_class": "", "vod_director": "",
            "vod_actor": self._clip(str((data or {}).get("author") or ""), 40),
            "vod_content": str((data or {}).get("description") or ""),
            "vod_remarks": "共%d话" % len(chapters),
            "vod_play_from": "漫画" if prefix == "m" else "写真",
            "vod_play_url": "#".join(items),
        }
        return {"list": [card]}

    # ---------- playerContent ----------
    def playerContent(self, flag, id, vipFlags):
        try:
            id = str(id or "")
            if not id:
                return {"parse": 0, "url": "", "header": {}, "error": "无法识别的播放 id"}
            if id.startswith("http") or id.startswith("pics://"):
                return {"parse": 0, "url": id, "header": self._play_headers()}
            if not self._ensure_ready():
                return {"parse": 0, "url": "", "header": {}, "error": "源未就绪"}
            raw = id
            if raw.startswith("m:") or raw.startswith("a:"):
                raw = raw[2:]
            if raw.isdigit():
                js = self._api("v2.5/article/detail", {"id": raw})
                data = js.get("data") if isinstance(js, dict) else None
                if isinstance(data, dict):
                    plays = self._play_list(data)
                    if plays:
                        return {"parse": 0, "url": plays[0][1], "header": self._play_headers()}
                    g = self._gallery(data)
                    if g:
                        return {"parse": 0, "url": g, "header": self._play_headers()}
                    return {"parse": 0, "url": "", "header": {}, "error": "该条目没有可播放的正片"}
            return {"parse": 0, "url": "", "header": {}, "error": "无法识别的播放 id"}
        except Exception as e:
            return {"parse": 0, "url": "", "header": {}, "error": str(e)}

    # ---------- proxy (图片解密兜底) ----------
    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _b64_url(self, v):
        if not v:
            return ""
        s = str(v)
        try:
            s = urllib.parse.unquote(s)
        except Exception:
            pass
        try:
            return base64.b64decode(s.encode("utf-8")).decode("utf-8", "replace")
        except Exception:
            return s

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

    def _detect_img(self, raw):
        if not raw:
            return ""
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if raw[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if raw[:4] == b"RIFF" and len(raw) >= 12 and raw[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _img_stream(self, raw):
        try:
            import io
            buf = io.BytesIO(raw)
            return buf
        except Exception:
            return raw

    def _do_proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, "text/plain", ""]
        if not isinstance(params, dict):
            return [404, "text/plain", ""]
        t = params.get("type")
        if t != "img":
            return [404, "text/plain", ""]
        url = self._b64_url(params.get("url", "")) or urllib.parse.unquote(str(params.get("url") or "")).strip()
        if not url:
            return [404, "text/plain", ""]
        raw = self._fetch_bytes(url, headers={"User-Agent": self._ua, "Accept": "*/*"}, timeout=20)
        if not raw:
            return [404, "text/plain", ""]
        mime = self._detect_img(raw)
        if mime:
            return [200, mime, self._img_stream(raw), {}]
        # 尝试 AES(C/D) 解密
        try:
            if len(raw) % 16 == 0:
                dec = _aes_cbc_decrypt(raw, KEY_IMG, IV_IMG)
                if dec:
                    mime = self._detect_img(dec)
                    if mime:
                        return [200, mime, self._img_stream(dec), {}]
        except Exception:
            pass
        return [404, "text/plain", "Image decrypt failed"]

    def homeVideoContent(self):
        return {"list": []}

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return False

    def action(self, action):
        return {"msg": ""}

    def destroy(self):
        pass
