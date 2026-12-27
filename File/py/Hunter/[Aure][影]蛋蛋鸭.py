# -*- coding: utf-8 -*-
import re
import json
import base64
import hashlib
import random
import threading
from urllib.parse import quote

try:
    import requests
    _HAVE_REQUESTS = True
except Exception:
    _HAVE_REQUESTS = False

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "蛋蛋鸭"
HOSTS = ["https://www.kankanya.pro"]
BACKUP_HOSTS = ["https://www.kankanya.fun", "https://www.kankanya.me",
                "https://www.kankanya.tv", "https://www.kankanya.la",
                "https://www.kankanya.art"]
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36"
PAGE_SIZE = 20

_STATICCHARS = "PXhw7UT1B0a9kQDKZsjIASmOezxYG4CHo5Jyfg2b8FLpEvRr3WtVnlqMidu6cN"
_SESSION = None
_SESSION_LOCK = threading.Lock()


def _get_session():
    global _SESSION
    if _SESSION is None:
        with _SESSION_LOCK:
            if _SESSION is None and _HAVE_REQUESTS:
                _SESSION = requests.Session()
                _SESSION.headers.update({
                    "User-Agent": UA,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9",
                })
    return _SESSION


def _encrypt(s):
    out = []
    for ch in s:
        n0 = _STATICCHARS.find(ch)
        code = _STATICCHARS[(n0 + 3) % 62] if n0 != -1 else ch
        out.append(_STATICCHARS[random.randint(0, 61)] + code + _STATICCHARS[random.randint(0, 61)])
    return base64.b64encode("".join(out).encode()).decode()


def _host_of(url):
    m = re.match(r"(https?://[^/]+)", url)
    return m.group(1) if m else ""


_B64_ALPH = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="

def _b64d(s):
    """复刻 JS 自定义 base64 解码（跳过非法字符，容忍 mod4==1，UTF-8 输出）。"""
    bits = 0
    nbits = 0
    out = []
    for ch in s:
        idx = _B64_ALPH.find(ch)
        if idx < 0:
            continue
        if idx == 64:  # '=' padding
            break
        bits = (bits << 6) | idx
        nbits += 6
        if nbits >= 8:
            nbits -= 8
            out.append((bits >> nbits) & 0xFF)
    return bytes(out).decode("utf-8", "replace")


