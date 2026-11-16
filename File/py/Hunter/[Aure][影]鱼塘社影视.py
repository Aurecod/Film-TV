# -*- coding: utf-8 -*-
# [鱼塘社影视  更新于:2026-11-15 06:20]
"""
鱼塘社影视 (tv.yutangshe.com) — Type3 Python Spider
协议: reference/app-contracts.md (影视 FongMi 5.8.7 + AVBox 双契约)
站点: MacCMS SSR 模板 (WGONE), 非 JS 渲染
线路: 每视频 1 源 (巨量), 播放直链 smart.m3u8, 需 Referer=jimaoys99.com
"""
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
from urllib.parse import quote, unquote, urljoin

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "鱼塘社影视"
HOSTS = ["https://tv.yutangshe.com"]
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 30
CACHE_TTL = 60
DEBUG = False
# 播放 CDN (jimaoys* .com) 防盗链: 需 Referer = jimaoys99.com (解析服务域)
PARSE_REFERER = "https://jimaoys99.com/"
# 分类 (站点 map.html 自身命名)
CLASSES = [
    ["20", "电影"], ["21", "电视剧"], ["22", "动漫"], ["23", "综艺"],
    ["24", "短剧"], ["25", "AI制作"],
]
# 子分类（片库类型）→ 主分类的类型筛选（2026-11-14 约定：只留主分类，子分类做筛选）
SUBS = {
    "20": [["26", "动作片"], ["27", "喜剧片"], ["28", "爱情片"], ["29", "科幻片"],
           ["30", "恐怖片"], ["31", "剧情片"], ["32", "悬疑片"], ["33", "惊悚片"],
           ["34", "犯罪片"], ["35", "奇幻片"], ["36", "冒险片"], ["37", "战争片"],
           ["38", "历史片"], ["39", "灾难片"], ["40", "纪录片"], ["41", "动画片"],
           ["42", "家庭片"], ["43", "音乐片"], ["44", "西部片"], ["45", "电视电影"]],
    "21": [["50", "内地剧"], ["51", "香港剧"], ["52", "台湾剧"], ["53", "韩剧"],
           ["54", "日剧"], ["55", "欧美剧"], ["56", "东南亚剧"], ["57", "纪录剧集"],
           ["58", "其他剧集"]],
    "22": [["59", "中国动漫"], ["60", "日本动漫"], ["61", "欧美动漫"], ["62", "韩国动漫"],
           ["63", "少儿动漫"], ["64", "动画电影"], ["65", "漫剧"], ["66", "其他动漫"]],
    "23": [["67", "大陆综艺"], ["68", "香港综艺"], ["69", "台湾综艺"], ["70", "韩国综艺"],
           ["71", "日本综艺"], ["72", "欧美综艺"], ["73", "演唱会"], ["74", "其他综艺"]],
    "24": [["75", "古装仙侠短剧"], ["76", "年代穿越短剧"], ["77", "脑洞悬疑短剧"],
           ["78", "现代都市短剧"], ["79", "女频恋爱短剧"], ["80", "反转爽剧"],
           ["81", "擦边短剧"], ["82", "其他短剧"], ["83", "AI漫剧"]],
}


