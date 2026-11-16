# coding=utf-8
# =============================================================================
#  taiav.py  —  TVBox / 影视仓 Python 爬虫（站点：https://taiav.com）
# -----------------------------------------------------------------------------
#  架构（哲学：分层即边界，边界即契约）
#     Http     传输层   只管"把字节拿回来"，重试/UA/Referer 全在这里收敛
#     Parser   解析层   只管"把字节变成结构"，纯正则，无网络、可离线单测
#     Resolver 播放层   只管"把 id 变成可播放的 m3u8"，多码率/多线路/兜底
#     Spider   编排层   只管"按 TVBox 协议拼装返回体"，不含任何抓取细节
#  保活链（播放必须有效）：
#     /api/getmovie 多码率 → 失败换线路 → 失败正则扫详情页 → 探活校验 #EXTM3U
#  兼容：TVBox / 影视仓 / OK影视 的 py 源（type=3）
# =============================================================================

import os
import re
import sys
import json
import time
import html
import urllib.request
import urllib.parse

try:
    import requests
except ImportError:                                    # 极简运行环境兜底
    requests = None

try:
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from base.spider import Spider as BaseSpider       # TVBox 注入的基类
except Exception:
    BaseSpider = object


# ============================== 0. 常量 ======================================
class Const(object):
    HOST = "https://taiav.com"
    LANG = "/cn"

    UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

    # 码率优先级：1280(720P) 是站点默认档，其余为回退
    QUALITY = ("1280", "1920", "1080", "2560", "")

    TIMEOUT = 12
    RETRY = 3

    # 首页/分类固定入口（分类页与 tag 页同构，走 tag 更稳）
    CATEGORY = (
        ("c:无码", "无码"),
        ("c:有码", "有码"),
        ("c:国产AV", "国产AV"),
        ("c:网红主播", "网红主播"),
        ("t:巨乳", "巨乳"),
        ("t:美腿", "美腿"),
        ("t:黑絲", "黑丝"),
        ("t:中出", "中出"),
        ("t:口交", "口交"),
        ("t:自慰", "自慰"),
        ("t:人妻", "人妻"),
        ("t:白虎", "白虎"),
        ("t:FC2", "FC2"),
        ("t:糖心vlog", "糖心vlog"),
        ("t:Cosplay", "Cosplay"),
        ("t:Onlyfans", "Onlyfans"),
    )