def _decrypt_url(enc):
    key = hashlib.md5(b"test").hexdigest()
    # 1. Base64.decode(enc)
    step1 = _b64d(enc)
    # 2. XOR (md5('test') hex)
    xored = "".join(chr(ord(step1[i]) ^ ord(key[i % len(key)])) for i in range(len(step1)))
    # 3. Base64.decode(XOR 结果)
    step2 = _b64d(xored)
    # 4. split('/')
    parts = step2.split("/")
    if len(parts) < 3:
        return step2
    # 5. 数据部分 = parts[2:] 用 / 拼接后 Base64.decode
    data = "/".join(parts[2:])
    data_dec = _b64d(data)
    # 6. 映射表：paramA=JSON(parts[1]) 用于 indexOf，paramB=JSON(parts[0]) 用于取值
    paramA = json.loads(_b64d(parts[1]))
    paramB = json.loads(_b64d(parts[0]))
    out = ""
    for ch in data_dec:
        if (("a" <= ch <= "z") or ("A" <= ch <= "Z")) and ch in paramA:
            out += paramB[paramA.index(ch)]
        else:
            out += ch
    return out


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS) + list(BACKUP_HOSTS)
        self.host = self.hosts[0]
        self.name = NAME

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
        if isinstance(cfg, dict):
            site = (cfg.get("site") or cfg.get("url") or "").strip().rstrip("/")
            if site and site.startswith("http"):
                self.host = site

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "不支持此操作"}

    # ---------- 网络层：验证 + 请求 ----------
    def _req(self, url, data=None, method="GET", referer=None):
        if not _HAVE_REQUESTS:
            return self._req_net(url, data, method)
        sess = _get_session()
        if sess is None:
            return None
        hdr = {"Referer": referer} if referer else {}
        try:
            if method == "GET":
                r = sess.get(url, headers=hdr, timeout=25)
            else:
                r = sess.post(url, data=data, headers=hdr, timeout=25)
        except Exception:
            return None
        if "人机验证" in (r.text or ""):
            m = re.search(r'var token = encrypt\("([^"]+)"\)', r.text)
            if m:
                host = _host_of(url)
                value = _encrypt(url)
                token = _encrypt(m.group(1))
                try:
                    sess.post(host + "/robot.php",
                              data="value=" + value + "&token=" + token,
                              headers={"Content-Type": "application/x-www-form-urlencoded",
                                       "User-Agent": UA},
                              timeout=25)
                except Exception:
                    pass
                try:
                    if method == "GET":
                        r = sess.get(url, headers=hdr, timeout=25)
                    else:
                        r = sess.post(url, data=data, headers=hdr, timeout=25)
                except Exception:
                    return None
        return r

    def _req_net(self, url, data, method):
        net = getattr(self, "net", None)
        if net is None:
            return None
        try:
            opts = {"timeout": 20000, "headers": {"User-Agent": UA}}
            if method == "POST":
                opts["method"] = "POST"
                opts["postType"] = "form"
                opts["data"] = data or {}
            resp = net.req(url, opts)
            if isinstance(resp, dict):
                code = resp.get("code") or 0
                if code != 200:
                    return None
                return resp
            return None
        except Exception:
            return None

    # ---------- 解析 ----------
    def _parse_items(self, html):
        items = []
        seen = set()
        for m in re.finditer(r'<a[^>]*href="(/detail/(\d+)\.html)"', html):
            vid = m.group(2)
            if vid in seen:
                continue
            # 向后多看一些，覆盖轮播/榜单卡的标题位置
            block = html[m.start():m.start() + 900]
            name = ""
            ta = re.search(r'title="([^"]*)"', block[:200])
            if ta:
                name = ta.group(1).strip()
            strong = re.search(r'<strong>([^<]*)</strong>', block)
            if strong and not name:
                name = strong.group(1).strip()
            if not name:
                vt = re.search(r'class="v-title">\s*<span>([^<]*)</span>', block)
                if vt:
                    name = vt.group(1).strip()
            if not name:
                pt = re.search(r'class="module-paper-item-infotitle">([^<]*)', block)
                if pt:
                    name = pt.group(1).strip()
            if not name:
                alt = re.search(r'<img[^>]*alt="([^"]*)"', block)
                name = alt.group(1).strip() if alt else ""
            # 封面：data-original 优先，banner background 兜底，榜单无封面用占位
            img = re.search(r'data-original="([^"]+)"', block)
            pic = img.group(1) if img else ""
            if not pic:
                bg = re.search(r'background:\s*url\(([^)]+)\)', block)
                if bg:
                    pic = bg.group(1).strip()
            note = re.search(r'class="module-item-note">([^<]*)', block)
            remarks = note.group(1).strip() if note else ""
            if not remarks:
                pnote = re.search(r'<p>([^<]*)</p>', block)
                if pnote:
                    remarks = pnote.group(1).strip()
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    def _class_list(self):
        return [
            {"type_id": "1", "type_name": "电影"},
            {"type_id": "2", "type_name": "剧集"},
            {"type_id": "3", "type_name": "综艺"},
            {"type_id": "4", "type_name": "动漫"},
            {"type_id": "new", "type_name": "今日更新"},
            {"type_id": "hot", "type_name": "热榜"},
        ]

    def _cat_url(self, tid, pg):
        if tid == "new":
            return self.host + "/label/new.html"
        if tid == "hot":
            return self.host + "/label/hot.html"
        tid = str(tid)
        if pg and int(pg) > 1:
            return self.host + "/type/" + tid + "/page/" + str(pg) + ".html"
        return self.host + "/type/" + tid + ".html"

    # ---------- 首页 ----------
    def homeContent(self, filter):
        result = {"class": self._class_list()}
        r = self._req(self.host + "/")
        if r is not None and "人机验证" not in (r.text or ""):
            result["list"] = self._parse_items(r.text)
        else:
            result["list"] = []
        return result

    def homeVideoContent(self):
        return {"list": []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        if str(tid) == "new":
            url = self.host + "/label/new.html"
        elif str(tid) == "hot":
            url = self.host + "/label/hot.html"
        else:
            # show 路由（完整列表+分页）：/show/{tid}--------{pg}---.html
            url = self.host + "/show/" + str(tid) + "--------" + str(pg) + "---.html"
        r = self._req(url)
        html = r.text if r is not None else ""
        items = self._parse_items(html)
        if str(tid) in ("new", "hot"):
            # label 页单页无分页
            return {"list": items, "page": 1, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": len(items)}
        pagecount = self._extract_pagecount(html)
        if pagecount < 1:
            pagecount = pg if len(items) < PAGE_SIZE else 9999
        return {"list": items, "page": pg, "pagecount": pagecount,
                "limit": PAGE_SIZE, "total": len(items)}

    def _extract_pagecount(self, html):
        # 尾页链接 /show/{tid}--------{pg}---.html 里的 pg
        m = re.search(r'href="[^"]*/show/[^"]*--------(\d+)---\.html"[^>]*title="尾页"', html)
        if m:
            return int(m.group(1))
        # 兜底：所有页码链接最大值
        pgs = [int(x) for x in re.findall(r'href="[^"]*/show/[^"]*--------(\d+)---\.html"', html)]
        if pgs:
            return max(pgs)
        return 0

    # ---------- 详情 ----------
    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        results = []
        for vid in ids:
            r = self._req(self.host + "/detail/" + str(vid) + ".html")
            if r is None:
                continue
            vod = self._parse_detail(r.text, str(vid))
            if vod:
                results.append(vod)
        return {"list": results}

    def _parse_detail(self, html, vid):
        name = re.search(r"<h1[^>]*>([^<]*)</h1>", html)
        name = name.group(1).strip() if name else vid
        pic = re.search(r'data-original="([^"]+)"', html)
        pic = pic.group(1) if pic else ""
        desc = re.search(r'class="module-info-introduction-content[^"]*">(.*?)</div>', html, re.S)
        desc = re.sub(r"<[^>]+>", "", desc.group(1)).strip() if desc else ""
        # 年份/地区/类型（module-info-tag-link 里的 a title）
        year = ""
        area = ""
        types = []
        tagm = re.search(r'class="module-info-tag">(.*?)</div>', html, re.S)
        if tagm:
            for a in re.findall(r'<a[^>]*title="([^"]*)"[^>]*>(.*?)</a>', tagm.group(1), re.S):
                val = re.sub(r"<[^>]+>", "", a[1]).strip()
                if re.match(r"^\d{4}$", val):
                    year = val
                elif val in ("中国大陆", "中国香港", "中国台湾", "中国澳门", "美国", "日本", "韩国", "英国", "法国", "泰国", "印度", "其他"):
                    area = val
                else:
                    types.append(val)
        # 主演/导演
        actors = []
        director = ""
        for item in re.finditer(r'class="module-info-item"[^>]*>(.*?)</div>\s*</div>', html, re.S):
            seg = item.group(1)
            title_m = re.search(r'class="module-info-item-title">([^<]*)', seg)
            if not title_m:
                continue
            label = title_m.group(1).replace("：", "").strip()
            content = re.search(r'class="module-info-item-content[^"]*">(.*?)</div>', seg, re.S)
            if not content:
                continue
            texts = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<a[^>]*>(.*?)</a>", content.group(1), re.S)]
            joined = "、".join([t for t in texts if t])
            if not joined:
                joined = re.sub(r"<[^>]+>", "", content.group(1)).strip()
            if label == "主演":
                actors = [t for t in texts if t] or ([joined] if joined else [])
            elif label == "导演":
                director = joined
        # 线路 + 集数
        tabs = re.findall(r'data-dropdown-value="([^"]+)"', html)
        eps = re.findall(r'href="(/play/(\d+)-(\d+)-(\d+)\.html)"', html)
        from_eps = {}
        for full, _v, frm, ep in eps:
            from_eps.setdefault(frm, []).append((int(ep), full))
        play_from = "$$$".join(tabs) if tabs else "正片"
        lines = []
        if tabs:
            for i in range(1, len(tabs) + 1):
                eps_list = sorted(from_eps.get(str(i), []))
                if not eps_list:
                    continue
                seg = "#".join(["第%d集$%s%s" % (ep, self.host, full) for ep, full in eps_list])
                lines.append(seg)
        else:
            all_eps = sorted(set(ep for _f, _v, _f2, ep in eps))
            seg = "#".join(["第%d集$%s/play/%s-1-%d.html" % (ep, self.host, vid, ep) for ep in all_eps])
            lines.append(seg)
        play_url = "$$$".join(lines)
        return {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_year": year,
            "vod_area": area,
            "vod_remarks": "更新至%s集" % (len(from_eps.get("1", []))) if from_eps.get("1") else "",
            "vod_director": director,
            "vod_actor": "、".join(actors),
            "vod_content": desc,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg="1"):
        kw = quote(str(key or "").strip())
        url = self.host + "/search/" + kw + "-------------.html"
        r = self._req(url)
        items = self._parse_items(r.text) if r is not None else []
        return {"list": items, "page": 1, "pagecount": 1, "limit": PAGE_SIZE, "total": len(items)}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        url = id or flag or ""
        if not url.startswith("http"):
            url = self.host + "/" + url.lstrip("/")
        # 规范化：play URL 若缺 .html 则补全（自测台可能传 -1. 等形式）
        if "/play/" in url and not url.endswith(".html"):
            url = url.rstrip(".") + ".html"
        r = self._req(url)
        if r is None:
            return {"parse": 0, "msg": "无法获取播放地址"}
        html = r.text or ""
        m = re.search(r'player_aaaa=(\{.*?\});?\s*</script>', html, re.S)
        if not m:
            m = re.search(r'player_aaaa=(\{.*?\})', html, re.S)
        if not m:
            return {"parse": 0, "msg": "无法获取播放地址"}
        try:
            j = json.loads(m.group(1))
        except Exception:
            return {"parse": 0, "msg": "无法获取播放地址"}
        enc_url = j.get("url") or j.get("url_next") or ""
        if not enc_url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        host = _host_of(url)
        mp4 = ""
        for _attempt in range(4):
            r2 = self._req(host + "/yaplay/api.php", data={"vid": enc_url}, method="POST", referer=url)
            if r2 is None:
                # 重新拿 play 页的新 enc
                rr = self._req(url)
                m2 = re.search(r'player_aaaa=(\{.*?\});?\s*</script>', rr.text or "", re.S) if rr is not None else None
                if m2:
                    try:
                        enc_url = json.loads(m2.group(1)).get("url") or ""
                    except Exception:
                        enc_url = ""
                continue
            try:
                api = r2.json()
                data_url = (api.get("data") or {}).get("url", "")
            except Exception:
                data_url = ""
            if not data_url:
                continue
            mp4 = _decrypt_url(data_url)
            if mp4.startswith("http"):
                break
            mp4 = ""
        if not mp4:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": mp4,
            "header": {"User-Agent": UA, "Referer": host + "/"},
        }

    # ---------- proxy（封面无防盗链，空实现，双入口契约） ----------
    def proxy(self, params):
        return [404, "text/plain", ""]

    def localProxy(self, params):
        return [404, "text/plain", ""]
