# -*- coding: utf-8 -*-
# [fcjav¹⁸  更新于:2026-10-31 13:23]
import sys
import re
import json
import base64
from urllib.parse import quote, urljoin, unquote, urlencode, urlparse, parse_qs

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def homeContent(self, filter):
                return {"class": []}
        def homeVideoContent(self):
                return {"list": []}
        def categoryContent(self, tid, pg, filter, extend):
                return {"list": []}
        def detailContent(self, ids):
                return {"list": []}
        def searchContent(self, key, quick, pg="1"):
                return {"list": []}
        def playerContent(self, flag, id, vipFlags):
                return {}
        def liveContent(self, url):
                return ""
        def proxy(self, params):
                return [404, "text/plain", ""]
        def localProxy(self, params):
                return [404, "text/plain", ""]
        def isVideoFormat(self, url):
                return False
        def manualVideoCheck(self):
                return False
        def action(self, action):
                return {}
        def getDependence(self):
                return []

class _NetResp(object):
    def __init__(self, resp_dict, url):
        self._d = resp_dict or {}
        self.url = url
        self.status_code = int(self._d.get("code") or 0)
        self._content = self._d.get("content", "")
        self.headers = self._d.get("headers") or {}
        self.encoding = None
        self.apparent_encoding = "utf-8"
        self.text = self._content if isinstance(self._content, str) else ""
        if not self.text and isinstance(self._content, (bytes, bytearray)):
            self.text = bytes(self._content).decode("utf-8", "ignore")
    @property
    def content(self):
        return self._content if isinstance(self._content, (bytes, bytearray)) else self.text.encode("utf-8", "ignore")
    def json(self):
        import json as _json
        return _json.loads(self.text)
    def raise_for_status(self):
        if self.status_code >= 400:
            raise Exception("HTTP %s" % self.status_code)
    def __repr__(self):
        return "<_NetResp %s %d>" % (self.url, self.status_code)

class _NetSession(object):
    def __init__(self, net, headers=None, default_headers=None):
        self.net = net
        self.headers = headers if headers is not None else {}
        if default_headers:
            for k, v in default_headers.items():
                self.headers.setdefault(k, v)
    def _merge(self, headers):
        h = dict(self.headers)
        if headers:
            for k, v in headers.items():
                h[k] = v
        return h
    @staticmethod
    def _build_url(url, params):
        if not params:
            return url
        import urllib.parse as _up
        sep = "&" if "?" in url else "?"
        return url + sep + _up.urlencode(params)
    def _urllib_get(self, full, headers, timeout):
        import urllib.request as _ur, ssl as _ssl
        try:
            ctx = _ssl._create_unverified_context()
        except Exception:
            ctx = None
        req = _ur.Request(full, headers=headers)
        with _ur.urlopen(req, timeout=timeout or 15, context=ctx) as resp:
            raw = resp.read()
            enc = resp.headers.get("Content-Encoding", "")
            if "gzip" in enc:
                import gzip as _g
                raw = _g.decompress(raw)
            return {"code": resp.status, "content": raw, "headers": dict(resp.headers), "error": ""}
    def _urllib_post(self, full, headers, data, timeout):
        import urllib.request as _ur, urllib.parse as _up, ssl as _ssl
        try:
            ctx = _ssl._create_unverified_context()
        except Exception:
            ctx = None
        if isinstance(data, (bytes, bytearray)):
            body = bytes(data)
        elif isinstance(data, str):
            body = data.encode("utf-8")
        elif isinstance(data, dict):
            body = _up.urlencode(data).encode("utf-8")
        else:
            body = b""
        req = _ur.Request(full, data=body, headers=headers, method="POST")
        with _ur.urlopen(req, timeout=timeout or 15, context=ctx) as resp:
            raw = resp.read()
            enc = resp.headers.get("Content-Encoding", "")
            if "gzip" in enc:
                import gzip as _g
                raw = _g.decompress(raw)
            return {"code": resp.status, "content": raw, "headers": dict(resp.headers), "error": ""}
    def get(self, url, params=None, headers=None, timeout=None, **kw):
        h = self._merge(headers)
        full = self._build_url(url, params)
        timeout_s = None
        if timeout:
            timeout_s = int(timeout) / 1000 if timeout > 100 else int(timeout)
        if self.net is not None:
            opts = {"headers": h}
            if timeout_s:
                opts["timeout"] = int(timeout_s * 1000)
            try:
                resp = self.net.req(full, opts)
                return _NetResp(resp, full)
            except Exception:
                pass
        try:
            return _NetResp(self._urllib_get(full, h, timeout_s), full)
        except Exception as e:
            return _NetResp({"code": 0, "content": b"", "headers": {}, "error": str(e)}, full)
    def post(self, url, data=None, params=None, headers=None, timeout=None, **kw):
        h = self._merge(headers)
        full = self._build_url(url, params)
        timeout_s = None
        if timeout:
            timeout_s = int(timeout) / 1000 if timeout > 100 else int(timeout)
        if self.net is not None:
            # net.req form expects dict; if string body, send as raw
            if isinstance(data, str):
                opts = {"method": "POST", "headers": h, "postType": "raw", "data": data}
            elif isinstance(data, (bytes, bytearray)):
                opts = {"method": "POST", "headers": h, "postType": "raw", "data": bytes(data).decode("utf-8", "ignore")}
            else:
                opts = {"method": "POST", "headers": h, "postType": "form", "data": data or {}}
            if timeout_s:
                opts["timeout"] = int(timeout_s * 1000)
            try:
                resp = self.net.req(full, opts)
                return _NetResp(resp, full)
            except Exception:
                pass
        try:
            return _NetResp(self._urllib_post(full, h, data or {}, timeout_s), full)
        except Exception as e:
            return _NetResp({"code": 0, "content": b"", "headers": {}, "error": str(e)}, full)

