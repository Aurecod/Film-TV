# -*- coding: utf-8 -*-
# [夜社¹⁸  更新于:2026-12-14 18:23]

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import BaseSpider
    except Exception:
        class BaseSpider:
            pass

import base64
import gzip
import html as _html
import json
import re
import ssl
import time
import urllib.parse
import urllib.request

try:
    import requests
    _HAS_REQ = True
except Exception:
    _HAS_REQ = False

UA = 'Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
PUBLISH = 'https://superyemi.github.io'
DEFAULT_HOSTS = [
    'https://yesheai.com',              # 免梯可用，首选
    'https://yeshex.com',               # 备用线路 1
    'https://xyeshe.com',               # 备用线路 2
    'https://xn--s5a9xh3mkw-ui2pt4ch66ymy5d.fsjyjdoor.com',   # 优化线路 1
    'https://xn--g7kzfyqjsh-xu2tx5cj28io49b.fsjyjdoor.com',   # 优化线路 2
    'https://xn--5m7364ryx8-xw9q935ay12dml7a.fsjyjdoor.com',  # 优化线路 3
    'https://xn--fq6svmn2pj-3k7pa465twtc.fsjyjdoor.com',      # 优化线路 4
    'https://xn--7g2ze6mbxt-dg3tl10kt61g7da.huazhouren.net',  # 优化线路 5
    'https://xn--3fhusmytbx-cw5pa9362nhc9a.huazhouren.net',   # 优化线路 6
    'https://xn--42hbm56qsa-lv8r239pno5a2lf.huazhouren.net',  # 优化线路 7
    'https://xn--y25d4hgct9-ji2pp63a34b797k.huazhouren.net',  # 优化线路 8
]
EXCLUDE_HOSTS = ('github.com', 'googletagmanager.com', 'yesx.cc')
LINE = '正片源'
HOST_TTL = 3600
CATS = [
    ('6', '短剧'), ('7', '动漫'), ('21', '电影'),
    ('20', '网剧'), ('12', '综艺'),
]
SUBS = {
    '6': [('1', '成人短剧'), ('3', '国产短剧'), ('4', '海外短剧')],
    '7': [('8', '日韩动漫'), ('9', '欧美动漫'), ('10', '港台动漫'), ('11', '其他海外'), ('16', 'AI 漫剧')],
    '21': [('26', '动作战争'), ('27', '喜剧爱情'), ('28', '科幻惊悚'), ('29', '剧情伦理')],
    '20': [('22', '国产网剧'), ('23', '港台网剧'), ('24', '日韩网剧'), ('25', '欧美网剧')],
    '12': [('13', '港台综艺'), ('14', '日韩综艺'), ('15', '欧美综艺')],
}


def _ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _clean(s):
    if not s:
        return ''
    s = re.sub(r'<[^>]+>', ' ', str(s))
    return re.sub(r'\s+', ' ', _html.unescape(s)).strip()


def _b64(s):
    try:
        raw = base64.b64decode(s + '=' * (-len(s) % 4))
        return raw.decode('utf-8', 'ignore')
    except Exception:
        return ''


