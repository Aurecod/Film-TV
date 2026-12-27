# -*- coding: utf-8 -*-
# TVBox py 插件：多啪视频（duopa12.xyz）
# 视频 / 短剧 / 小说 / 漫画 四个板块分流，每个板块都有子分类
# 视频、短剧：详情页里的 playval 是 base64 的 m3u8，直接解出来给播放器
# 小说：章节走站点 /noveltxt 接口，本地深色阅读页
# 漫画：章节图走 /chapterimg-batch 接口（base64 data URI），本地图片阅读页
# 用法：TVBox -> 配置中心 -> 加一条 type=3 的源 -> api 指向本文件

import sys
import re
import json
import time
import base64
import html as htmlmod
import threading
import urllib.request
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE = "https://www.duopa12.xyz"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# ---------------- 全站分类（四个板块分流，每个板块下都有子分类） ----------------
# (tid, 中文名, 路径, 排序参数)  排序参数 ''=不传 / newtime / click
CATS = [
    # ---- 视频 ----
    ("v_all",  "视频·全部最新", "/vods/", "newtime"),
    ("v_hot",  "视频·全部热门", "/vods/", "click"),
    ("v1",     "视频·一区",     "/vods/1/", ""),
    ("v2",     "视频·二区",     "/vods/2/", ""),
    ("v3",     "视频·三区",     "/vods/3/", ""),
    ("v4",     "视频·四区",     "/vods/4/", ""),
    ("v5",     "视频·五区",     "/vods/5/", ""),

    # ---- 短剧 ----
    ("p_new",  "短剧·最新",     "/playlets/", "newtime"),
    ("p_hot",  "短剧·热门",     "/playlets/", "click"),

    # ---- 小说（按题材分） ----
    ("b_all",  "小说·全部",     "/books/", ""),
    ("b_47",   "小说·公司职场", "/books/47/", ""),
    ("b_63",   "小说·编辑推荐", "/books/63/", ""),
    ("b_62",   "小说·经验故事", "/books/62/", ""),
    ("b_61",   "小说·动漫游戏", "/books/61/", ""),
    ("b_59",   "小说·人妻女友", "/books/59/", ""),
    ("b_58",   "小说·绿帽主题", "/books/58/", ""),
    ("b_57",   "小说·西方主题", "/books/57/", ""),
    ("b_56",   "小说·露出暴露", "/books/56/", ""),
    ("b_55",   "小说·多人群交", "/books/55/", ""),
    ("b_54",   "小说·古典玄幻", "/books/54/", ""),
    ("b_53",   "小说·名人明星", "/books/53/", ""),
    ("b_52",   "小说·都市生活", "/books/52/", ""),
    ("b_51",   "小说·学生校园", "/books/51/", ""),
    ("b_49",   "小说·同性主题", "/books/49/", ""),
    ("b_48",   "小说·强暴性虐", "/books/48/", ""),
    ("b_46",   "小说·家庭乱伦", "/books/46/", ""),
    ("b_66",   "小说·短篇",     "/books/66/", ""),

    # ---- 漫画（按标签分） ----
    ("c_all",  "漫画·全部",     "/comics/", ""),
    ("c_tag_恋爱", "漫画·恋爱", "/tags/3/", ""),
    ("c_tag_秘密", "漫画·秘密", "/tags/3/", ""),
    ("c_tag_完结", "漫画·完结", "/tags/3/", ""),
    ("c_tag_少女", "漫画·少女", "/tags/3/", ""),
    ("c_tag_人妻", "漫画·人妻", "/tags/3/", ""),
    ("c_tag_女友", "漫画·女友", "/tags/3/", ""),
    ("c_tag_催眠", "漫画·催眠", "/tags/3/", ""),
    ("c_tag_游戏", "漫画·游戏", "/tags/3/", ""),
    ("c_tag_指南", "漫画·指南", "/tags/3/", ""),
    ("c_tag_太妹", "漫画·太妹", "/tags/3/", ""),
    ("c_tag_老师", "漫画·老师", "/tags/3/", ""),
    ("c_tag_不要", "漫画·不要", "/tags/3/", ""),
    ("c_tag_同居", "漫画·同居", "/tags/3/", ""),
    ("c_tag_物语", "漫画·物语", "/tags/3/", ""),
    ("c_tag_朋友", "漫画·朋友", "/tags/3/", ""),
    ("c_tag_成人", "漫画·成人", "/tags/3/", ""),
    ("c_tag_守护", "漫画·守护", "/tags/3/", ""),
    ("c_tag_魔法", "漫画·魔法", "/tags/3/", ""),
    ("c_tag_妈妈", "漫画·妈妈", "/tags/3/", ""),
    ("c_tag_诱惑", "漫画·诱惑", "/tags/3/", ""),
]