class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.extend = ""
        self.host = "https://fcjav.com"
        self.classes = [
            {"type_id": "movies", "type_name": "电影"},
            {"type_id": "genres", "type_name": "分类"},
            {"type_id": "actors", "type_name": "女优"},
            {"type_id": "studios", "type_name": "片商"},
            {"type_id": "labels", "type_name": "厂牌"},
            {"type_id": "directors", "type_name": "导演"},
        ]
        self.filters = {
            "movies": [
                {"key": "genre", "name": "类型", "init": "all", "value": [
                    {"n": "全部", "v": "all"},
                    {"n": "业余", "v": "amateur"},
                    {"n": "有码", "v": "censored"},
                    {"n": "无码", "v": "uncensored"},
                ]},
                {"key": "quality", "name": "画质", "init": "all", "value": [
                    {"n": "全部", "v": "all"},
                    {"n": "高清", "v": "hd"},
                    {"n": "标清", "v": "sd"},
                ]},
                {"key": "year", "name": "年份", "init": "all", "value": [
                    {"n": "全部", "v": "all"},
                    {"n": "2026", "v": "2026"},
                    {"n": "2025", "v": "2025"},
                    {"n": "2024", "v": "2024"},
                    {"n": "2023", "v": "2023"},
                    {"n": "2022", "v": "2022"},
                    {"n": "2021", "v": "2021"},
                    {"n": "2020", "v": "2020"},
                    {"n": "2019", "v": "2019"},
                    {"n": "2018", "v": "2018"},
                    {"n": "2017", "v": "2017"},
                    {"n": "2016", "v": "2016"},
                ]},
                {"key": "sort", "name": "排序", "init": "desc", "value": [
                    {"n": "最新更新", "v": "desc"},
                    {"n": "最早更新", "v": "asc"},
                    {"n": "发行日期", "v": "release"},
                    {"n": "播放量", "v": "viewed"},
                    {"n": "点赞数", "v": "liked"},
                    {"n": "收藏数", "v": "favorite"},
                ]},
            ],
            "genres": [
                {"key": "genre", "name": "题材", "init": "amateur", "value": [
                    {"n": "业余", "v": "amateur"},
                    {"n": "肛交", "v": "anal"},
                    {"n": "AV女优", "v": "av-idol"},
                    {"n": "美少女", "v": "beautiful-girl"},
                    {"n": "美穴", "v": "beautiful-pussy"},
                    {"n": "大屁股", "v": "big-asses"},
                    {"n": "巨乳", "v": "big-tits"},
                    {"n": "口交", "v": "blowjob"},
                    {"n": "束缚", "v": "bondage"},
                    {"n": "颜射", "v": "bukkake"},
                    {"n": "出轨人妻", "v": "cheating-wife"},
                    {"n": "Cosplay", "v": "cosplay"},
                    {"n": "中出", "v": "creampie"},
                    {"n": "颜射", "v": "cumshot"},
                    {"n": "减薄马赛克", "v": "reducing-mosaic"},
                    {"n": "无码流出", "v": "uncensored-leaked"},
                ]},
            ],
            "actors": [
                {"key": "actor", "name": "女优", "init": "yui-hatano", "value": [
                    {"n": "波多野结衣", "v": "yui-hatano"},
                    {"n": "筱田优", "v": "yu-shinoda"},
                    {"n": "大槻响", "v": "hibiki-otsuki"},
                    {"n": "饭冈加奈子", "v": "kanako-iioka"},
                    {"n": "滨崎真绪", "v": "mao-hamasaki"},
                    {"n": "松本一香", "v": "ichika-matsumoto"},
                    {"n": "JULIA", "v": "julia"},
                    {"n": "水野朝阳", "v": "asahi-mizuno"},
                    {"n": "水月弥生", "v": "mizuki-yayoi"},
                    {"n": "新村明里", "v": "akari-niimura"},
                    {"n": "AIKA", "v": "aika"},
                ]},
            ],
            "studios": [
                {"key": "studio", "name": "片商", "init": "fc2ppv", "value": [
                    {"n": "FC2PPV", "v": "fc2ppv"},
                    {"n": "Madonna", "v": "madonna"},
                    {"n": "MOODYZ", "v": "moodyz"},
                    {"n": "S1 NO.1 STYLE", "v": "s1-no-1-style"},
                    {"n": "SOD Create", "v": "sod-create"},
                    {"n": "Attackers", "v": "attackers"},
                    {"n": "Prestige", "v": "prestige"},
                    {"n": "Idea Pocket", "v": "idea-pocket"},
                    {"n": "K M Produce", "v": "k-m-produce"},
                    {"n": "Venus", "v": "venus"},
                    {"n": "Fitch", "v": "fitch"},
                ]},
            ],
            "labels": [
                {"key": "label", "name": "厂牌", "init": "madonna", "value": [
                    {"n": "Madonna", "v": "madonna"},
                    {"n": "S1 NO.1 STYLE", "v": "s1-no-1-style"},
                    {"n": "MOODYZ DIVA", "v": "moodyz-diva"},
                    {"n": "Tissue", "v": "tissue"},
                    {"n": "HHH Group", "v": "hhh-group"},
                    {"n": "Das", "v": "das"},
                    {"n": "GLORY QUEST", "v": "glory-quest"},
                    {"n": "SOD star", "v": "sod-star"},
                    {"n": "Honnaka", "v": "honnaka"},
                    {"n": "OPPAI", "v": "oppai"},
                    {"n": "Fitch", "v": "fitch"},
                ]},
            ],
            "directors": [
                {"key": "director", "name": "导演", "init": "kitorune-kawaguchi", "value": [
                    {"n": "北条麻妃", "v": "kitorune-kawaguchi"},
                    {"n": "豆泽真太郎", "v": "mamezawa-mametarou"},
                    {"n": "三岛六三郎", "v": "mishima-rokusaburo"},
                    {"n": "龙西川", "v": "doragon-nishikawa"},
                    {"n": "强制", "v": "kyousei"},
                    {"n": "TAKE-D", "v": "take-d"},
                    {"n": "Torendei Yamaguchi", "v": "torendei-yamaguchi"},
                    {"n": "五右卫门", "v": "goemon"},
                    {"n": "赤井彗星", "v": "akai-suisei"},
                    {"n": "真崎奈绪", "v": "masaki-nao"},
                    {"n": "冰室", "v": "himurokku"},
                ]},
            ],
        }
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 14; 22127RK46C) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
            'Referer': self.host + '/',
        }

    def getDependence(self):
        return []

    def log(self, *args, **kwargs):
        try:
            print(args, kwargs)
        except Exception:
            pass

    def init(self, extend=""):
        self.extend = extend or ""
        if not hasattr(self, 'session') or self.session is None:
            self.session = _NetSession(getattr(self, 'net', None))
        self.session.headers.update(self.headers)

    def _fetch(self, url, params=None, headers=None):
        try:
            h = dict(self.session.headers)
            if headers:
                h.update(headers)
            r = self.session.get(url, params=params, headers=h, timeout=15)
            r.encoding = r.apparent_encoding or 'utf-8'
            return r.text
        except Exception as e:
            self.log(f"GET {url} failed: {e}")
            return ""

    def _post(self, url, data, headers=None):
        try:
            h = dict(self.session.headers)
            h.update(headers or {})
            r = self.session.post(url, data=data, headers=h, timeout=15)
            r.encoding = r.apparent_encoding or 'utf-8'
            return r.text
        except Exception as e:
            self.log(f"POST {url} failed: {e}")
            return ""

    def _parse_list(self, html):
        videos = []
        if not html:
            return videos
        blocks = re.split(r'<div class="ml-item">', html)[1:]
        for b in blocks:
            m_link = re.search(r'href="(https?://[^"]*/v/[^"]+)"', b)
            if not m_link:
                continue
            link = m_link.group(1)
            vid = link.rstrip("/").split("/v/")[-1]
            m_title = re.search(r'<a[^>]+class="ml-mask[^"]*"[^>]*title="([^"]*)"', b)
            if not m_title:
                m_title = re.search(r'title="([^"]*)"', b)
            name = m_title.group(1).strip() if m_title else vid
            m_pic = re.search(r'data-original="([^"]+)"', b)
            if not m_pic:
                m_pic = re.search(r'<img[^>]+src="([^"]+)"', b)
            pic = m_pic.group(1) if m_pic else ""
            m_rem = re.search(r'class="mli-runtimes"[^>]*>([^<]+)<', b)
            if not m_rem:
                m_rem = re.search(r'class="mli-code"[^>]*>([^<]+)<', b)
            remark = m_rem.group(1).strip() if m_rem else ""
            videos.append({
                'vod_id': vid,
                'vod_name': name,
                'vod_pic': pic,
                'vod_remarks': remark,
            })
        return videos

    def homeContent(self, filter):
        html = self._fetch(self.host)
        videos = self._parse_list(html)
        return {'class': self.classes, 'filters': self.filters if filter else {}, 'list': videos}

    def homeVideoContent(self):
        html = self._fetch(self.host + '/movies')
        return {'list': self._parse_list(html)}

    def _build_cat_url(self, tid, pg, extend):
        p = int(pg or 1)
        tid = str(tid or "movies")
        base_url = self.host

        if tid == "movies":
            params = []
            if extend:
                if extend.get("genre") and extend["genre"] != "all":
                    params.append("genre=" + extend["genre"])
                if extend.get("quality") and extend["quality"] != "all":
                    params.append("quality=" + extend["quality"])
                if extend.get("year") and extend["year"] != "all":
                    params.append("year=" + extend["year"])
                if extend.get("sort") and extend["sort"] != "desc":
                    params.append("sort=" + extend["sort"])
            if params:
                base_url += "/movies?" + "&".join(params)
            else:
                base_url += "/movies"
            if p > 1:
                base_url += ("&pg=%d" % p)
            return base_url

        if tid == "genres":
            genre = extend.get("genre", "amateur") if extend else "amateur"
            base_url += "/genre/%s" % genre
            if p > 1:
                base_url += "/pg-%d" % p
            return base_url

        if tid == "actors":
            actor = extend.get("actor", "yui-hatano") if extend else "yui-hatano"
            base_url += "/actor/%s" % actor
            if p > 1:
                base_url += "/pg-%d" % p
            return base_url

        if tid == "studios":
            studio = extend.get("studio", "fc2ppv") if extend else "fc2ppv"
            base_url += "/studio/%s" % studio
            if p > 1:
                base_url += "/pg-%d" % p
            return base_url

        if tid == "labels":
            label = extend.get("label", "madonna") if extend else "madonna"
            base_url += "/label/%s" % label
            if p > 1:
                base_url += "/pg-%d" % p
            return base_url

        if tid == "directors":
            director = extend.get("director", "kitorune-kawaguchi") if extend else "kitorune-kawaguchi"
            base_url += "/director/%s" % director
            if p > 1:
                base_url += "/pg-%d" % p
            return base_url

        return base_url + "/movies"

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        url = self._build_cat_url(tid, page, extend)
        html = self._fetch(url)
        lst = self._parse_list(html)

        pagecount = 1
        pages = []
        m = re.search(r"<ul[^>]*class=['\"]pagination['\"][^>]*>[\s\S]*?</ul>", html or "")
        seg = m.group(0) if m else (html or "")
        for mm in re.finditer(r"pg[-=](\d+)", seg):
            try:
                pages.append(int(mm.group(1)))
            except Exception:
                pass
        if pages:
            pagecount = max(pages)
            if pagecount < page:
                pagecount = page
        else:
            m2 = re.search(r"of\s+(\d+)", seg)
            if m2:
                try:
                    pagecount = max(int(m2.group(1)), page)
                except Exception:
                    pagecount = page

        return {
            'list': lst,
            'page': page,
            'pagecount': pagecount,
            'limit': 24,
            'total': pagecount * 24,
        }

    def _clean_tail(self, text):
        return re.sub(r'\s+', ' ', text or '').strip()

    def _norm_ids(self, ids):
        if ids is None:
            return ""
        if isinstance(ids, (list, tuple)):
            if not ids:
                return ""
            ids = ids[0]
        if isinstance(ids, bytes):
            ids = ids.decode("utf-8", errors="ignore")
        return str(ids).strip()

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail_one(str(video_id)) for video_id in ids]
        merged = {k: v for k, v in (responses[0] or {}).items() if k != "list"}
        merged["list"] = [item for response in responses for item in (response.get("list") or [])]
        return merged

    def _detail_one(self, raw):
        if not raw:
            return {'list': []}
        vid = raw.split("|$|")[0]
        try:
            durl = vid if vid.startswith("http") else "%s/v/%s" % (self.host, vid)
            html = self._fetch(durl)
            if not html or len(html) < 500:
                return {'list': [{'vod_id': raw, 'vod_name': vid, 'vod_pic': '', 'vod_remarks': '解析中', 'vod_content': '', 'vod_play_from': '播放', 'vod_play_url': '播放$' + vid}]}

            name = ""
            m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
            if m:
                name = self._clean_tail(re.sub(r'<[^>]+>', '', m.group(1)))
                name = re.sub(r'^[A-Z0-9\-]+\s+', '', name)
            if not name:
                m = re.search(r'<title>(.*?)</title>', html, re.S)
                if m:
                    name = self._clean_tail(m.group(1))
                    name = re.sub(r'\s*[-|]\s*FCJAV.*$', '', name, flags=re.I)
                    name = re.sub(r'^[A-Z0-9\-]+\s+', '', name)
            if not name:
                name = vid

            pic = ""
            for pat in [r'og:image"\s+content="([^"]+)"', r'data-poster="([^"]+)"',
                        r'<img[^>]+class="cover"[^>]+src="([^"]+)"']:
                m = re.search(pat, html)
                if m:
                    pic = m.group(1)
                    break

            content = ""
            m = re.search(r'name="description"\s+content="([^"]*)"', html)
            if m:
                content = m.group(1)
            if not content:
                m = re.search(r'property="og:description"\s+content="([^"]*)"', html)
                if m:
                    content = m.group(1)

            remark = ""
            m = re.search(r'class="mli-runtimes"[^>]*>([^<]+)<', html)
            if m:
                remark = m.group(1).strip()

            eps = re.findall(r'class="switch-source[^"]*"\s+data-source="(\d+)"\s+data-id="(\d+)"[^>]*>[\s\S]*?</button>', html)
            if not eps:
                eps = re.findall(r'data-source="(\d+)"\s+data-id="(\d+)"', html)
            names = re.findall(r'class="switch-source[^"]*"[^>]*>[\s\S]*?</i>\s*([A-Za-z0-9]+)\s*</button>', html)

            film_id = ""
            m = re.search(r'filmId\s*=\s*(\d+)', html)
            if m:
                film_id = m.group(1)

            froms = []
            urls = []
            if eps:
                ep_list = []
                seen = set()
                for idx, (src, eid) in enumerate(eps):
                    if eid in seen:
                        continue
                    seen.add(eid)
                    ep_name = names[idx] if idx < len(names) else ("线路%d" % (idx + 1))
                    pid = "%s|%s|%s" % (src, eid, vid)
                    ep_list.append("%s$%s" % (ep_name, pid))
                if ep_list:
                    froms.append("播放")
                    urls.append("#".join(ep_list))

            if not froms:
                return {'list': [{'vod_id': raw, 'vod_name': name, 'vod_pic': pic, 'vod_remarks': remark or '解析中', 'vod_content': content, 'vod_play_from': '播放', 'vod_play_url': '播放$' + vid}]}

            vod = {
                'vod_id': raw,
                'vod_name': name,
                'vod_pic': pic,
                'vod_remarks': remark,
                'vod_content': content,
                'vod_play_from': '$$$'.join(froms),
                'vod_play_url': '$$$'.join(urls),
            }
            if len(vod['vod_play_from'].split("$$$")) != len(vod['vod_play_url'].split("$$$")):
                return {'list': [{'vod_id': raw, 'vod_name': name, 'vod_pic': pic, 'vod_remarks': remark or '解析中', 'vod_content': content, 'vod_play_from': '播放', 'vod_play_url': '播放$' + vid}]}
            return {'list': [vod]}
        except Exception as e:
            self.log({"detail": "exception", "ids": raw, "error": str(e)})
            return {'list': [{'vod_id': raw, 'vod_name': '未知标题', 'vod_pic': '', 'vod_remarks': '解析中', 'vod_content': '', 'vod_play_from': '播放', 'vod_play_url': '播放$' + vid}]}

    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        kw = quote(str(key or "").strip())
        if page > 1:
            url = "%s/search/%s/pg-%d" % (self.host, kw, page)
        else:
            url = "%s/search/%s" % (self.host, kw)
        html = self._fetch(url)
        lst = self._parse_list(html)
        return {'list': lst, 'page': page}

    def _decode_player_enc(self, enc, pk):
        try:
            raw = base64.b64decode(enc)
            key = pk.encode("utf-8")
            out = bytes([raw[i] ^ key[i % len(key)] for i in range(len(raw))])
            return out.decode("utf-8", errors="ignore")
        except Exception as e:
            self.log({"decode_player_enc": "fail", "error": str(e)})
            return ""

    def _extract_play_url(self, iframe_html):
        if not iframe_html:
            return ""
        for pat in [r"var\s+urlPlay\s*=\s*'([^']+)'", r'var\s+urlPlay\s*=\s*"([^"]+)"',
                    r'"file"\s*:\s*"([^"]+)"', r"'file'\s*:\s*'([^']+)'",
                    r'source\s+src="([^"]+)"', r'source\s+src=\'([^\']+)\'']:
            m = re.search(pat, iframe_html)
            if m and m.group(1):
                return m.group(1).strip()
        # m3u8/mp4 direct in html
        m = re.search(r'(https?://[^\s"\'\\]+(?:\.m3u8|\.mp4)[^\s"\'\\]*)', iframe_html)
        if m:
            return m.group(1).strip()
        return ""

    def _resolve_f4_embed(self, iframe_url, referer=""):
        """Resolve f4scdn/f4stream embed: iframe page has data-api -> /api/play/{id}?ab=0 returns src."""
        if not iframe_url:
            return ""
        try:
            ref = referer or (self.host + "/")
            # iframe_url may be relative
            if iframe_url.startswith("//"):
                iframe_url = "https:" + iframe_url
            elif iframe_url.startswith("/"):
                m = re.match(r'(https?://[^/]+)', ref)
                base = m.group(1) if m else self.host
                iframe_url = base + iframe_url
            iframe_host = ""
            mhost = re.match(r'(https?://[^/]+)', iframe_url)
            if mhost:
                iframe_host = mhost.group(1)

            ih = self._fetch(iframe_url, headers={
                "User-Agent": self.headers["User-Agent"],
                "Referer": ref,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            })
            if not ih:
                return ""
            # direct url in iframe
            direct = self._extract_play_url(ih)
            if direct:
                return direct

            # f4scdn style: data-api="/api/play/<id>"
            api_path = ""
            m = re.search(r'data-api="([^"]+)"', ih)
            if m:
                api_path = m.group(1)
            if not api_path:
                # maybe full api url
                m = re.search(r'(https?://[^"\']+/api/play/[^"\']+)', ih)
                if m:
                    api_path = m.group(1)
            if not api_path:
                return ""
            if api_path.startswith("/"):
                api_url = (iframe_host or "https://f4scdn.com") + api_path
            elif api_path.startswith("http"):
                api_url = api_path
            else:
                api_url = (iframe_host or "https://f4scdn.com") + "/" + api_path.lstrip("/")

            api_headers = {
                "User-Agent": self.headers["User-Agent"],
                "Referer": iframe_url,
                "Accept": "application/json, text/plain, */*",
                "Origin": iframe_host or "https://f4scdn.com",
                "X-Requested-With": "XMLHttpRequest",
            }
            # ab=0 tells server adblock is not active
            sep = "&" if "?" in api_url else "?"
            api_try = api_url + sep + "ab=0"
            resp_text = self._fetch(api_try, headers=api_headers)
            j = None
            if resp_text:
                try:
                    j = json.loads(resp_text)
                except Exception:
                    j = None
            if not isinstance(j, dict) or (not j.get("url") and not j.get("src")):
                # retry without extra params
                resp_text = self._fetch(api_url, headers=api_headers)
                if resp_text:
                    try:
                        j = json.loads(resp_text)
                    except Exception:
                        j = None
            if not isinstance(j, dict):
                return ""
            # prefer src (direct signed playlist) then url
            play = j.get("src") or ""
            if not play:
                u = j.get("url") or ""
                if u:
                    if u.startswith("/"):
                        play = (iframe_host or "https://f4scdn.com") + u
                    else:
                        play = u
            return play or ""
        except Exception as e:
            self.log({"resolve_f4_embed": "fail", "url": iframe_url, "error": str(e)})
            return ""

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        if "$" in raw:
            raw = raw.split("$", 1)[1]

        film_id, eid, slug = "", "", ""
        if "|" in raw and not raw.startswith("http"):
            parts = raw.split("|")
            film_id = parts[0]
            eid = parts[1] if len(parts) > 1 else ""
            slug = parts[2] if len(parts) > 2 else ""
        elif raw.startswith("http"):
            if raw.endswith((".mp4", ".m3u8")):
                return {"parse": 0, "url": raw, "header": {"User-Agent": self.headers["User-Agent"]}}
            slug = raw.rstrip("/").split("/v/")[-1]
        else:
            slug = raw

        pt, pk = "", ""
        det = ""
        if slug:
            det = self._fetch("%s/v/%s" % (self.host, slug))
        if det:
            if not film_id:
                m = re.search(r'filmId\s*=\s*(\d+)', det)
                if m:
                    film_id = m.group(1)
                m = re.search(r'data-source="(\d+)"\s+data-id="(\d+)"', det)
                if m:
                    film_id = m.group(1)
                    if not eid:
                        eid = m.group(2)
            pt_m = re.search(r'__pt\s*=\s*"([^"]+)"', det)
            pk_m = re.search(r'__pk\s*=\s*"([^"]+)"', det)
            pt = pt_m.group(1) if pt_m else ""
            pk = pk_m.group(1) if pk_m else ""

        if not film_id or not pt or not pk:
            return {"parse": 1, "url": ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/movies"), "header": self.headers}

        ajax_headers = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/"),
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        body = {"episode": eid, "filmId": film_id, "pt": pt}
        resp = self._post(self.host + "/ajax/player", data=body, headers=ajax_headers)
        if not resp:
            return {"parse": 1, "url": ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/movies"), "header": self.headers}
        try:
            j = json.loads(resp)
        except Exception:
            return {"parse": 1, "url": ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/movies"), "header": self.headers}
        if j.get("error"):
            return {"parse": 1, "url": ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/movies"), "header": self.headers}

        iframe_html = ""
        if j.get("player_enc"):
            iframe_html = self._decode_player_enc(j.get("player_enc", ""), pk)
        elif j.get("player"):
            iframe_html = j.get("player", "")

        iframe_url = ""
        m = re.search(r'src="([^"]+)"', iframe_html or "")
        if m:
            iframe_url = m.group(1)

        play_url = ""
        embed_referer = ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/")
        if iframe_url:
            # 1) Try to resolve known embed providers (f4scdn/f4stream etc.)
            play_url = self._resolve_f4_embed(iframe_url, referer=embed_referer)
            # 2) Fallback: fetch iframe and extract direct url
            if not play_url:
                ih = self._fetch(iframe_url, headers={"User-Agent": self.headers["User-Agent"], "Referer": embed_referer})
                play_url = self._extract_play_url(ih)

        if play_url:
            # For f4splay signed HLS, segments require Origin header. Some players
            # do not forward custom headers to child segment requests, which causes
            # only the first seconds to buffer then stall. Proxy the HLS so we can
            # inject required headers for master/variant/segments consistently.
            if "f4splay" in play_url or "f4scdn" in play_url or "playlist.txt" in play_url:
                proxy_url = self._proxy_url({"type": "m3u8", "url": self._enc(play_url)})
                if proxy_url:
                    return {"parse": 0, "url": proxy_url, "header": {"User-Agent": self.headers["User-Agent"]}}
            play_headers = {
                "User-Agent": self.headers["User-Agent"],
                "Referer": iframe_url or (self.host + "/"),
                "Origin": "https://f4scdn.com" if "f4s" in (iframe_url or "") else (self.host),
            }
            return {"parse": 0, "url": play_url, "header": play_headers}
        if iframe_url:
            # Last resort: hand iframe to host player (may still work in some envs)
            return {"parse": 1, "url": iframe_url, "header": {"User-Agent": self.headers["User-Agent"], "Referer": embed_referer}}
        return {"parse": 1, "url": ("%s/v/%s" % (self.host, slug)) if slug else (self.host + "/movies"), "header": self.headers}

    def _enc(self, url):
        try:
            return base64.b64encode(str(url).encode('utf-8')).decode('utf-8')
        except Exception:
            return ''

    def _dec(self, s):
        try:
            s = str(s or '')
            s = unquote(s)
            pad = '=' * (-len(s) % 4)
            return base64.b64decode(s + pad).decode('utf-8', errors='ignore')
        except Exception:
            return ''

    def _proxy_base(self):
        u = None
        for meth in ('getProxyUrl', 'proxyUrl'):
            if hasattr(self, meth) and callable(getattr(self, meth)):
                for arg in (True,):
                    try:
                        u = getattr(self, meth)(arg)
                    except Exception:
                        u = None
                    if u:
                        break
                if not u:
                    try:
                        u = getattr(self, meth)()
                    except Exception:
                        u = None
                if u:
                    break
        if not u:
            return None
        u = str(u)
        u = re.sub(r'([?&])do=py(&|$)', r'\1', u)
        u = u.rstrip('?&')
        return u

    def _proxy_url(self, params):
        base = self._proxy_base()
        if not base:
            return ''
        items = ['%s=%s' % (k, quote(str(v), safe='')) for k, v in params.items()]
        if '?' in base:
            return base + '&do=py&' + '&'.join(items)
        return base + '?do=py&' + '&'.join(items)

    def _proxy_media_url(self, base_url, seg, kind='media'):
        absu = urljoin(base_url, seg)
        return self._proxy_url({'type': kind, 'url': self._enc(absu)})

    def _rewrite_m3u8_tag(self, line, base_url):
        def replace_uri(m):
            raw = m.group(1)
            kind = 'm3u8' if (raw.endswith('.m3u8') or raw.endswith('.m3u')) else 'media'
            return 'URI="%s"' % self._proxy_media_url(base_url, raw, kind)
        return re.sub(r'URI="([^"]+)"', replace_uri, line)

    def _rewrite_m3u8(self, text, base_url):
        if not text:
            return text
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        if '#EXT-X-STREAM-INF' in text:
            out = []
            for line in text.split('\n'):
                s = line.strip()
                if s and not s.startswith('#'):
                    # non-# lines in a master are variant playlists
                    out.append(self._proxy_media_url(base_url, s, 'm3u8'))
                else:
                    out.append(self._rewrite_m3u8_tag(line, base_url))
            return '\n'.join(out) + '\n'
        out = []
        pending_extinf = None
        for line in text.split('\n'):
            s = line.strip()
            if not s:
                out.append(line)
                continue
            if s.startswith('#'):
                if s.upper().startswith('#EXTINF'):
                    pending_extinf = self._rewrite_m3u8_tag(line, base_url)
                    continue
                out.append(self._rewrite_m3u8_tag(line, base_url))
            else:
                if pending_extinf:
                    out.append(pending_extinf)
                    pending_extinf = None
                kind = 'm3u8' if (s.endswith('.m3u8') or s.endswith('.m3u')) else 'media'
                out.append(self._proxy_media_url(base_url, s, kind))
        return '\n'.join(out) + '\n'

    def _fetch_bytes(self, url, headers=None, timeout=20):
        import urllib.request as _ur, ssl as _ssl
        try:
            h = {'User-Agent': self.headers.get('User-Agent', '')}
            if headers:
                h.update(headers)
            ctx = _ssl._create_unverified_context()
        except Exception:
            ctx = None
            h = {'User-Agent': self.headers.get('User-Agent', '')}
            if headers:
                h.update(headers)
        try:
            req = _ur.Request(url, headers=h, method='GET')
            with _ur.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw = resp.read()
                code = int(getattr(resp, 'status', 200) or 200)
                return code, raw, dict(resp.headers or {})
        except Exception as e:
            self.log({'fetch_bytes_fail': str(e), 'url': url})
            return 0, b'', {}

    def _play_headers(self, url=''):
        h = {
            'User-Agent': self.headers.get('User-Agent', ''),
            'Accept': '*/*',
            'Accept-Encoding': 'identity',
            'Connection': 'keep-alive',
        }
        if 'f4splay' in (url or '') or 'f4scdn' in (url or ''):
            h['Origin'] = 'https://f4scdn.com'
            h['Referer'] = 'https://f4scdn.com/'
        else:
            h['Referer'] = self.host + '/'
        return h

    def proxy(self, params):
        try:
            if isinstance(params, str):
                if params.startswith('{'):
                    params = json.loads(params)
                else:
                    qs = parse_qs(params)
                    params = {k: (v[0] if isinstance(v, list) and v else v) for k, v in qs.items()}
            if not isinstance(params, dict):
                return [404, 'text/plain', 'bad params']
            t = str(params.get('type') or '')
            url = self._dec(params.get('url') or '')
            if not url:
                return [404, 'text/plain', 'missing url']
            if t == 'm3u8':
                code, data, _ = self._fetch_bytes(url, headers=self._play_headers(url), timeout=20)
                if code != 200 or not data:
                    return [502, 'text/plain', ('m3u8 fetch failed %s' % code).encode('utf-8'), {}]
                text = data.decode('utf-8', errors='ignore')
                body = self._rewrite_m3u8(text, url)
                return [200, 'application/vnd.apple.mpegurl', body.encode('utf-8'), {}]
            if t in ('media', 'ts'):
                code, data, headers = self._fetch_bytes(url, headers=self._play_headers(url), timeout=30)
                if code not in (200, 206) or not data:
                    return [502, 'text/plain', ('segment fetch failed %s' % code).encode('utf-8'), {}]
                # f4splay serves TS segments as image/png (.png name). ExoPlayer needs
                # video/mp2t to demux them as MPEG-TS (avc1). Force the correct type so
                # the HLS extractor picks TsExtractor instead of rejecting the segment.
                ct = 'video/mp2t'
                return [200, ct, bytes(data), {}]
            return [404, 'text/plain', 'unsupported type', {}]
        except Exception as e:
            return [500, 'text/plain', ('proxy error: %s' % e).encode('utf-8'), {}]

    localProxy = proxy

    def action(self, action):
        return {"msg": "不支持此操作"}