class Spider(BaseSpider):

    def __init__(self):
        super().__init__()
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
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
        self.options = {}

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
        return {"msg": "不支持此操作"}

    # ---------- 首页 ----------
    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        result["list"] = [self._vod(x) for x in self._home_items()]
        return result

    def _filters(self, classes):
        filters = {}
        for tid, _ in CLASSES:
            subs = SUBS.get(tid, [])
            if not subs:
                continue
            filters[tid] = [{"key": "type", "name": "类型", "init": "all",
                             "value": [{"n": "全部", "v": "all"}] + [{"n": n, "v": t} for t, n in subs]}]
        return filters

    def homeVideoContent(self):
        return {"list": []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("actor/") or tid.startswith("director/") or tid.startswith("tag/"):
            name = unquote(tid.split("/", 1)[1])
            items = self._fetch_search(name)
            return {
                "list": [self._vod(x) for x in items],
                "page": pg,
                "pagecount": 1,
                "limit": len(items),
                "total": len(items),
            }
        t = extend.get("type")
        if not t or t == "all":
            t = tid
        items = self._fetch_list(t, pg, extend)
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pg if len(items) < PAGE_SIZE else 9999,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    # ---------- 详情 ----------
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
            for src in eps:
                lines = []
                for ep in src.get("eps") or []:
                    nm = self._safe_label(ep.get("name") or "播放")
                    u = ep.get("url") or ""
                    if u:
                        lines.append("%s$%s" % (nm, u))
                if lines:
                    play_from_parts.append(src.get("name") or "正片")
                    play_url_parts.append("#".join(lines))
            play_url = "$$$".join(play_url_parts)
            play_from = "$$$".join(play_from_parts) if play_from_parts else "正片"
        else:
            u = data.get("url") or ""
            play_url = "正片$%s" % u if u else ""
            play_from = data.get("source_name") or "正片"
        vod = {
            "vod_id": self._vod_id(vid),
            "vod_name": data.get("name") or vid,
            "vod_pic": data.get("pic") or "",
            "type_name": data.get("category") or "",
            "vod_year": str(data.get("year") or ""),
            "vod_area": data.get("area") or "",
            "vod_remarks": data.get("remarks") or "",
            "vod_director": "",
            "vod_actor": "",
            "vod_content": data.get("description") or "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg="1"):
        items = self._fetch_search(str(key or "").strip())
        return {
            "list": [self._vod(x) for x in items],
            "page": 1,
            "pagecount": 1,
            "limit": len(items) or 20,
            "total": len(items),
        }

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        url = self._fetch_play(str(id or ""))
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA, "Referer": PARSE_REFERER}),
        }

    # ---------- 直播 ----------
    def liveContent(self, url):
        return "[]"

    # ---------- proxy (双入口委托; 本站图片明文直连, 不实现) ----------
    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _do_proxy(self, params):
        return [404, "text/plain", ""]

    def _proxy_url(self, params):
        """生成 proxy URL（双环境）。本站图片明文直连不调用, 仅满足契约格式检查。"""
        net = getattr(self, "net", None)
        if net is not None and hasattr(self, "proxyUrl"):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
        return "proxy://do=py" + ("&" + qs if qs else "")

    # ---------- 业务实现 ----------
    def _classes(self):
        arr = [{"type_id": t, "type_name": n} for t, n in CLASSES]
        return arr

    def _home_items(self):
        html = self._get_html(self.host + "/")
        if not html:
            return []
        cards = self._parse_cards(html)
        # 去重 (首页 FOR YOU + 6 分类区可能重叠)
        seen = set()
        out = []
        for c in cards:
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            out.append(c)
        return out

    def _fetch_list(self, tid, pg, extend):
        if pg <= 1:
            url = self.host + "/vodtype/%s.html" % tid
        else:
            url = self.host + "/vodtype/%s-%s.html" % (tid, pg)
        html = self._get_html(url)
        if not html:
            return []
        return self._parse_cards(html)

    def _parse_cards(self, html):
        from lxml import etree
        if not html:
            return []
        try:
            tree = etree.HTML(html)
        except Exception:
            return []
        out = []
        for card in tree.xpath('//article[contains(@class,"media-card")]'):
            a = card.xpath('.//a[starts-with(@href,"/voddetail/")]')
            if not a:
                continue
            href = a[0].get("href", "")
            m = re.search(r"/voddetail/(\d+)\.html", href)
            if not m:
                continue
            vid = m.group(1)
            pic = ""
            img = card.xpath('.//img[contains(@class,"lazy")]')
            if img:
                pic = img[0].get("data-original") or img[0].get("data-src") or img[0].get("src") or ""
            name = ""
            t = card.xpath('.//h3//a')
            if t:
                name = "".join(t[0].itertext()).strip()
            remarks = ""
            r = card.xpath('.//span[contains(@class,"card-remark")]')
            if r:
                remarks = "".join(r[0].itertext()).strip()
            year = ""
            tname = ""
            sp = card.xpath('.//div[contains(@class,"card-copy")]//p//span')
            if sp:
                year = "".join(sp[0].itertext()).strip()
            if len(sp) >= 2:
                tname = "".join(sp[1].itertext()).strip()
            out.append({
                "id": vid, "name": name, "pic": pic, "remarks": remarks,
                "year": year, "type_name": tname,
            })
        return out

    def _fetch_detail(self, vid):
        url = self.host + "/voddetail/%s.html" % vid
        html = self._get_html(url)
        if not html:
            return None
        from lxml import etree
        try:
            tree = etree.HTML(html)
        except Exception:
            return None
        name = vid
        h1 = tree.xpath('//h1')
        if h1:
            name = "".join(h1[0].itertext()).strip()
        genre = ""
        eb = tree.xpath('//p[contains(@class,"eyebrow")]')
        if eb:
            sp = eb[0].xpath('./span')
            full = "".join(eb[0].itertext()).strip()
            if sp:
                pre = "".join(sp[0].itertext()).strip()
                genre = full.replace(pre, "", 1).strip()
            else:
                genre = full
        year = area = lang = remarks = ""
        meta = tree.xpath('//div[contains(@class,"detail-meta")]//span[contains(@class,"detail-meta-tag")]')
        for m in meta:
            t = "".join(m.itertext()).strip()
            cls = m.get("class") or ""
            if "detail-status" in cls:
                remarks = t
            elif re.match(r"^\d{4}$", t) and not year:
                year = t
            elif not area:
                area = t
            elif not lang:
                lang = t
        desc = ""
        blurb = tree.xpath('//div[@data-detail-blurb-content]')
        if not blurb:
            blurb = tree.xpath('//div[contains(@class,"detail-blurb")]')
        if blurb:
            desc = "".join(blurb[0].itertext()).strip()
        # 播放线路 + 剧集 (按 source 分组; data-source-tab / data-source-panel 配对)
        sources = []
        tabs = tree.xpath('//button[contains(@class,"source-tab")]')
        panels = tree.xpath('//div[contains(@class,"source-panel")][@data-source-panel]')
        panel_map = {}
        for p in panels:
            pid = p.get("data-source-panel")
            if pid:
                panel_map[pid] = p
        for tab in tabs:
            tid = tab.get("data-source-tab") or ""
            src_name = "".join(tab.xpath('./text()')).strip() or "正片"
            panel = panel_map.get(tid)
            eps = []
            if panel is not None:
                seen = set()
                for a in panel.xpath('.//a[starts-with(@href,"/vodplay/")]'):
                    href = a.get("href", "")
                    if href in seen:
                        continue
                    seen.add(href)
                    ep_name = "播放"
                    sp = a.xpath('./span')
                    if sp:
                        ep_name = "".join(sp[0].itertext()).strip() or "播放"
                    elif not a.xpath('.//small'):
                        ep_name = "".join(a.itertext()).strip() or "播放"
                    eps.append({"name": ep_name, "url": href})
            if eps:
                sources.append({"name": src_name, "eps": eps})
        # 无 source-tab 时回退: 立即播放按钮 / episode-grid
        if not sources:
            ep_links = tree.xpath('//div[@data-episode-grid]//a[starts-with(@href,"/vodplay/")]')
            if not ep_links:
                ep_links = tree.xpath('//a[starts-with(@href,"/vodplay/")]')
            eps = []
            seen = set()
            for a in ep_links:
                href = a.get("href", "")
                if href in seen:
                    continue
                seen.add(href)
                ep_name = "播放"
                sp = a.xpath('./span')
                if sp:
                    ep_name = "".join(sp[0].itertext()).strip() or "播放"
                elif not a.xpath('.//small'):
                    ep_name = "".join(a.itertext()).strip() or "播放"
                eps.append({"name": ep_name, "url": href})
            if eps:
                sources.append({"name": "正片", "eps": eps})
        pic = ""
        og = tree.xpath('//meta[@property="og:image"]')
        if og:
            pic = og[0].get("content") or ""
        if not pic:
            img = tree.xpath('//figure[contains(@class,"detail-poster")]//img')
            if img:
                pic = img[0].get("data-original") or img[0].get("src") or img[0].get("data-src") or ""
        # 标签可点击 (genre 逗号分隔) -> 搜索
        content = desc
        tags = [g.strip() for g in genre.split(",") if g.strip()]
        if tags:
            clickable = "、".join(self._clickable("tag", g) for g in tags)
            content = (clickable + "\n" + desc).strip()
        return {
            "name": name, "pic": pic, "category": "", "year": year,
            "area": area, "lang": lang, "remarks": remarks,
            "description": content, "episodes": sources, "source_name": "",
        }

    def _fetch_search(self, keyword):
        if not keyword:
            return []
        url = self.host + "/index.php/ajax/suggest?mid=1&wd=%s&limit=200" % quote(keyword)
        data = self._get_json(url)
        if not data:
            return []
        out = []
        for it in (data.get("list") or []):
            out.append({
                "id": it.get("id"), "name": it.get("name"), "pic": it.get("pic"),
                "remarks": "", "year": "",
            })
        return out

    def _fetch_play(self, play_id):
        if not play_id:
            return ""
        if play_id.startswith("http"):
            url = play_id
        else:
            url = self._fix_url(play_id)
        html = self._get_html(url)
        if not html:
            return ""
        m = re.search(r'_wgDecode\("([A-Za-z0-9+/=]+)"\)', html)
        if m:
            try:
                decoded = base64.b64decode(m.group(1)).decode("utf-8")
                if decoded.startswith("http"):
                    return decoded
            except Exception:
                pass
        return self._extract_m3u8(html)

    # ---------- 工具 ----------
    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or item.get("vod_id") or "")
        return {
            "vod_id": self._vod_id(vid),
            "vod_name": item.get("name") or item.get("title") or vid,
            "vod_pic": item.get("pic") or item.get("cover") or item.get("vod_pic") or "",
            "vod_remarks": item.get("remarks") or item.get("duration") or "",
            "vod_year": str(item.get("year") or ""),
            "type_name": item.get("type_name") or "",
        }

    def _vod_id(self, site_id):
        return str(site_id)

    def _safe_label(self, text):
        return str(text or "").replace("$", "＄").replace("#", "＃").strip()

    def _clickable(self, kind, name):
        if not name:
            return ""
        ident = "%s/%s" % (kind, quote(name, safe=""))
        payload = json.dumps(
            {"id": ident, "name": name, "type_flag": "0"},
            ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _string_map(self, value):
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

    def _fix_url(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/") and self.host:
            return self.host.rstrip("/") + u
        return u

    def _resp_dict(self, resp):
        if isinstance(resp, dict):
            return resp
        if isinstance(resp, str):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        if isinstance(resp, (bytes, bytearray)):
            return {"code": 200, "content": resp, "headers": {}, "error": None}
        return {"code": 0, "content": "", "headers": {}, "error": str(resp)}

    def _req(self, url, **kw):
        net = getattr(self, "net", None)
        if net is not None:
            try:
                opts = {"timeout": kw.get("timeout", 15000)}
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect"):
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
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"),
                        "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _get_html(self, url, **kw):
        resp = self._req(url, **kw)
        if resp.get("error"):
            return None
        code = resp.get("code") or 0
        if not 200 <= code < 300:
            return None
        return resp.get("content", "")

    def _get_json(self, url, **kw):
        try:
            text = self._get_html(url, **kw)
            return json.loads(text) if text else {}
        except Exception:
            return {}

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