class Spider(BaseSpider):
    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = ''
        self._hosts_cache = None
        self._hosts_ts = 0
        self.ext = ''

    def getName(self):
        return '夜社'

    def getDependence(self):
        return []

    def init(self, extend=None):
        try:
            if isinstance(extend, dict):
                self.ext = str(extend.get('host') or extend.get('ext') or '')
            elif extend:
                self.ext = str(extend)
                try:
                    obj = json.loads(self.ext)
                    if isinstance(obj, dict):
                        self.ext = str(obj.get('host') or '')
                except Exception:
                    pass
            if self.ext:
                h = self.ext.strip().rstrip('/')
                if not h.startswith('http'):
                    h = 'https://' + h
                self.host = h
        except Exception:
            pass
        return None

    def destroy(self):
        return None

    def _discover_hosts(self):
        try:
            text = self._fetch_text(PUBLISH)
            urls = re.findall(r'href=(?:"|\')?(https://[^"\'/>\s]+)', text or '')
            found = []
            for u in urls:
                u = u.strip().rstrip('/')
                host = re.sub(r'^https://', '', u).split('/')[0]
                if any(x in host for x in EXCLUDE_HOSTS):
                    continue
                if u and u not in found:
                    found.append(u)
            return found
        except Exception:
            return []

    def _hosts(self):
        # Use cached hosts or discover fresh from publish page
        now = time.time()
        if self._hosts_cache is None or now - self._hosts_ts > HOST_TTL:
            discovered = self._discover_hosts()
            merged = list(DEFAULT_HOSTS)
            for u in discovered:
                if u not in merged:
                    merged.append(u)
            self._hosts_cache = merged
            self._hosts_ts = now
        out = []
        for h in [self.host] + self._hosts_cache:
            if h and h not in out:
                out.append(h)
        return out

    def _fetch_bytes(self, url, referer=None):
        # More complete browser-like headers to bypass CDN anti-bot
        headers = {
            'User-Agent': UA,
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Sec-Fetch-Dest': 'image',
            'Sec-Fetch-Mode': 'no-cors',
            'Sec-Fetch-Site': 'cross-site',
            'Pragma': 'no-cache',
            'Cache-Control': 'no-cache'
        }
        headers['Referer'] = referer or (self.host + '/')
        # Timeout set to 30s for stable connections
        timeout = 30
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as resp:
                data = resp.read()
                enc = (resp.headers.get('Content-Encoding') or '').lower()
                if data.startswith(b'\x1f\x8b') or enc == 'gzip':
                    try:
                        data = gzip.decompress(data)
                    except Exception:
                        pass
                return data
        except Exception:
            pass
        if _HAS_REQ:
            try:
                r = requests.get(url, headers=headers, timeout=timeout, verify=False)
                if r.status_code == 200 and r.content:
                    return r.content
            except Exception:
                pass
        return b''

    def _fetch_text(self, url, referer=None):
        net = getattr(self, 'net', None)
        if net is not None:
            try:
                # Timeout set to 30s for stable connections
                opts = {'timeout': 30000, 'buffer': 3,
                        'headers': {'User-Agent': UA, 'Referer': referer or self.host + '/'}}
                r = net.req(url, opts)
                if r.get('error'):
                    raise RuntimeError(r['error'])
                if (r.get('code') or 0) == 200:
                    c = r.get('content', b'')
                    if isinstance(c, (bytes, bytearray)):
                        return c.decode('utf-8', 'ignore')
                    if isinstance(c, str):
                        return c
                    return str(c)
            except Exception:
                pass
        raw = self._fetch_bytes(url, referer)
        return raw.decode('utf-8', 'ignore') if raw else ''

    def _decode_page(self, text):
        if not text:
            return ''
        m = re.search(r'var\s+\w+\s*=\s*"([A-Za-z0-9+/=]{200,})"', text)
        if m:
            try:
                dec1 = _b64(m.group(1))
                if dec1:
                    if dec1.strip().startswith('"'):
                        try:
                            html = json.loads(dec1)
                            if isinstance(html, str) and html:
                                dec1 = html
                        except Exception:
                            pass
                    if '/detail/' in dec1 or '/play/' in dec1 or 'player_aaaa' in dec1:
                        return dec1
            except Exception:
                pass
        if '/detail/' in text or '/play/' in text or 'player_aaaa' in text:
            return text
        best = text
        for blob in re.findall(r'[A-Za-z0-9+/=]{200,}', text):
            dec = _b64(blob)
            if dec and ('/detail/' in dec or 'player_aaaa' in dec or '.m3u8' in dec):
                if len(dec) > len(best) or '/detail/' not in best:
                    best = dec
        return best

    def _get(self, path):
        last = None
        for host in self._hosts():
            url = path if path.startswith('http') else host + path
            try:
                text = self._fetch_text(url, referer=host + '/')
                text = self._decode_page(text)
                if text and ('/detail/' in text or '/play/' in text or 'player_aaaa' in text):
                    self.host = host
                    return text
                last = text
            except Exception as e:
                last = e
                continue
        if isinstance(last, str) and last:
            return last
        return ''

    def _abs(self, url):
        if not url:
            return ''
        url = _html.unescape(str(url)).strip()
        if url.startswith('//'):
            return 'https:' + url
        if url.startswith('http'):
            return url
        return urllib.parse.urljoin(self.host + '/', url)

    def _proxy_url(self, params):
        net = getattr(self, 'net', None)
        if net is not None and hasattr(self, 'proxyUrl'):
            try:
                return self.proxyUrl(params, True)
            except Exception:
                pass
        try:
            from com.github.catvod import Proxy as _CP
            base = str(_CP.getUrl(True))
            if not base.endswith('/proxy'):
                base = base.rstrip('/') + '/proxy'
            sk = urllib.parse.quote(str(getattr(self, 'siteKey', '')), safe='')
            qs = '&'.join('%s=%s' % (k, urllib.parse.quote(str(v), safe='')) for k, v in params.items())
            return base + '?do=py&siteKey=' + sk + '&' + qs
        except Exception:
            pass
        qs = '&'.join('%s=%s' % (k, urllib.parse.quote(str(v), safe='')) for k, v in params.items())
        return 'proxy://do=py' + ('&' + qs if qs else '')

    def _enc(self, url):
        return urllib.parse.quote(base64.b64encode(str(url).encode('utf-8')).decode('utf-8'), safe='')

    def _img_stream(self, data):
        net = getattr(self, 'net', None)
        if net is not None and hasattr(net, 'stream'):
            try:
                def _gen():
                    yield data
                return net.stream(_gen())['stream']
            except Exception:
                pass
        return data

    def _detect_img(self, data):
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return 'image/webp'
        if data[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        if data[:4] == b'\x89PNG':
            return 'image/png'
        if data[:4] in (b'GIF8', b'\x47\x49\x46'):
            return 'image/gif'
        return ''

    def _extract_eps(self, text, vid):
        ep_map = {}
        for sid, nid, name in re.findall(
                r'href=["\']/play/%s/(\d+)/(\d+)\.html["\'][^>]*>(.*?)</a>' % vid,
                text or '', re.S):
            key = (sid, nid)
            label = _clean(name)
            if not label:
                continue
            ep_map.setdefault(key, []).append(label)
        eps = []
        for (sid, nid), labels in ep_map.items():
            label = ''
            for l in labels:
                if re.match(r'^第\d+[话集]', l):
                    label = l
                    break
            if not label:
                label = labels[0]
            if not label:
                label = '第%s集' % nid
            eps.append((int(nid), '%s$%s:%s:%s' % (label, vid, sid, nid)))
        eps.sort(key=lambda e: e[0])
        return [e[1] for e in eps]

    def _pic_proxy(self, url):
        if not url:
            return ''
        url = str(url).strip()
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            url = self.host.rstrip('/') + url
        clean = url.split('#')[0].strip()
        if not clean:
            return ''
        return self._proxy_url({'type': 'img', 'url': self._enc(clean)})

    def _rewrite_m3u8(self, text, base_url):
        if not text:
            return text
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        if '#EXT-X-STREAM-INF' in text:
            return self._rewrite_master_m3u8(text, base_url)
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

    def _rewrite_master_m3u8(self, text, base_url):
        out = []
        for line in text.split('\n'):
            s = line.strip()
            if s and not s.startswith('#'):
                kind = 'm3u8' if (s.endswith('.m3u8') or s.endswith('.m3u')) else 'media'
                out.append(self._proxy_media_url(base_url, s, kind))
            else:
                out.append(self._rewrite_m3u8_tag(line, base_url))
        return '\n'.join(out) + '\n'

    def _rewrite_m3u8_tag(self, line, base_url):
        def replace_uri(m):
            raw = m.group(1)
            kind = 'm3u8' if (raw.endswith('.m3u8') or raw.endswith('.m3u')) else 'media'
            return 'URI="%s"' % self._proxy_media_url(base_url, raw, kind)
        return re.sub(r'URI="([^"]+)"', replace_uri, line)

    def _proxy_media_url(self, base_url, seg, kind='media'):
        abs_url = urllib.parse.urljoin(base_url, seg)
        return self._proxy_url({'type': kind, 'url': self._enc(abs_url)})

    def _m3u8_proxy(self, url):
        if not url:
            return url
        return self._proxy_url({'type': 'm3u8', 'url': self._enc(url)})

    def _do_proxy(self, params):
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                return [404, 'text/plain', '']
        if not isinstance(params, dict):
            return [404, 'text/plain', '']
        t = params.get('type')
        if not t:
            return [404, 'text/plain', 'missing type']
        url = params.get('url', '')
        try:
            url = base64.b64decode(urllib.parse.unquote(url)).decode('utf-8')
        except Exception:
            url = urllib.parse.unquote(url)
        if not url:
            return [404, 'text/plain', 'missing url']
        if t == 'img':
            raw = self._fetch_bytes(url)
            if not raw:
                return [404, 'text/plain', '']
            mime = self._detect_img(raw)
            if mime:
                return [200, mime, self._img_stream(raw), {}]
            return [404, 'text/plain', 'image failed']
        if t == 'm3u8':
            text = self._fetch_text(url)
            if not text:
                return [502, 'text/plain', 'm3u8 fetch failed']
            return [200, 'application/vnd.apple.mpegurl', self._rewrite_m3u8(text, url), {}]
        if t in ('media', 'key'):
            raw = self._fetch_bytes(url)
            if not raw:
                return [502, 'application/octet-stream', '']
            return [200, 'application/octet-stream', self._img_stream(raw), {}]
        return [404, 'text/plain', '']

    def proxy(self, params):
        return self._do_proxy(params)

    def localProxy(self, params):
        return self._do_proxy(params)

    def _cards(self, text):
        out, seen = [], set()
        if not text:
            return out
        pat = r'<a[^>]+href=["\'](?:/detail/(\d+)\.html|/play/(\d+)/\d+/\d+\.html)["\'][^>]*>(.{0,4000}?)(?=<a[^>]+href=["\'](?:/detail/\d+\.html|/play/\d+/\d+/\d+\.html)|$)'
        for m in re.finditer(pat, text, re.S):
            vid = m.group(1) or m.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            chunk = m.group(3)
            title = ''
            tm = re.search(r'(?:title|alt)=["\']([^"\']{1,200})["\']', chunk)
            if tm:
                title = _clean(tm.group(1))
            if not title:
                nm = re.search(r'class=["\'][^"\']*(?:title|name)[^"\']*["\'][^>]*>(.*?)</', chunk, re.S)
                if nm:
                    title = _clean(nm.group(1))
            if not title:
                continue
            pic = ''
            for attr in ('data-src', 'data-original', 'data-lazy', 'src'):
                pm = re.search(attr + r'=["\']([^"\']+\.(?:webp|avif|png|jpe?g)[^"\']*)["\']', chunk, re.I)
                if pm and 'logo' not in pm.group(1):
                    pic = self._pic_proxy(self._abs(pm.group(1)))
                    break
            remarks = ''
            rm = re.search(r'(\d+\s*(?:集|话)|更新至[^<]{1,12}|全\d+集|\d{1,2}月\d{1,2}日)', _clean(chunk))
            if rm:
                remarks = rm.group(1)
            out.append({'vod_id': vid, 'vod_name': title, 'vod_pic': pic,
                        'vod_remarks': remarks})
            if len(out) >= 60:
                break
        return out

    def _page_count(self, text, default=1):
        m = re.search(r'当前\s*\d+\s*/\s*(\d+)\s*页', text or '')
        if m:
            return max(1, int(m.group(1)))
        pages = [int(x) for x in re.findall(r'/page/(\d+)\.html', text or '')]
        return max(pages) if pages else default

    def _extend_val(self, extend, key, default):
        if not isinstance(extend, dict):
            return default
        v = extend.get(key)
        if v is None or v == '' or v == 'all':
            return default
        return v

    def homeContent(self, filter=None):
        text = self._get('/')
        classes = [{'type_id': t, 'type_name': n} for t, n in CATS]
        videos = self._cards(text)
        if not videos:
            videos = self._cards(self._get('/filter/2.html'))
        filters = {}
        for tid, subs in SUBS.items():
            filters[tid] = [{'key': 'type', 'name': '分类', 'init': '',
                             'value': [{'n': n, 'v': v} for v, n in subs]}]
        return {'class': classes, 'list': videos[:30], 'filters': filters}

    def homeVideoContent(self):
        # Use /filter/6.html (短剧) instead of old /filter/2.html (视频)
        videos = self._cards(self._get('/filter/6.html'))
        return {'list': videos[:30]}

    def categoryContent(self, tid=None, pg=1, filter=None, extend=None):
        tid = str(tid or '2')
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        t = self._extend_val(extend, 'type', tid)
        path = '/filter/%s.html' % t if pg == 1 else '/filter/%s/page/%d.html' % (t, pg)
        text = self._get(path)
        videos = self._cards(text)
        return {'list': videos[:30], 'page': pg,
                'pagecount': self._page_count(text, pg), 'limit': 30,
                'total': len(videos)}

    def detailContent(self, ids=None):
        if not ids:
            return {'list': []}
        if isinstance(ids, (list, tuple)):
            id_list = [str(i) for i in ids]
        else:
            id_list = [str(ids)]
        out = []
        for vid_raw in id_list:
            vid = re.sub(r'\D', '', vid_raw)
            text = self._get('/detail/%s.html' % vid)
            title = ''
            tm = re.search(r'<title>(.*?)[\-_|]', text or '', re.S)
            if tm:
                title = _clean(tm.group(1))
            pic = ''
            im = re.search(r'(?:src|data-src)=["\'](https?://[^"\']+/cover(?:\.(?:webp|avif|png|jpe?g))?)', text or '', re.I)
            if im:
                pic = self._pic_proxy(self._abs(im.group(1)))
            if not pic:
                pm = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', text or '')
                if pm:
                    pic = self._pic_proxy(self._abs(pm.group(1)))
            desc = ''
            bm = re.search(r'class=["\']blurb["\'][^>]*>(.*?)</div>', text or '', re.S)
            if bm:
                desc = _clean(bm.group(1))
            if not desc:
                dm = re.search(r'name=["\']description["\'][^>]+content=["\']([^"\']+)', text or '')
                if dm:
                    desc = _clean(dm.group(1))
            eps = self._extract_eps(text, vid)
            if len(eps) <= 1:
                play_eps = self._extract_eps(self._get('/play/%s/1/1.html' % vid), vid)
                if play_eps:
                    eps = play_eps
            if not eps:
                total = 0
                cm = re.search(r'(?:更新至|共|全)\s*(\d+)\s*(?:集|话)', _clean(text))
                if cm:
                    total = int(cm.group(1))
                total = min(max(total, 1), 2000)
                eps = ['第%d集$%s:1:%d' % (i, vid, i) for i in range(1, total + 1)]
            out.append({'vod_id': vid, 'vod_name': title, 'vod_pic': pic,
                        'vod_content': desc, 'vod_play_from': LINE,
                        'vod_play_url': '#'.join(eps)})
        return {'list': out}

    def searchContent(self, key, quick=None, pg='1'):
        key = str(key or '').strip()
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        if not key:
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 30, 'total': 0}
        kw = urllib.parse.quote(key)
        path = '/vod/search/wd/%s.html' % kw if pg == 1 else \
            '/vod/search/page/%d/wd/%s.html' % (pg, kw)
        text = self._get(path)
        videos = self._cards(text)
        return {'list': videos[:30], 'page': pg,
                'pagecount': self._page_count(text, pg), 'limit': 30,
                'total': len(videos)}

    def _play_url_from(self, text):
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', text or '', re.S)
        if not m:
            m = re.search(r'player_aaaa\s*=\s*(\{[^\n]*\})', text or '')
        if m:
            try:
                obj = json.loads(m.group(1))
                url = str(obj.get('url') or '')
                enc = str(obj.get('encrypt') or '0')
                if enc == '1':
                    url = urllib.parse.unquote(url)
                elif enc == '2':
                    url = urllib.parse.unquote(_b64(url))
                if url.startswith('http'):
                    return url
            except Exception:
                pass
        for pat in (r'https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*',
                    r'https?://[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*'):
            mm = re.search(pat, (text or '').replace('\\/', '/'))
            if mm:
                return mm.group(0)
        for blob in re.findall(r'[A-Za-z0-9+/=]{80,}', text or ''):
            dec = _b64(blob)
            mm = re.search(r'https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\'<>]*', dec)
            if mm:
                return mm.group(0)
        return ''

    def playerContent(self, flag=None, id=None, vipFlags=None):
        raw = str(id or '')
        if '$' in raw:
            raw = raw.rsplit('$', 1)[-1]
        if raw.startswith('http'):
            return {'parse': 0, 'url': self._m3u8_proxy(raw),
                    'header': {'User-Agent': UA, 'Referer': self.host + '/'}}
        parts = raw.split(':')
        vid = re.sub(r'\D', '', parts[0]) if parts else ''
        sid = parts[1] if len(parts) > 1 else '1'
        nid = parts[2] if len(parts) > 2 else '1'
        page = '%s/play/%s/%s/%s.html' % (self.host, vid, sid, nid)
        url = ''
        for _ in range(2):
            text = self._get('/play/%s/%s/%s.html' % (vid, sid, nid))
            url = self._play_url_from(text)
            if url:
                break
        if url:
            return {'parse': 0, 'url': self._m3u8_proxy(url),
                    'header': {'User-Agent': UA, 'Referer': page}}
        return {'parse': 1, 'url': page,
                'header': {'User-Agent': UA, 'Referer': self.host + '/'}}

    def liveContent(self, url):
        return ''

    def action(self, action=None):
        return {'msg': ''}

    def isVideoFormat(self, url=None):
        return bool(re.search(r'\.(m3u8|mp4|mkv|flv|ts)(\?|$)', str(url or ''), re.I))

    def manualVideoCheck(self):
        return False