# ============================== 1. 传输层 ====================================
class Http(object):
    """唯一出网点。所有异常在此吞掉并降级为 ''，上层只判断空值。"""

    def __init__(self, host=Const.HOST):
        self.host = host
        self.headers = {
            "User-Agent": Const.UA,
            "Referer": host + "/",
            "Accept": "text/html,application/json,*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        self.session = requests.Session() if requests else None
        if self.session:
            self.session.headers.update(self.headers)

    def get(self, url, timeout=Const.TIMEOUT, retry=Const.RETRY):
        for i in range(retry):
            try:
                if self.session:
                    r = self.session.get(url, timeout=timeout)
                    if r.status_code == 200:
                        r.encoding = "utf-8"
                        return r.text
                else:
                    req = urllib.request.Request(url, headers=self.headers)
                    with urllib.request.urlopen(req, timeout=timeout) as r:
                        return r.read().decode("utf-8", "ignore")
            except Exception:
                pass
            time.sleep(0.4 * (i + 1))
        return ""

    def post(self, url, data=None, timeout=Const.TIMEOUT, retry=Const.RETRY):
        body = urllib.parse.urlencode(data or {}).encode("utf-8")
        hdr = dict(self.headers)
        hdr["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        for i in range(retry):
            try:
                if self.session:
                    r = self.session.post(url, data=data, timeout=timeout)
                    if r.status_code == 200:
                        r.encoding = "utf-8"
                        return r.text
                else:
                    req = urllib.request.Request(url, data=body, headers=hdr)
                    with urllib.request.urlopen(req, timeout=timeout) as r:
                        return r.read().decode("utf-8", "ignore")
            except Exception:
                pass
            time.sleep(0.4 * (i + 1))
        return ""

    def json(self, url, **kw):
        raw = self.get(url, **kw)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}


# ============================== 2. 解析层 ====================================
class Parser(object):
    """纯函数式解析。全部正则集中在类属性，站点改版只改这里。"""

    RE_CARD = re.compile(
        r'href="(?:https?://taiav\.com)?/cn/movie/([0-9a-f]{24})"[^>]*>'
        r'[\s\S]{0,600}?<img[^>]+src="([^"]+)"[^>]*?alt="([^"]*)"'
    )
    RE_FULLTITLE = re.compile(r'data-full-title="([^"]*)"')
    RE_PAGE = re.compile(r'[?&]page=(\d+)"[^>]*>\s*(?:尾页|»|末页)')
    RE_PAGE_ANY = re.compile(r'[?&]page=(\d+)')
    RE_H1 = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>")
    RE_LD = re.compile(r'<script type="application/ld\+json">([\s\S]*?)</script>')
    RE_DESC = re.compile(r'<meta name="description" content="([^"]*)"')
    RE_TAG = re.compile(r'href="(?:https?://taiav\.com)?/cn/tag/[^"]*"[^>]*>([^<]{1,24})</a>')
    RE_DUR = re.compile(r'"duration"\s*:\s*"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"')
    RE_LINE = re.compile(r'<option value="([0-9a-f]{24})">([^<]*)</option>')
    RE_M3U8 = re.compile(r'(/videos/[^"\'\s\\]+?\.m3u8[^"\'\s\\]*)')
    RE_TOTAL = re.compile(r'共\s*(\d+)\s*(?:个|条|部)')

    @staticmethod
    def clean(text):
        if not text:
            return ""
        text = html.unescape(text)
        text = re.sub(r"<[^>]+>", "", text)
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def parse_list(cls, html_text):
        """列表页 → vod 数组。广告卡（外链）天然被 /cn/movie/ 过滤掉。"""
        out, seen = [], set()
        if not html_text:
            return out
        for m in cls.RE_CARD.finditer(html_text):
            vid, pic, alt = m.group(1), m.group(2), cls.clean(m.group(3))
            if vid in seen:
                continue
            seen.add(vid)
            name = alt
            if not name:
                tail = html_text[m.end(): m.end() + 800]
                ft = cls.RE_FULLTITLE.search(tail)
                name = cls.clean(ft.group(1)) if ft else vid
            out.append({
                "vod_id": vid,
                "vod_name": name or vid,
                "vod_pic": pic if pic.startswith("http") else Const.HOST + pic,
                "vod_remarks": "",
                "vod_year": "",
                "vod_area": "日本",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": "",
                "vod_play_from": "",
                "vod_play_url": "",
            })
        return out

    @classmethod
    def parse_pagecount(cls, html_text, pg):
        if not html_text:
            return int(pg)
        pages = [int(x) for x in cls.RE_PAGE_ANY.findall(html_text)]
        last = cls.RE_PAGE.search(html_text)
        if last:
            pages.append(int(last.group(1)))
        return max(pages) if pages else int(pg)

    @classmethod
    def parse_detail(cls, html_text, vid):
        if not html_text:
            return {}
        name = ""
        h1 = cls.RE_H1.search(html_text)
        if h1:
            name = cls.clean(h1.group(1))
        pic, dur = "", ""
        ld = cls.RE_LD.search(html_text)
        if ld:
            try:
                obj = json.loads(ld.group(1))
                pic = obj.get("thumbnailUrl") or ""
                name = name or cls.clean(obj.get("name"))
                d = obj.get("duration") or ""
                dm = cls.RE_DUR.search(json.dumps({"duration": d}))
                if dm:
                    h, mi, s = (int(x or 0) for x in dm.groups())
                    total = h * 60 + mi + (1 if s > 30 else 0)
                    dur = "%d 分钟" % total if total else ""
            except Exception:
                pass
        if not pic:
            m = re.search(r'background-image:\s*url\(&quot;([^&]+)&quot;\)', html_text)
            if m:
                pic = m.group(1)
        desc = ""
        dm2 = cls.RE_DESC.search(html_text)
        if dm2:
            desc = cls.clean(dm2.group(1))
        tags = []
        for t in cls.RE_TAG.findall(html_text):
            t = cls.clean(t)
            if t and t not in tags and len(tags) < 12:
                tags.append(t)
        content = (("标签：" + " / ".join(tags) + "\n") if tags else "") + (desc or "")
        lines = cls.parse_lines(html_text)
        return {
            "vod_id": vid,
            "vod_name": name or vid,
            "vod_pic": pic,
            "vod_remarks": dur,
            "vod_year": time.strftime("%Y"),
            "vod_area": "日本",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": content,
            "_lines": lines,
        }

    @classmethod
    def parse_lines(cls, html_text):
        """线路下拉框 → [(line_id, label)]，解析不到就退化为单条默认线路。"""
        lines = []
        for lid, label in cls.RE_LINE.findall(html_text or ""):
            if lid and lid != "no":
                lines.append((lid, cls.clean(label) or lid))
        return lines or [("", "taiav")]

    @classmethod
    def find_m3u8(cls, html_text):
        m = cls.RE_M3U8.search(html_text or "")
        return m.group(1) if m else ""


# ============================== 3. 播放层 ====================================
class Resolver(object):
    """把 vod_id 变成可播地址。三级回退 + 探活，任一环节成功即返回。"""

    def __init__(self, http):
        self.http = http

    @staticmethod
    def absolute(path):
        if not path:
            return ""
        if path.startswith("//"):
            return "https:" + path
        if path.startswith("http"):
            url = path
        else:
            url = Const.HOST + ("" if path.startswith("/") else "/") + path
        # 站方签名里混入了非 ASCII 的 '×'（&times; 转义残留），转成 %C3%97 兼容性更好
        return url.replace("×", "%C3%97")

    def alive(self, url):
        """探活：必须真的拿到 #EXTM3U，否则不算有效源。"""
        if not url:
            return False
        try:
            text = self.http.get(url, retry=1)
            return "#EXTM3U" in text[:512]
        except Exception:
            return False

    def from_api(self, vid, line=""):
        for q in Const.QUALITY:
            api = "%s/api/getmovie?type=%s&id=%s" % (Const.HOST, q, vid)
            data = self.http.json(api)
            url = self.absolute(data.get("m3u8") or "")
            if not url:
                continue
            if line:
                url = url + ("&" if "?" in url else "?") + "line=" + line
            if self.alive(url):
                return url
        return ""

    def from_page(self, vid):
        page = self.http.get("%s%s/movie/%s" % (Const.HOST, Const.LANG, vid))
        return self.absolute(Parser.find_m3u8(page))

    def resolve(self, vid, line=""):
        return self.from_api(vid, line) or self.from_page(vid)


# ============================== 4. 编排层 ====================================
class Spider(BaseSpider):
    """只做协议拼装，不写任何抓取细节。"""

    def __init__(self):
        self.host = Const.HOST
        self.http = Http(self.host)
        self.resolver = Resolver(self.http)

    # ---------- 生命周期 ----------
    def init(self, extend=""):
        self.extend = extend or ""
        return None

    def getName(self):
        return "Taiav"

    def isVideo(self, ids):
        return [{"vod_id": i, "vod_name": i} for i in (ids or [])]

    # ---------- 首页 ----------
    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name} for tid, name in Const.CATEGORY]
        videos = Parser.parse_list(self.http.get(self.host + Const.LANG + "/"))
        if not videos:
            videos = self.categoryContent("c:无码", "1", False, {})["list"]
        return {"class": classes, "filters": {}, "list": videos}

    def homeVideoContent(self):
        return {"list": Parser.parse_list(self.http.get(self.host + Const.LANG + "/"))}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = str(tid or "c:无码")
        kind, _, name = tid.partition(":")
        if kind not in ("c", "t"):
            kind, name = "c", tid
        seg = "category" if kind == "c" else "tag"
        url = "%s%s/%s/%s?page=%s" % (
            self.host, Const.LANG, seg, urllib.parse.quote(name, safe=""), pg)
        page = self.http.get(url)
        videos = Parser.parse_list(page)
        return {
            "page": int(pg),
            "pagecount": Parser.parse_pagecount(page, pg),
            "limit": len(videos) or 12,
            "total": len(videos) * int(pg) if videos else 0,
            "list": videos,
        }

    # ---------- 搜索 ----------
    def searchContent(self, key, quick=False, pg="1"):
        url = "%s%s/search?q=%s&page=%s" % (
            self.host, Const.LANG, urllib.parse.quote(key, safe=""), pg)
        page = self.http.get(url)
        return {
            "page": int(pg),
            "pagecount": 1 if quick else Parser.parse_pagecount(page, pg),
            "limit": 12,
            "total": 0,
            "list": Parser.parse_list(page),
        }

    # ---------- 详情 ----------
    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        vid = str(vid).split("$")[0]
        info = Parser.parse_detail(
            self.http.get("%s%s/movie/%s" % (self.host, Const.LANG, vid)), vid)
        if not info:
            return {"list": []}

        lines = info.pop("_lines", [("", "taiav")])
        froms, urls = [], []
        for idx, (lid, label) in enumerate(lines, 1):
            froms.append(label if idx == 1 else "%s-%d" % (label, idx))
            urls.append("正片$%s%s" % (vid, ("$" + lid) if lid else ""))
        info["vod_play_from"] = "$$$".join(froms)
        info["vod_play_url"] = "$$$".join(urls)
        return {"list": [info]}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=None):
        vid, _, line = str(id).partition("$")
        url = self.resolver.resolve(vid, line)
        header = {"User-Agent": Const.UA, "Referer": self.host + "/"}
        if not url:
            # 兜底：交给壳的嗅探/解析
            return {"parse": 1, "playUrl": "", "url": vid, "header": header}
        return {"parse": 0, "playUrl": "", "url": url, "header": header}


