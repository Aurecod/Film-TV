# -*- coding: utf-8 -*-
# [Javtiful¹⁸  更新于:2026-11-12 08:55]
import json
import re
import time
import threading
import gzip
import zlib
import urllib.request
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def proxy(self, params):
            return [404, "text/plain", ""]
        def localProxy(self, params):
            return [404, "text/plain", ""]

NAME = "Javtiful"
HOSTS = ["https://javtiful.com"]
PREFIX = "/zh"
UA = "Mozilla/5.0 (Linux; Android 13; Pixel) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
PAGE_SIZE = 24
CACHE_TTL = 30
DEBUG = False

CATS = [
    ("popular_week", "本周热门"),
    ("most_viewed", "最多观看"),
    ("most_liked", "最多点赞"),
    ("videos", "视频"),
    ("censored", "有码"),
    ("uncensored", "无码"),
    ("reducing-mosaic", "减码"),
    ("shorts", "Shorts・ショート動画"),
    ("folder/category/_", "\U0001F5C2\ufe0f 分类"),
    ("folder/channel/_", "\U0001F3AC 频道"),
    ("folder/actress/_", "\U0001F483 女优"),
]

SORT_VALUES = [
    ("", "最新"),
    ("added_today", "今日新增"),
    ("added_week", "本周新增"),
    ("added_month", "本月新增"),
    ("popular", "热门"),
    ("popular_today", "今日热门"),
    ("popular_week", "本周热门"),
    ("popular_month", "本月热门"),
    ("most_viewed", "最多观看"),
    ("most_liked", "最多点赞"),
]

VIDEO_TYPE_VALUES = [
    ("", "全部"),
    ("censored", "有码"),
    ("uncensored", "无码"),
    ("reducing_mosaic", "减码"),
]