CAT_MAP = dict((t, (n, p, s)) for t, n, p, s in CATS)

CARD_RE = re.compile(r'<li class="card[^"]*">(.*?)</li>', re.S)
HREF_RE = re.compile(r'href="(/(?:play|playlet/play|book|comic)/\d+/)"')
IMG_RE = re.compile(r'<img[^>]*>', re.S)
SRC_RE = re.compile(r'data-src="([^"]+)"')
ALT_RE = re.compile(r'alt="([^"]*)"')
TITLE_RE = re.compile(r'<h2 class="card-title"><a[^>]*>(.*?)</a>', re.S)
TAG_RE = re.compile(r'<span class="novel-tag">([^<]+)</span>')
META_RE = re.compile(r'<span class="(?:badge duration|cover-status)">(.*?)</span>', re.S)
PAGER_RE = re.compile(r'<span class="pager-current">(\d+)/(\d+)</span>')
PLAYVAL_RE = re.compile(r'<div class="playval hidden">([^<]+)</div>')
H1_RE = re.compile(r'<h1[^>]*itemprop="name"[^>]*>(.*?)</h1>', re.S)
OGIMG_RE = re.compile(r'property="og:image" content="([^"]+)"')
CHAPTER_RE = re.compile(r'href="(/(?:book|comic)/(\d+)/(\d+)/)"[^>]*>(.*?)</a>', re.S)
EPISODE_RE = re.compile(r'href="(/playlet/play/(\d+)/\?episode=(\d+))"[^>]*>([^<]*)</a>')


def _clean(s):
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmlmod.unescape(s)
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    return re.sub(r"\n{2,}", "\n", s).strip()


def _num(s):
    m = re.search(r"\d+", s or "")
    return int(m.group(0)) if m else 0