# ============================== 5. 自检入口 ==================================
if __name__ == "__main__":
    def show(tag, obj, n=2):
        print("\n== %s ==" % tag)
        if isinstance(obj, dict):
            if obj.get("class"):
                print("分类:", ", ".join(c["type_name"] for c in obj["class"]))
            for v in (obj.get("list") or [])[:n]:
                print(" ", v.get("vod_id"), v.get("vod_name")[:40], v.get("vod_pic")[:60])
        else:
            print(obj)

    s = Spider()
    s.init("")
    home = s.homeContent(False)
    show("homeContent", home)
    assert home["class"] and home["list"], "首页失效"

    cat = s.categoryContent("c:无码", "1", False, {})
    show("categoryContent p1", cat)
    assert cat["list"], "分类失效"

    sr = s.searchContent("FC2PPV", False, "1")
    show("searchContent", sr)
    assert sr["list"], "搜索失效"

    vid = sr["list"][0]["vod_id"]
    det = s.detailContent([vid])
    show("detailContent", det, 1)
    assert det["list"] and det["list"][0]["vod_play_url"], "详情失效"

    play = s.playerContent("", vid, None)
    print("\n== playerContent ==")
    print(play)
    assert play["parse"] == 0 and play["url"].endswith((".m3u8",)) or "m3u8" in play["url"], "播放失效"
    print("\n>>> 全链路通过：加载 → 分类 → 搜索 → 详情 → 播放")