class Spider(BaseSpider):

    def __init__(self):
        self.hosts = list(HOSTS)
        self.host = self.hosts[0]
        self.name = NAME
        self._cache = {}
        self._cache_time = {}
        self._lock = threading.Lock()
        self.options = {}
        self._seen = set()
        self._shorts_cache = {}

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
        self._seen.clear()
        self._shorts_cache.clear()

    def getDependence(self):
        return []

    def destroy(self):
        with self._lock:
            self._cache.clear()
            self._cache_time.clear()
            self._seen.clear()
            self._shorts_cache.clear()
        self.options = {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(\?|$)", str(url)))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "不支持此操作"}

    def homeContent(self, filter):
        classes = self._classes()
        result = {"class": classes}
        if filter:
            result["filters"] = self._filters(classes)
        items, _ = self._fetch_list("videos", 1, {})
        result["list"] = [self._vod(x) for x in items]
        return result

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._int(pg, 1)
        extend = extend or {}
        if tid.startswith("actor/"):
            slug = unquote(tid.split("/", 1)[1])
            items, pagecount = self._fetch_folder("actress", slug, pg, extend)
            return self._page_items(items, pg, pagecount)
        if tid.startswith("tag/"):
            name = unquote(tid.replace("tag/", "", 1))
            items, pagecount = self._fetch_search(name, pg)
            return self._page_items(items, pg, pagecount)
        if tid.startswith("folder/"):
            parts = tid.split("/", 2)
            if len(parts) == 3:
                f_type, f_val = parts[1], unquote(parts[2])
                if not f_val or f_val == "_":
                    items, pagecount = self._fetch_folder_entries(f_type, pg)
                    return {
                        "list": items,
                        "page": pg,
                        "pagecount": pagecount,
                        "limit": PAGE_SIZE,
                        "total": 999999,
                    }
                else:
                    items, pagecount = self._fetch_folder(f_type, f_val, pg, extend)
                    return self._page_items(items, pg, pagecount)
        if tid == "shorts":
            items, pagecount = self._fetch_shorts_list(pg)
            vods = []
            for it in items:
                media = it.get("media") or ""
                name = it.get("name") or str(it.get("id") or "") or "Shorts"
                pic = it.get("pic") or ""
                vods.append({
                    "vod_id": "shorts:%s" % str(it.get("id") or ""),
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": it.get("remarks") or "",
                    "vod_play_from": "正片",
                    "vod_play_url": "正片$%s" % media if media else "",
                })
            return {
                "list": vods,
                "page": pg,
                "pagecount": pagecount,
                "limit": PAGE_SIZE,
                "total": len(vods),
            }
        items, pagecount = self._fetch_list(tid, pg, extend)
        return self._page_items(items, pg, pagecount)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(str(video_id)) for video_id in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for response in responses for item in (response.get("list") or [])]
        return merged

    def searchContent(self, key, quick, pg="1"):
        pg = self._int(pg, 1)
        items, pagecount = self._fetch_search(str(key or "").strip(), pg)
        return self._page_items(items, pg, pagecount)

    def playerContent(self, flag, id, vipFlags):
        play_id = str(id or "").strip()
        # Shorts 等：vod_play_url 直接嵌了完整 m3u8/直链地址，播放器把它作为 id 传入
        if play_id.startswith("http://") or play_id.startswith("https://"):
            return {
                "parse": 0,
                "jx": 0,
                "url": play_id,
                "header": self._string_map({"User-Agent": UA, "Referer": self.host + PREFIX + "/shorts/"}),
            }
        if play_id.startswith("shorts:"):
            uid = play_id.split(":", 1)[1]
            item = self._shorts_cache.get(uid)
            url = (item.get("media") if item else "") or ""
            if not url:
                items, _ = self._fetch_shorts_list(1, dedup=False)
                for x in items:
                    if str(x.get("id") or "") == uid:
                        url = x.get("media") or ""
                        break
            if not url:
                return {"parse": 0, "msg": "无法获取播放地址"}
            return {
                "parse": 0,
                "jx": 0,
                "url": url,
                "header": self._string_map({"User-Agent": UA, "Referer": self.host + PREFIX + "/shorts/"}),
            }
        vid = self._extract_id(play_id)
        url = self._fetch_play(vid)
        if not url:
            return {"parse": 0, "msg": "无法获取播放地址"}
        return {
            "parse": 0,
            "jx": 0,
            "url": url,
            "header": self._string_map({"User-Agent": UA, "Referer": self.host + PREFIX + "/"}),
        }

    def liveContent(self, url):
        return "[]"

    def _classes(self):
        hit = self._get_cache("__cls")
        if hit is not None:
            return hit
        arr = [{"type_id": tid, "type_name": nm} for tid, nm in CATS]
        self._set_cache("__cls", arr)
        return arr

    def _filters(self, classes):
        sort_filter = {
            "key": "sort", "name": "排序", "init": "",
            "value": [{"n": n, "v": v} for v, n in SORT_VALUES],
        }
        vt_filter = {
            "key": "video_type", "name": "类型", "init": "",
            "value": [{"n": n, "v": v} for v, n in VIDEO_TYPE_VALUES],
        }
        result = {}
        for c in classes:
            tid = c["type_id"]
            if tid == "folder/category/_":
                result[tid] = [sort_filter, vt_filter]
            elif tid == "shorts":
                result[tid] = []
            elif tid.startswith("folder/"):
                result[tid] = []
            else:
                result[tid] = [sort_filter]
        return result

    def _page_items(self, items, pg, pagecount=None):
        if pagecount is None:
            pagecount = pg if len(items) < PAGE_SIZE else 9999
        return {
            "list": [self._vod(x) for x in items],
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
        }

    def _vod(self, item):
        item = item or {}
        vid = str(item.get("id") or "")
        return {
            "vod_id": vid,
            "vod_name": item.get("name") or vid,
            "vod_pic": self._fix_url(item.get("pic") or ""),
            "vod_remarks": item.get("remarks") or "",
        }

    def _folder_vod(self, type_, value, name, count=None, pic=""):
        return {
            "vod_id": "folder/%s/%s" % (type_, quote(value, safe="")),
            "vod_name": str(name or value or ""),
            "vod_pic": self._fix_url(pic),
            "vod_remarks": ("%s部" % count) if count else "",
            "vod_tag": "folder",
        }

    def _extract_id(self, vid):
        m = re.search(r"(\d+)", str(vid or ""))
        return m.group(1) if m else str(vid or "")

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        blocks = re.split(r'<article class="video-card', html)
        for blk in blocks[1:]:
            m = re.search(r'href="' + re.escape(PREFIX) + r'/?(?:video/)?(\d+)[^"]*"', blk)
            if not m:
                continue
            vid = m.group(1)
            pic = ""
            pm = re.search(r'data-front-lazy-src="([^"]+)"', blk)
            if pm:
                pic = pm.group(1)
            else:
                pm = re.search(r'<img[^>]+src="([^"]+)"', blk)
                if pm and "placeholder" not in pm.group(1):
                    pic = pm.group(1)
            name = ""
            tm = re.search(r'class="video-card__title"\s+title="([^"]*)"', blk)
            if tm:
                name = tm.group(1)
            else:
                tm = re.search(r'class="video-card__title"[^>]*>(.*?)</a>', blk, re.S)
                if tm:
                    name = re.sub(r"<[^>]+>", "", tm.group(1)).strip()
            type_badge = ""
            tm = re.search(r'class="video-card__type">([^<]*)<', blk)
            if tm:
                type_badge = tm.group(1).strip()
            details = ""
            dm = re.search(r'class="video-card__details">(.*?)</span>', blk, re.S)
            if dm:
                details = re.sub(r"<[^>]+>", " ", dm.group(1))
                details = re.sub(r"\s+", " ", details).strip()
            remarks = details or type_badge
            if type_badge and details:
                remarks = "%s \u00b7 %s" % (type_badge, details)
            items.append({
                "id": vid,
                "name": name or vid,
                "pic": self._fix_url(pic),
                "remarks": remarks,
            })
        return items

    def _fetch_list(self, tid, pg, extend):
        extend = extend or {}
        if tid in ("popular_week", "most_viewed", "most_liked", "videos"):
            path = PREFIX + "/videos"
        else:
            path = {
                "censored": PREFIX + "/censored",
                "uncensored": PREFIX + "/uncensored",
                "reducing-mosaic": PREFIX + "/reducing-mosaic",
            }.get(tid)
        if not path:
            return [], pg
        url = self.host + path
        params = []
        if pg > 1:
            params.append("page=%d" % pg)
        if tid == "popular_week":
            params.append("sort=popular_week")
        elif tid == "most_viewed":
            params.append("sort=most_viewed")
        elif tid == "most_liked":
            params.append("sort=most_liked")
        else:
            sort = extend.get("sort")
            if sort:
                params.append("sort=" + quote(str(sort), safe=""))
        if params:
            url += "?" + "&".join(params)
        html = self._get_html(url, headers={"Referer": self.host + PREFIX + "/"})
        items = self._parse_cards(html)
        return items, self._pagecount(html, pg, len(items))

    def _fetch_folder(self, type_, value, pg, extend):
        extend = extend or {}
        if type_ == "category":
            url = "%s%s/category/%s" % (self.host, PREFIX, quote(value, safe=""))
        elif type_ == "actress":
            url = "%s%s/actress/%s" % (self.host, PREFIX, quote(value, safe=""))
        elif type_ == "channel":
            url = "%s%s/channel/%s" % (self.host, PREFIX, quote(value, safe=""))
        else:
            return [], pg
        params = []
        if pg > 1:
            params.append("page=%d" % pg)
        sort = extend.get("sort")
        if sort:
            params.append("sort=" + quote(str(sort), safe=""))
        vt = extend.get("video_type")
        if vt:
            params.append("video_type=" + quote(str(vt), safe=""))
        if params:
            url += "?" + "&".join(params)
        html = self._get_html(url, headers={"Referer": self.host + PREFIX + "/"})
        items = self._parse_cards(html)
        return items, self._pagecount(html, pg, len(items))

    def _fetch_search(self, keyword, pg):
        if not keyword:
            return [], pg
        url = "%s%s/search" % (self.host, PREFIX)
        params = []
        if pg > 1:
            params.append("page=%d" % pg)
        params.append("q=" + quote(keyword, safe=""))
        url += "?" + "&".join(params)
        html = self._get_html(url, headers={"Referer": self.host + PREFIX + "/"})
        items = self._parse_cards(html)
        return items, self._pagecount(html, pg, len(items))

    def _fetch_shorts_list(self, pg=1, dedup=True):
        """从 Shorts API 获取短视频列表，返回 (items, pagecount)。dedup=True 时跨页去重。"""
        url = "%s%s/shorts/feed" % (self.host, PREFIX)
        params = []
        if pg and pg > 1:
            params.append("page=%d" % pg)
        if params:
            url += "?" + "&".join(params)
        headers = {
            "User-Agent": UA,
            "Accept": "application/json",
            "X-Shorts-Navigation": "1",
            "Referer": self.host + PREFIX + "/shorts/",
        }
        resp = self._req(url, headers=headers, timeout=15000)
        resp = self._resp_dict(resp)
        if resp.get("error") or not (200 <= (resp.get("code") or 0) < 300):
            return [], pg
        try:
            data = json.loads(resp.get("content", "") or "{}")
        except Exception:
            return [], pg
        if not data.get("success"):
            return [], pg
        items = []
        for it in data.get("items") or []:
            uid = str(it.get("uid") or "")
            if not uid:
                continue
            name = it.get("caption") or uid
            poster = it.get("poster") or ""
            actress = it.get("actress") or {}
            actress_name = actress.get("name") or ""
            likes = it.get("likes") or 0
            remarks = actress_name or ""
            if likes:
                remarks = ("%s · %d 赞" % (remarks, likes)) if remarks else ("%d 赞" % likes)
            item = {
                "id": uid,
                "name": name,
                "pic": self._fix_url(poster) if poster else "",
                "media": it.get("media") or "",
                "remarks": remarks,
            }
            self._shorts_cache[uid] = item
            if dedup:
                if uid in self._seen:
                    continue
                self._seen.add(uid)
            items.append(item)
        has_more = len(items) >= 8
        pagecount = 9999 if has_more else pg
        return items, pagecount

    def _fetch_folder_entries(self, type_, pg):
        page_map = {
            "category": PREFIX + "/categories",
            "actress": PREFIX + "/actresses",
            "channel": PREFIX + "/channels",
        }
        base = page_map.get(type_)
        if not base:
            return [], pg
        url = self.host + base
        if pg > 1:
            url += "?page=%d" % pg
        html = self._get_html(url, headers={"Referer": self.host + PREFIX + "/"})
        items = []
        if not html:
            return items, pg
        if type_ == "category":
            blocks = re.split(r'<a class="category-card"', html)
            for blk in blocks[1:]:
                m = re.search(r'href="' + re.escape(PREFIX) + r'/category/([^"]+)"', blk)
                if not m:
                    continue
                slug = unquote(m.group(1))
                name = ""
                nm = re.search(r'class="category-card__name">([^<]*)<', blk)
                if nm:
                    name = nm.group(1).strip()
                if not name:
                    nm = re.search(r'alt="([^"]*)"', blk)
                    if nm:
                        name = nm.group(1).strip()
                count = ""
                cm = re.search(r'class="category-card__count">([\d,]+)', blk)
                if cm:
                    count = cm.group(1).replace(",", "")
                pic = ""
                pm = re.search(r'<img[^>]+class="category-card__cover"[^>]+src="([^"]+)"', blk)
                if not pm:
                    pm = re.search(r'<img[^>]+src="([^"]+)"', blk)
                if pm:
                    pic = self._fix_url(pm.group(1))
                items.append(self._folder_vod("category", slug, name, count, pic))
        else:
            native = self._native_actress_names(type_, pg)
            blocks = re.split(r'<article class="directory-card', html)
            for blk in blocks[1:]:
                m = re.search(r'href="' + re.escape(PREFIX) + r'/(?:actress|channel)/([^"]+)"', blk)
                if not m:
                    continue
                slug = unquote(m.group(1))
                name = ""
                nm = re.search(r'class="directory-card__name">([^<]*)<', blk)
                if nm:
                    name = nm.group(1).strip()
                if type_ == "actress" and native:
                    key = ""
                    km = re.search(r'data-favorite-key="([^"]+)"', blk)
                    if km:
                        key = km.group(1)
                    if key and key in native:
                        name = native[key]
                count = ""
                cm = re.search(r'class="directory-card__count">([\d,]+)', blk)
                if cm:
                    count = cm.group(1).replace(",", "")
                pic = ""
                pm = re.search(r'<img[^>]+src="([^"]+)"', blk)
                if pm:
                    pic = self._fix_url(pm.group(1))
                items.append(self._folder_vod(type_, slug, name, count, pic))
        return items, self._pagecount(html, pg, len(items))

    def _native_actress_names(self, type_, pg):
        if type_ != "actress":
            return {}
        ck = "native_actress_%d" % pg
        hit = self._get_cache(ck)
        if hit is not None:
            return hit
        url = "%s/ja/actresses" % self.host
        if pg > 1:
            url += "?page=%d" % pg
        html = self._get_html(url, headers={"Referer": self.host + "/ja/"})
        mapping = {}
        if html:
            blocks = re.split(r'<article class="directory-card', html)
            for blk in blocks[1:]:
                km = re.search(r'data-favorite-key="([^"]+)"', blk)
                nm = re.search(r'class="directory-card__name">([^<]*)<', blk)
                if km and nm and nm.group(1).strip():
                    mapping[km.group(1)] = nm.group(1).strip()
        self._set_cache(ck, mapping)
        return mapping

    def _detail(self, vid):
        vid = str(vid)
        if vid.startswith("shorts:"):
            return self._detail_shorts(vid)
        vid = self._extract_id(vid)
        if not vid:
            return {"list": [], "msg": "未找到此影片"}
        html = self._detail_html(vid)
        if not html:
            return {"list": [], "msg": "未找到此影片"}
        name = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        if m:
            name = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        pic = ""
        m = re.search(r'<video[^>]+poster="([^"]+)"', html)
        if m:
            pic = m.group(1)
        else:
            m = re.search(r'property="og:video:image"\s+content="([^"]+)"', html)
            if m:
                pic = m.group(1)
            else:
                m = re.search(r'property="og:image"\s+content="([^"]+)"', html)
                if m:
                    pic = m.group(1)
        actors = []
        for m in re.finditer(
                r'<a[^>]+href="' + re.escape(PREFIX) + r'/actress/([^"]+)"[^>]*class="watch-actor-card"[^>]*>\s*<img[^>]*alt="([^"]*)"[^>]*>\s*<span>([^<]*)</span>',
                html, re.S):
            nm = m.group(3).strip() or m.group(2).strip()
            if nm:
                actors.append((m.group(1), nm))
        native = self._detail_native_actors(vid)
        if native:
            actors = [(sl, native.get(sl, nm)) for sl, nm in actors]
        tags = []
        categories = []
        for m in re.finditer(
                r'<a[^>]+href="([^"]+)"[^>]*class="watch-link-chip[^"]*"[^>]*>([^<]*)</a>', html):
            href = m.group(1)
            txt = m.group(2).strip()
            if not txt:
                continue
            if href.startswith(PREFIX + "/search?q="):
                tags.append(txt)
            elif href.startswith(PREFIX + "/category/"):
                categories.append(txt)
        channel = ""
        m = re.search(r'<a[^>]+href="' + re.escape(PREFIX) + r'/channel/([^"]+)"[^>]*class="watch-inline-link"[^>]*>([^<]*)</a>', html)
        if m:
            channel = m.group(2).strip()
        video_type = ""
        m = re.search(r'<strong>Video Type</strong>\s*<a[^>]*class="watch-inline-link"[^>]*>([^<]*)</a>', html)
        if m:
            video_type = m.group(1).strip()
        duration = ""
        m = re.search(r'"duration":"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"', html)
        if m:
            h = int(m.group(1) or "0")
            mi = int(m.group(2) or "0")
            s = int(m.group(3) or "0")
            if h > 0:
                duration = "%02d:%02d:%02d" % (h, mi, s)
            else:
                duration = "%02d:%02d" % (mi, s)
        year = ""
        m = re.search(r'<time[^>]+datetime="(\d{4})', html)
        if m:
            year = m.group(1)
        remarks = video_type
        if duration:
            remarks = ("%s \u00b7 %s" % (video_type, duration)) if video_type else duration
        lines = []
        if actors:
            lines.append("女优：" + "、".join(nm for _sl, nm in actors))
        if tags:
            lines.append("标签：" + " ".join(tags))
        if categories:
            lines.append("分类：" + "、".join(categories))
        if channel:
            lines.append("频道：" + channel)
        if video_type:
            lines.append("类型：" + video_type)
        if duration:
            lines.append("时长：" + duration)
        if year:
            lines.append("发行：" + year)
        content = "\n".join(lines)
        vod = {
            "vod_id": vid,
            "vod_name": name or vid,
            "vod_pic": self._fix_url(pic),
            "type_name": (categories[0] if categories else "") or "",
            "vod_year": year or "",
            "vod_area": "",
            "vod_remarks": remarks or "",
            "vod_director": "",
            "vod_actor": "、".join(self._clickable_actor(sl, nm) for sl, nm in actors),
            "vod_content": content,
            "vod_play_from": "正片",
            "vod_play_url": "正片$" + vid,
        }
        return {"list": [vod]}

    def _detail_shorts(self, play_id):
        """Shorts 详情：优先从缓存查找，找不到再拉 feed 匹配。"""
        uid = play_id.split(":", 1)[1] if ":" in play_id else play_id
        it = self._shorts_cache.get(uid)
        if not it:
            items, _ = self._fetch_shorts_list(1, dedup=False)
            for x in items:
                if str(x.get("id") or "") == uid:
                    it = x
                    break
        if not it:
            return {"list": [], "msg": "未找到此影片"}
        media = it.get("media") or ""
        return {
            "list": [{
                "vod_id": play_id,
                "vod_name": it.get("name") or "",
                "vod_pic": it.get("pic") or "",
                "type_name": "",
                "vod_year": "",
                "vod_area": "",
                "vod_remarks": it.get("remarks") or "",
                "vod_director": "",
                "vod_actor": "",
                "vod_content": it.get("name") or "",
                "vod_play_from": "正片",
                "vod_play_url": "正片$%s" % media if media else "",
            }]
        }

    def _clickable_actor(self, slug, name):
        if not name:
            return ""
        ident = "actor/" + quote(slug, safe="")
        payload = json.dumps({"id": ident, "name": name, "type_flag": "0"}, ensure_ascii=False, separators=(",", ":"))
        return "[a=cr:%s/]%s[/a]" % (payload, name)

    def _detail_native_actors(self, vid):
        ck = "native_detail_%s" % vid
        hit = self._get_cache(ck)
        if hit is not None:
            return hit
        url = "%s/ja/video/%s" % (self.host, vid)
        html = self._get_html(url, headers={"Referer": self.host + "/ja/"})
        mapping = {}
        if html:
            for m in re.finditer(
                    r'<a[^>]+href="/ja/actress/([^"]+)"[^>]*class="watch-actor-card"[^>]*>\s*<img[^>]*alt="([^"]*)"[^>]*>\s*<span>([^<]*)</span>',
                    html, re.S):
                nm = m.group(3).strip() or m.group(2).strip()
                if nm:
                    mapping[m.group(1)] = nm
        self._set_cache(ck, mapping)
        return mapping

    def _detail_html(self, vid):
        """获取详情页 HTML，自动跟随 301/302 重定向（站点详情页须带 slug，不带会 301）。"""
        if not vid:
            return ""
        start_url = "%s%s/video/%s" % (self.host, PREFIX, vid)
        html = self._get_html(start_url, headers={"Referer": self.host + PREFIX + "/"})
        if html:
            return html
        # _get_html 对非 2xx 直接放弃；手动跟随一次重定向
        try:
            resp = self._req(start_url, headers={"Referer": self.host + PREFIX + "/"})
            if isinstance(resp, dict) and not resp.get("error"):
                code = resp.get("code") or 0
                if code in (301, 302, 303, 307, 308):
                    loc = ""
                    for k, v in (resp.get("headers") or {}).items():
                        if k.lower() == "location":
                            loc = v
                            break
                    if loc:
                        if loc.startswith("/"):
                            loc = self.host.rstrip("/") + loc
                        elif loc.startswith("//"):
                            loc = "https:" + loc
                        html = self._get_html(loc, headers={"Referer": start_url})
                        if html:
                            return html
        except Exception:
            pass
        return ""

    def _extract_direct_src(self, html):
        """从页面中提取直连视频地址（<source src>/<video src>），用于无 ticket 的 AI 预览等页面。"""
        if not html:
            return ""
        for pat in (
            r'<source[^>]+src="([^"]+\.m3u8[^"]*)"',
            r'<source[^>]+src="([^"]+\.mp4[^"]*)"',
            r'<video[^>]+src="([^"]+\.m3u8[^"]*)"',
            r'<video[^>]+src="([^"]+\.mp4[^"]*)"',
        ):
            m = re.search(pat, html)
            if m:
                src = m.group(1).strip()
                if src.startswith("//"):
                    src = "https:" + src
                elif src.startswith("/"):
                    src = self.host.rstrip("/") + src
                if src:
                    return src
        return ""

    def _fetch_play(self, vid):
        if not vid:
            return ""
        html = self._detail_html(vid)
        ticket = ""
        if html:
            m = re.search(r'"ticket":"([^"]+)"', html)
            if m:
                ticket = m.group(1)
        if not ticket:
            # AI 等页面无 ticket，直接内嵌 <video>/<source> 直链（preview.mp4）
            return self._extract_direct_src(html)
        detail_url = "%s%s/video/%s" % (self.host, PREFIX, vid)
        endpoint = detail_url + "/playback"
        headers = {
            "User-Agent": UA,
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": detail_url,
        }
        obj = None
        for attempt in range(3):
            resp = self._req(endpoint, method="POST", postType="form", data={"ticket": ticket}, headers=headers, timeout=20000)
            resp = self._resp_dict(resp)
            if resp.get("error"):
                continue
            code = resp.get("code") or 0
            if not 200 <= code < 300:
                continue
            try:
                obj = json.loads(resp.get("content", "") or "{}")
                break
            except Exception:
                continue
        if not obj:
            return ""
        sources = obj.get("sources") or []
        for s in sources:
            src = s.get("src") or ""
            if not src:
                continue
            if src.startswith("//"):
                src = "https:" + src
            if src.startswith("/"):
                src = self.host + src
            if src.startswith("http"):
                # 返回 playback token URL，让播放器自行处理 javtiful 的 302 重定向到 R2 CDN，
                # 避免源码层面解析重定向可能导致的问题
                return src
        return ""

    def _pagecount(self, html, pg, count=None):
        if not html:
            return pg
        m = re.search(r"共\s*(\d+)\s*页", html)
        if m:
            return max(pg, int(m.group(1)))
        maxp = pg
        for m in re.finditer(r'class="pagination__link[^"]*"[^>]*href="[^"]*page=(\d+)"', html):
            p = int(m.group(1))
            if p > maxp:
                maxp = p
        if maxp > pg:
            if "pagination__ellipsis" in html:
                return maxp
            return 9999
        return pg

    def _safe_label(self, text):
        return str(text or "").replace("$", "\uff04").replace("#", "\uff03").strip()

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

    def _fix_url(self, u):
        if not u:
            return ""
        u = u.strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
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
                for k in ("params", "headers", "method", "postType", "data", "body", "buffer", "redirect", "cookie"):
                    if k in kw and kw[k] is not None:
                        opts[k] = kw[k]
                resp = net.req(url, opts)
                return resp or {}
            except Exception:
                return {}
        return self._req_urllib(url, **kw)

    def _req_urllib(self, url, **kw):
        try:
            timeout = (kw.get("timeout") or 15000) / 1000.0
            data = None
            method = (kw.get("method") or "GET").upper()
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
                return {"code": resp.getcode() or 0, "content": raw.decode("utf-8", "replace"), "headers": dict(resp.headers), "error": None}
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}

    def _get_html(self, url, **kw):
        for attempt in range(3):
            resp = self._req(url, **kw)
            if not resp:
                continue
            if resp.get("error"):
                continue
            code = resp.get("code") or 0
            if not 200 <= code < 300:
                continue
            content = resp.get("content", "")
            if not content and attempt < 2:
                continue
            return content
        return None

    def _get_cache(self, key):
        with self._lock:
            hit = self._cache.get(key)
            if hit and time.time() - self._cache_time.get(key, 0) < CACHE_TTL:
                return hit
        return None

    def _set_cache(self, key, val):
        with self._lock:
            self._cache[key] = val
            self._cache_time[key] = time.time()