class Spider(BaseSpider):
    def __init__(self):
        self.cfg = {}
        self.site = SITE
        self._srv = None
        self._srv_port = 0
        self._covers = {}
        self._lock = threading.Lock()

    # ---------------- 基础 ----------------
    def getName(self):
        return "多啪视频"

    def init(self, extend=""):
        ext = {}
        if extend:
            try:
                ext = json.loads(extend) if isinstance(extend, str) else (extend or {})
            except Exception:
                ext = {"base": str(extend).strip()}
        self.cfg = ext or {}
        b = (self.cfg.get("base") or self.cfg.get("site") or "").strip()
        if b:
            if not b.startswith("http"):
                b = "https://" + b
            self.site = b.rstrip("/")
        else:
            self.site = SITE
        return None

    def isVideoFormat(self, url):
        return bool(url) and bool(re.search(r"\.(m3u8|mp4)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            if self._srv is not None:
                self._srv.shutdown()
                self._srv.server_close()
        except Exception:
            pass
        self._srv = None

    # ---------------- 网络 ----------------
    def _headers(self, ref=None):
        h = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/json,*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": ref or (self.site + "/"),
        }
        return h

    def _get(self, url, ref=None, retry=2, timeout=20, binary=False, data=None):
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.site + url
        last = None
        for i in range(retry + 1):
            try:
                req = urllib.request.Request(url, data=data, headers=self._headers(ref))
                r = urllib.request.urlopen(req, timeout=timeout)
                raw = r.read()
                if binary:
                    return raw
                try:
                    return raw.decode("utf-8", "ignore")
                except Exception:
                    return raw.decode("gbk", "ignore")
            except Exception as e:
                last = e
                time.sleep(0.6)
        if last:
            raise last
        return "" if not binary else b""

    def _post(self, url, fields, ref=None, timeout=20):
        data = urllib.parse.urlencode(fields).encode("utf-8")
        h = self._headers(ref)
        h["X-Requested-With"] = "XMLHttpRequest"
        h["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        req = urllib.request.Request(url, data=data, headers=h)
        raw = urllib.request.urlopen(req, timeout=timeout).read()
        try:
            return raw.decode("utf-8", "ignore")
        except Exception:
            return raw.decode("gbk", "ignore")

    # ---------------- 封面代理 ----------------
    def _pic_url(self, src):
        """把 /cover-batch/<hash>#<idx> 转成本机代理地址，取不到就回站点接口"""
        if not src:
            return ""
        m = re.search(r"/cover-batch/([0-9a-f]+)#(\d+)", src)
        if not m:
            if src.startswith("/"):
                return self.site + src
            return src
        h, idx = m.group(1), m.group(2)
        port = self._ensure_server()
        if port:
            return "http://127.0.0.1:%d/cover/%s/%s" % (port, h, idx)
        return "%s/cover-batch/%s" % (self.site, h)

    def _cover_batch(self, h):
        with self._lock:
            d = self._covers.get(h)
            if d is not None:
                return d
        raw = self._get("%s/cover-batch/%s" % (self.site, h), timeout=25)
        try:
            d = json.loads(raw)
        except Exception:
            d = {}
        with self._lock:
            if len(self._covers) >= 3:
                try:
                    self._covers.pop(next(iter(self._covers)))
                except Exception:
                    pass
            self._covers[h] = d
        return d

    def _cover_img(self, h, idx):
        d = self._cover_batch(h)
        v = d.get(str(idx)) or d.get(idx) or ""
        if isinstance(v, str) and v.startswith("data:"):
            b64 = v.split(",", 1)[-1]
            return base64.b64decode(b64), "image/jpeg"
        return b"", "image/jpeg"

    # ---------------- 列表解析 ----------------
    def _cards(self, h):
        out = []
        seen = set()
        for m in CARD_RE.finditer(h or ""):
            blk = m.group(1)
            hm = HREF_RE.search(blk)
            if not hm:
                continue
            href = hm.group(1)
            if href in seen:
                continue
            seen.add(href)
            # 标题
            tm = TITLE_RE.search(blk)
            title = _clean(tm.group(1)) if tm else ""
            img = IMG_RE.search(blk)
            pic_src = ""
            alt = ""
            if img:
                sm = SRC_RE.search(img.group(0))
                am = ALT_RE.search(img.group(0))
                pic_src = sm.group(1) if sm else ""
                alt = htmlmod.unescape(am.group(1)) if am else ""
            if not title:
                title = alt
            if not title:
                continue
            # 类型前缀
            if href.startswith("/playlet/play/"):
                vid = "p:" + href.split("/")[3]
                kind = "短剧"
            elif href.startswith("/play/"):
                vid = "v:" + href.split("/")[2]
                kind = "视频"
            elif href.startswith("/book/"):
                vid = "b:" + href.split("/")[2]
                kind = "小说"
            else:
                vid = "c:" + href.split("/")[2]
                kind = "漫画"
            # 备注
            remarks = ""
            if kind in ("小说", "漫画"):
                tg = TAG_RE.search(blk)
                if tg:
                    remarks = _clean(tg.group(1))
                mm = META_RE.search(blk)
                if mm:
                    extra = _clean(mm.group(1))
                    extra = re.sub(r"\s+", " ", extra)
                    if extra and extra not in remarks:
                        remarks = (remarks + " " + extra).strip()
            else:
                mm = META_RE.search(blk)
                if mm:
                    remarks = _clean(mm.group(1))
                if not remarks:
                    dm = re.search(r'<span class="badge duration">(.*?)</span>', blk, re.S)
                    if dm:
                        remarks = _clean(dm.group(1))
            out.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._pic_url(pic_src),
                "vod_remarks": remarks[:40],
                "vod_year": "",
                "vod_area": "",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": "",
            })
        return out

    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        return {"class": [{"type_id": t, "type_name": n} for t, n, _p, _s in CATS]}

    def homeVideoContent(self):
        try:
            return {"list": self._cards(self._get(self.site + "/vods/"))}
        except Exception:
            return {"list": []}

    # ---------------- 分类 ----------------
    def _cat_url(self, tid, pg):
        name, path, sort = CAT_MAP.get(tid, ("", "/vods/", ""))
        if tid.startswith("c_tag_"):
            kw = tid[6:]
            url = "%s?page=%d&keyword=%s" % (path, pg, urllib.parse.quote(kw))
            return url
        sep = "&" if "?" in path else "?"
        if sort:
            return "%s%spage=%d&sort=%s" % (path, sep, pg, sort)
        return "%s%spage=%d" % (path, sep, pg)

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        url = self._cat_url(tid, pg)
        try:
            h = self._get(url)
        except Exception:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 20, "total": 0}
        lst = self._cards(h)
        pc = 1
        m = PAGER_RE.search(h or "")
        if m:
            try:
                pc = int(m.group(2))
            except Exception:
                pc = 1
        return {"list": lst, "page": pg, "pagecount": pc, "limit": len(lst) or 20,
                "total": pc * 20}

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        if not vid:
            return {"list": []}
        kind, _, oid = vid.partition(":")
        try:
            if kind == "v":
                return {"list": [self._detail_video(oid)]}
            if kind == "p":
                return {"list": [self._detail_playlet(oid)]}
            if kind == "b":
                return {"list": [self._detail_book(oid)]}
            if kind == "c":
                return {"list": [self._detail_comic(oid)]}
        except Exception:
            pass
        return {"list": []}

    def _detail_video(self, oid):
        url = "%s/play/%s/" % (self.site, oid)
        h = self._get(url)
        title = ""
        bc = re.search(r'<nav class="breadcrumb".*?</nav>', h, re.S)
        if bc:
            bm = re.search(r"<strong>([^<]+)</strong>", bc.group(0))
            if bm:
                title = _clean(bm.group(1))
        if not title:
            tm = H1_RE.search(h)
            title = _clean(tm.group(1)).replace("在线播放", "") if tm else ("视频 " + oid)
        pv = PLAYVAL_RE.search(h)
        m3u8 = ""
        if pv:
            try:
                m3u8 = base64.b64decode(pv.group(1).strip()).decode("utf-8", "ignore").strip()
            except Exception:
                m3u8 = ""
        tags = re.findall(r'<a href="/tags/1/\?keyword=[^"]*">([^<]+)</a>', h)
        meta = re.findall(r'<span><i class="fa-regular fa-[^"]*"></i>\s*([^<]+)</span>', h)
        content = "标签：" + "、".join(t for t in tags[:12]) if tags else ""
        if meta:
            content = (content + "  " if content else "") + " · ".join(_clean(x) for x in meta[:3])
        eps = ["正片$v:%s" % oid]
        return {
            "vod_id": "v:" + oid, "vod_name": title, "vod_pic": "",
            "type_name": "视频", "vod_year": "", "vod_area": "",
            "vod_remarks": _clean(meta[1]) if len(meta) > 1 else "",
            "vod_actor": "", "vod_director": "",
            "vod_content": content.strip() or "多啪视频",
            "vod_play_from": "多啪视频",
            "vod_play_url": "#".join(eps),
        }

    def _detail_playlet(self, oid):
        url = "%s/playlet/play/%s/" % (self.site, oid)
        h = self._get(url)
        title = ""
        tm = H1_RE.search(h)
        if tm:
            title = _clean(tm.group(1)).replace("在线播放", "")
        if not title:
            bm = re.search(r'<a href="/playlets/">[^<]*</a>\s*<i[^>]*></i>\s*<strong>([^<]+)</strong>', h)
            title = _clean(bm.group(1)) if bm else ("短剧 " + oid)
        eps = []
        eblock = re.search(r'<ul class="episode-list">(.*?)</ul>', h, re.S)
        src = eblock.group(1) if eblock else h
        for m in EPISODE_RE.finditer(src):
            ep = m.group(3)
            nm = _clean(m.group(4)) or ("第%s集" % ep)
            eps.append((int(ep), nm))
        seen = set()
        uniq = []
        for e, nm in sorted(eps):
            if e in seen:
                continue
            seen.add(e)
            uniq.append("%s$p:%s:%d" % (nm, oid, e))
        if not uniq:
            uniq = ["正片$p:%s:1" % oid]
        pic = ""
        pm = OGIMG_RE.search(h)
        if pm:
            pic = pm.group(1)
        return {
            "vod_id": "p:" + oid, "vod_name": title, "vod_pic": pic,
            "type_name": "短剧", "vod_year": "", "vod_area": "",
            "vod_remarks": "共%d集" % len(uniq), "vod_actor": "", "vod_director": "",
            "vod_content": "多啪视频 · 短剧",
            "vod_play_from": "多啪视频",
            "vod_play_url": "#".join(uniq),
        }

    def _chapters(self, h, oid, kind):
        """章节列表：返回 [(序号, 标题, 章节id)]，按序号升序"""
        out = []
        seen = set()
        grid = re.search(r'<ul class="chapter-grid[^"]*">(.*?)</ul>', h or "", re.S)
        src = grid.group(1) if grid else (h or "")
        for m in CHAPTER_RE.finditer(src):
            cid = m.group(3)
            if cid in seen:
                continue
            seen.add(cid)
            nm = _clean(re.sub(r"<em>NEW</em>", "", m.group(4), flags=re.I))
            nm = re.sub(r"[:：]\s*$", "", nm).strip()
            if not nm:
                nm = ("第%s章" if kind == "b" else "第%s话") % cid
            n = _num(nm)
            out.append((n, nm, cid))
        # 数字序升序；没数字的按原顺序放后面
        out.sort(key=lambda x: (x[0] == 0, x[0]))
        return out

    def _detail_book(self, oid):
        url = "%s/book/%s/" % (self.site, oid)
        h = self._get(url)
        tm = H1_RE.search(h)
        title = _clean(tm.group(1)) if tm else ("小说 " + oid)
        pic = ""
        pm = OGIMG_RE.search(h)
        if pm:
            pic = pm.group(1)
        desc = ""
        dm = re.search(r'<p class="book-desc"[^>]*>(.*?)</p>', h, re.S)
        if dm:
            desc = _clean(dm.group(1))
        cm = re.search(r'分类：</span>([^<]*)</span>', h)
        cat = _clean(cm.group(1)) if cm else ""
        if not cat:
            cm2 = re.search(r'<span><i class="fa-regular fa-folder"></i>\s*分类：([^<]+)</span>', h)
            if cm2:
                cat = _clean(cm2.group(1))
        chs = self._chapters(h, oid, "b")
        eps = ["%s$bc:%s:%s" % (nm, oid, cid) for _n, nm, cid in chs]
        return {
            "vod_id": "b:" + oid, "vod_name": title, "vod_pic": pic,
            "type_name": cat or "小说", "vod_year": "", "vod_area": "",
            "vod_remarks": ("共%d章" % len(eps)) if eps else "",
            "vod_actor": "", "vod_director": "",
            "vod_content": desc or ("多啪视频 · 小说"),
            "vod_play_from": "多啪阅读",
            "vod_play_url": "#".join(eps),
        }

    def _detail_comic(self, oid):
        url = "%s/comic/%s/" % (self.site, oid)
        h = self._get(url)
        tm = H1_RE.search(h)
        title = _clean(tm.group(1)) if tm else ("漫画 " + oid)
        pic = ""
        pm = OGIMG_RE.search(h)
        if pm:
            pic = pm.group(1)
        desc = ""
        dm = re.search(r'<p class="book-desc"[^>]*>(.*?)</p>', h, re.S)
        if dm:
            desc = _clean(dm.group(1))
        cm = re.search(r'<span><i class="fa-regular fa-folder"></i>\s*分类：([^<]+)</span>', h)
        cat = _clean(cm.group(1)) if cm else ""
        chs = self._chapters(h, oid, "c")
        eps = ["%s$cc:%s:%s" % (nm, oid, cid) for _n, nm, cid in chs]
        return {
            "vod_id": "c:" + oid, "vod_name": title, "vod_pic": pic,
            "type_name": cat or "漫画", "vod_year": "", "vod_area": "",
            "vod_remarks": ("共%d话" % len(eps)) if eps else "",
            "vod_actor": "", "vod_director": "",
            "vod_content": desc or ("多啪视频 · 漫画"),
            "vod_play_from": "多啪漫画",
            "vod_play_url": "#".join(eps),
        }

    # ---------------- 播放 ----------------
    def _playval(self, url):
        h = self._get(url)
        pv = PLAYVAL_RE.search(h or "")
        if not pv:
            return ""
        try:
            return base64.b64decode(pv.group(1).strip()).decode("utf-8", "ignore").strip()
        except Exception:
            return ""

    def playerContent(self, flag, id, vipFlags):
        pid = str(id or "").strip()
        if not pid:
            return {"parse": 1, "playUrl": "", "url": self.site + "/", "header": ""}
        try:
            if pid.startswith("v:"):
                oid = pid.split(":", 1)[1]
                u = self._playval("%s/play/%s/" % (self.site, oid))
                if u:
                    return {"parse": 0, "playUrl": "", "url": u,
                            "header": json.dumps({"User-Agent": UA, "Referer": self.site + "/"})}
            if pid.startswith("p:"):
                parts = pid.split(":")
                oid = parts[1] if len(parts) > 1 else ""
                ep = parts[2] if len(parts) > 2 else "1"
                u = self._playval("%s/playlet/play/%s/?episode=%s" % (self.site, oid, ep))
                if u:
                    return {"parse": 0, "playUrl": "", "url": u,
                            "header": json.dumps({"User-Agent": UA, "Referer": self.site + "/"})}
            if pid.startswith("bc:"):
                parts = pid.split(":")
                port = self._ensure_server()
                if port:
                    return {"parse": 1, "playUrl": "", "jxs": "",
                            "url": "http://127.0.0.1:%d/novel/%s/%s" % (port, parts[1], parts[2]),
                            "header": ""}
                return {"parse": 1, "playUrl": "", "url": "%s/book/%s/%s/" % (self.site, parts[1], parts[2]),
                        "header": ""}
            if pid.startswith("cc:"):
                parts = pid.split(":")
                port = self._ensure_server()
                if port:
                    return {"parse": 1, "playUrl": "", "jxs": "",
                            "url": "http://127.0.0.1:%d/comic/%s/%s" % (port, parts[1], parts[2]),
                            "header": ""}
                return {"parse": 1, "playUrl": "", "url": "%s/comic/%s/%s/" % (self.site, parts[1], parts[2]),
                        "header": ""}
            if pid.startswith("http"):
                return {"parse": 0, "playUrl": "", "url": pid, "header": ""}
        except Exception:
            pass
        return {"parse": 1, "playUrl": "", "url": self.site + "/", "header": ""}

    # ---------------- 本地服务（封面 / 小说阅读页 / 漫画阅读页） ----------------
    def _ensure_server(self):
        if self._srv is not None:
            return self._srv_port
        spider = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _send(self, code, ctype, body):
                try:
                    if isinstance(body, str):
                        body = body.encode("utf-8")
                    self.send_response(code)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(body)
                except Exception:
                    pass

            def do_GET(self):
                try:
                    path, _, qs = self.path.partition("?")
                    q = urllib.parse.parse_qs(qs)
                    if path.startswith("/cover/"):
                        parts = path.split("/")
                        h, idx = parts[2], parts[3]
                        img, ct = spider._cover_img(h, idx)
                        if img:
                            self._send(200, ct, img)
                        else:
                            self._send(404, "text/plain", b"no")
                        return
                    if path.startswith("/cimg/"):
                        h = path[6:]
                        img, ct = spider._comic_img(h)
                        if img:
                            self._send(200, ct, img)
                        else:
                            self._send(404, "text/plain", b"no")
                        return
                    if path.startswith("/novel/"):
                        parts = path.split("/")
                        page = spider._render_novel(parts[2], parts[3])
                        self._send(200, "text/html; charset=utf-8", page)
                        return
                    if path.startswith("/comic/"):
                        parts = path.split("/")
                        page = spider._render_comic(parts[2], parts[3])
                        self._send(200, "text/html; charset=utf-8", page)
                        return
                    if path == "/favicon.ico":
                        self._send(204, "text/plain", b"")
                        return
                    self._send(404, "text/plain; charset=utf-8", "404")
                except Exception as e:
                    self._send(502, "text/plain; charset=utf-8", "err: %s" % e)

        for port in (0, 9984, 9985, 9986, 9987):
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", port), H)
                srv.daemon_threads = True
                real = srv.server_address[1]
                t = threading.Thread(target=srv.serve_forever)
                t.daemon = True
                t.start()
                self._srv = srv
                self._srv_port = real
                return real
            except Exception:
                continue
        return 0

    CSS = """
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>
    body{background:#121316;color:#d9d9d9;font:17px/1.9 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
         margin:0;padding:16px 16px 60px;max-width:900px;margin:0 auto}
    h1{font-size:20px;color:#fff;line-height:1.5;border-bottom:1px solid #2c2c2c;padding-bottom:10px;margin:0 0 12px}
    .meta{color:#7a7a7a;font-size:13px;margin:0 0 16px}
    p{margin:0 0 14px;text-indent:2em}
    .nav{display:flex;gap:10px;margin:18px 0;flex-wrap:wrap}
    .nav a{flex:1;min-width:90px;text-align:center;background:#1e2026;color:#cfcfcf;text-decoration:none;
           padding:10px 6px;border-radius:8px;font-size:15px}
    .nav a.dis{opacity:.35}
    .imgs img{display:block;width:100%;max-width:900px;height:auto;margin:0 auto 2px;background:#1c1e22}
    .foot{color:#666;font-size:12px;text-align:center;margin-top:20px}
    </style>"""

    def _render_novel(self, bid, cid):
        try:
            h = self._get("%s/book/%s/%s/" % (self.site, bid, cid))
        except Exception as e:
            return "<html><head><meta charset='utf-8'>%s</head><body><h3>章节拿不到</h3><pre>%s</pre></body></html>" % (
                self.CSS, htmlmod.escape(str(e)))
        tm = re.search(r"<title>(.*?)</title>", h)
        title = _clean(tm.group(1)).split("在线阅读")[0] if tm else ("第%s章" % cid)
        content = ""
        try:
            r = self._post("%s/noveltxt" % self.site,
                           {"bookid": bid, "chapterid": cid},
                           ref="%s/book/%s/%s/" % (self.site, bid, cid))
            d = json.loads(r)
            content = d.get("content") or ""
        except Exception:
            content = ""
        # 上一章/下一章
        prev_href, next_href = "", ""
        for m in re.finditer(r'<a href="(/book/\d+/\d+/|/book/\d+/)"[^>]*>([^<]*(?:上一页|下一页|上一章|下一章)[^<]*)</a>', h):
            u = m.group(1)
            if "上一" in m.group(2):
                prev_href = u
            elif "下一" in m.group(2):
                next_href = u
        nav = []
        if prev_href:
            m = re.match(r"/book/(\d+)/(\d+)/", prev_href)
            if m:
                nav.append("<a href='/novel/%s/%s'>上一章</a>" % (m.group(1), m.group(2)))
        if next_href:
            m = re.match(r"/book/(\d+)/(\d+)/", next_href)
            if m:
                nav.append("<a href='/novel/%s/%s'>下一章</a>" % (m.group(1), m.group(2)))
        nav_html = "<div class='nav'>%s</div>" % "".join(nav) if nav else ""
        paras = [p.strip() for p in re.split(r"\n+", content) if p.strip()]
        body = []
        if paras:
            for p in paras:
                body.append("<p>%s</p>" % htmlmod.escape(p))
        else:
            body.append("<p>这章没有正文。</p>")
        return ("<html><head><meta charset='utf-8'>%s</head><body>"
                "<h1>%s</h1><div class='meta'>%s · %d 段</div>%s%s%s"
                "<div class='foot'>多啪视频 · 小说</div></body></html>") % (
            self.CSS, htmlmod.escape(title), "多啪阅读", len(paras), nav_html,
            "".join(body), nav_html)

    def _comic_img(self, h):
        try:
            raw = self._get("%s/chapterimg-batch/%s" % (self.site, h), timeout=25)
            d = json.loads(raw)
            v = d.get("data") or ""
            if v.startswith("data:"):
                b64 = v.split(",", 1)[-1]
                return base64.b64decode(b64), "image/jpeg"
            if v.startswith("http"):
                return self._get(v, binary=True, timeout=25), "image/jpeg"
        except Exception:
            pass
        return b"", "image/jpeg"

    def _render_comic(self, cid, chid):
        try:
            h = self._get("%s/comic/%s/%s/" % (self.site, cid, chid))
        except Exception as e:
            return "<html><head><meta charset='utf-8'>%s</head><body><h3>章节拿不到</h3><pre>%s</pre></body></html>" % (
                self.CSS, htmlmod.escape(str(e)))
        tm = re.search(r"<title>(.*?)</title>", h)
        title = _clean(tm.group(1)).split("在线阅读")[0] if tm else ("第%s话" % chid)
        imgs = re.findall(r'data-src="(/chapterimg-batch/[0-9a-f]+)"', h)
        port = self._srv_port
        # 上一话/下一话
        prev_href, next_href = "", ""
        for m in re.finditer(r'<a href="(/comic/\d+/\d+/|/comic/\d+/)"[^>]*>([^<]*(?:上一话|下一话|上一页|下一页))</a>', h):
            u = m.group(1)
            if "上一" in m.group(2):
                prev_href = u
            elif "下一" in m.group(2):
                next_href = u
        nav = []
        if prev_href:
            m = re.match(r"/comic/(\d+)/(\d+)/", prev_href)
            if m:
                nav.append("<a href='/comic/%s/%s'>上一话</a>" % (m.group(1), m.group(2)))
        if next_href:
            m = re.match(r"/comic/(\d+)/(\d+)/", next_href)
            if m:
                nav.append("<a href='/comic/%s/%s'>下一话</a>" % (m.group(1), m.group(2)))
        nav_html = "<div class='nav'>%s</div>" % "".join(nav) if nav else ""
        parts = []
        for u in imgs:
            hh = u.rsplit("/", 1)[-1]
            parts.append("<img loading='lazy' src='http://127.0.0.1:%d/cimg/%s'>" % (port, hh))
        return ("<html><head><meta charset='utf-8'>%s</head><body>"
                "<h1>%s</h1><div class='meta'>%d 张 · 多啪漫画</div>%s"
                "<div class='imgs'>%s</div>%s"
                "<div class='foot'>多啪视频 · 漫画</div></body></html>") % (
            self.CSS, htmlmod.escape(title), len(imgs), nav_html, "".join(parts), nav_html)

    # ---------------- 搜索（四个板块一起搜） ----------------
    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"list": []}
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        q = urllib.parse.quote(key)
        jobs = [(1, "视频"), (4, "短剧"), (2, "小说"), (3, "漫画")]
        results = {}
        errors = []

        def work(mid):
            try:
                url = "%s/search/?modelid=%d&keyword=%s&page=%d" % (self.site, mid, q, pg)
                results[mid] = self._cards(self._get(url))
            except Exception as e:
                errors.append(e)

        ts = []
        for mid, _n in jobs:
            t = threading.Thread(target=work, args=(mid,))
            t.daemon = True
            t.start()
            ts.append(t)
        for t in ts:
            t.join(12)
        out = []
        seen = set()
        for mid, nm in jobs:
            for v in results.get(mid, []):
                if v["vod_id"] in seen:
                    continue
                seen.add(v["vod_id"])
                if nm not in (v.get("vod_remarks") or ""):
                    v["vod_remarks"] = ("%s·%s" % (nm, v.get("vod_remarks") or "")).strip("·")
                out.append(v)
        return {"list": out}


if __name__ == "__main__":
    s = Spider()
    s.init("")
    hc = s.homeContent(True)
    print("分类数：", len(hc["class"]))
    for c in hc["class"][:6]:
        print("  ", c["type_id"], c["type_name"])
    for tid in ("v_all", "v1", "p_new", "b_all", "b_59", "c_all", "c_tag_人妻"):
        c = s.categoryContent(tid, 1, False, {})
        print("\n%s -> %d 条 (pagecount %s)" % (tid, len(c["list"]), c.get("pagecount")))
        for v in c["list"][:2]:
            print("   ", v["vod_id"], v["vod_name"][:34], v["vod_remarks"], v["vod_pic"][:60])
    for tid in ("v_all", "p_new", "b_59", "c_all"):
        c = s.categoryContent(tid, 1, False, {})
        if not c["list"]:
            continue
        v = c["list"][0]
        d = s.detailContent([v["vod_id"]])
        dv = d["list"][0] if d["list"] else {}
        print("\n详情", tid, "|", dv.get("vod_name", "")[:30], "|", dv.get("vod_play_url", "")[:120])
        if dv:
            pid = dv["vod_play_url"].split("#")[0].split("$")[-1]
            p = s.playerContent("", pid, [])
            print("   播放:", p["parse"], str(p["url"])[:110])
    c = s.categoryContent("v_all", 2, False, {})
    print("\n视频第2页:", len(c["list"]), c["list"][0]["vod_name"][:30] if c["list"] else "-")
    r = s.searchContent("学生", False, "1")
    print("搜索:", len(r["list"]), r["list"][0]["vod_name"][:30] if r["list"] else "-")
