#!/usr/bin/python
# -*- coding: utf-8 -*-
# TVBox / 忘川 Python 源：18AV（mjv005.com，简洁派+速度优化最终版）
# 播放写法：桌面 UA（站点按此出 post 列表）+ 主站 Referer、parse=0 直连 m3u8；
# 详情页 mvarr 里的播放 id 是加密的，AES-CBC 解出后拼 play.php 取新鲜直链。
# 年龄门 cookie 固定值直接带请求头；init 后台预热+页面缓存120秒提速。
# 域名轮换时用 extend 传 {"host": "https://新域名"} 覆盖。
import base64
import html as html_lib
import json
import re
import sys
import threading
import time
from urllib.parse import quote, unquote, urljoin

sys.path.append("..")
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def fetch(self, url, headers=None, **kw):
            import urllib.request
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=kw.get("timeout", 30)) as r:
                class R(object):
                    pass
                o = R()
                o.text = r.read().decode("utf-8", "ignore")
                o.content = o.text.encode()
                o.status_code = r.status
                return o

        def getProxyUrl(self):
            return ""

        def log(self, *a):
            print(*a)


# ---------- 纯 Python AES-CBC 解密（宿主无 Crypto 时用，只做解密） ----------
def _gf_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _make_inv_sbox():
    inv = [0] * 256
    for i in range(1, 256):
        for j in range(1, 256):
            if _gf_mul(i, j) == 1:
                inv[i] = j
                break
    sbox = []
    for i in range(256):
        x = inv[i]
        s = x
        for k in range(1, 5):
            s ^= ((x << k) | (x >> (8 - k))) & 0xFF
        sbox.append((s ^ 0x63) & 0xFF)
    inv_sbox = [0] * 256
    for i, v in enumerate(sbox):
        inv_sbox[v] = i
    return sbox, inv_sbox


_SBOX = _INV_SBOX = None  # 懒加载，首次解密时再算
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def _key_expand(key):
    w = list(key)
    for i in range(4, 44):
        t = w[4 * (i - 1):4 * i]
        if i % 4 == 0:
            t = [_SBOX[t[1]] ^ _RCON[i // 4 - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
        w += [w[4 * (i - 4) + j] ^ t[j] for j in range(4)]
    return w


def _aes_cbc_decrypt(data, key, iv):
    global _SBOX, _INV_SBOX
    if _SBOX is None:
        _SBOX, _INV_SBOX = _make_inv_sbox()
    if not data or len(data) % 16 or len(key) != 16:
        return data
    w = _key_expand(key)
    out = bytearray()
    prev = list(iv)
    for off in range(0, len(data), 16):
        block = list(data[off:off + 16])
        s = [block[i] ^ w[160 + i] for i in range(16)]
        for rnd in range(9, 0, -1):
            # InvShiftRows + InvSubBytes（状态下标 i=r+4c）
            s = [_INV_SBOX[s[(i % 4) + 4 * (((i // 4) - (i % 4)) % 4)]] for i in range(16)]
            s = [s[i] ^ w[16 * rnd + i] for i in range(16)]
            # InvMixColumns
            t = [0] * 16
            for c in range(4):
                a = s[4 * c:4 * c + 4]
                t[4 * c] = _gf_mul(a[0], 14) ^ _gf_mul(a[1], 11) ^ _gf_mul(a[2], 13) ^ _gf_mul(a[3], 9)
                t[4 * c + 1] = _gf_mul(a[0], 9) ^ _gf_mul(a[1], 14) ^ _gf_mul(a[2], 11) ^ _gf_mul(a[3], 13)
                t[4 * c + 2] = _gf_mul(a[0], 13) ^ _gf_mul(a[1], 9) ^ _gf_mul(a[2], 14) ^ _gf_mul(a[3], 11)
                t[4 * c + 3] = _gf_mul(a[0], 11) ^ _gf_mul(a[1], 13) ^ _gf_mul(a[2], 9) ^ _gf_mul(a[3], 14)
            s = t
        s = [_INV_SBOX[s[(i % 4) + 4 * (((i // 4) - (i % 4)) % 4)]] for i in range(16)]
        out += bytes(s[i] ^ w[i] ^ prev[i] for i in range(16))
        prev = block
    pad = out[-1]
    return bytes(out[:-pad]) if 1 <= pad <= 16 else bytes(out)


_TYPE_NAMES = {
    "chinese": "中文字幕", "censored": "有码", "uncensored": "无码",
    "reducing-mosaic": "无码破解", "amateurjav": "素人", "animation": "H动画",
    "dt": "国产自拍", "18H": "18H漫画", "cg": "写真图集", "cwp": "国产写真",
    "novel": "小说",
}
_RATIOS = {
    "chinese": 1.49, "censored": 1.49, "uncensored": 1.78,
    "reducing-mosaic": 1.78, "amateurjav": 1.78, "animation": 0.72,
    "dt": 1.33, "18H": 2.34, "doujin": 2.34, "cg": 1.37, "cwp": 1.5,
    "novel": 2.5,
}


# 筛选器：分类 -> (组名, [(选项名, sub 路径), ...])，sub 拼 /zh/{sub}/{page}.html
_FILTERS = {
    "chinese_random/all": ("中文字幕", [
        ("随机", "chinese_randomall/all"),
        ("类别清单", "chinese_categorylist/list"),
    ]),
    "uncensored_random/all": ("厂商", [
        ("一本道(1pondo)", "uncensored_makersr/32/一本道(1pondo)"),
        ("カリビアンコム(Caribbeancom)", "uncensored_makersr/30/カリビアンコム(Caribbeancom)"),
        ("カリビアンコムPPV", "uncensored_makersr/40/カリビアンコムPPV(Caribbeancompr)"),
        ("天然むすめ(10musume)", "uncensored_makersr/31/天然むすめ(10musume)"),
        ("HEYZO", "uncensored_makersr/17/HEYZO"),
        ("東京熱(Tokyo Hot)", "uncensored_makersr/29/東京熱(Tokyo Hot)"),
        ("ガチん娘！(Gachinco)", "uncensored_makersr/35/ガチん娘！(Gachinco)"),
        ("パコパコママ(pacopacomama)", "uncensored_makersr/36/パコパコママ(pacopacomama)"),
        ("エッチな4610", "uncensored_makersr/34/エッチな4610"),
        ("人妻斬り0930", "uncensored_makersr/38/人妻斬り0930"),
        ("エッチな0930", "uncensored_makersr/39/エッチな0930"),
        ("トリプルエックス(XXX-AV)", "uncensored_makersr/126/トリプルエックス (XXX-AV)"),
    ]),
    "animation_random/all": ("动漫", [
        ("H有码动画", "CensoredAnimation_random/all"),
        ("H无码动画", "UncensoredAnimation_random/all"),
        ("H_3D动画", "tdAnimation_random/all"),
    ]),
    "18H_random/all": ("漫画", [("短篇同人", "doujin_random/all")]),
    "cg_random/all": ("系列", [
        (n, "cg_search/all/" + n) for n in [
            "Bejean On Line", "Bomb.tv", "DGC", "Graphis Gals",
            "Graphis Hatsunugi", "image.tv", "Sabra.net", "S-Cute",
            "X-City", "YS Web",
        ]
    ]),
    "cwp_random/all": ("系列", [
        (n, "cwp_search/all/" + n) for n in [
            "3AGirl AAA女郎", "ROSI寫真", "RU1MM 如壹寫真", "DISI第四印象",
        ]
    ]),
    "novel_random/all": ("主题", [
        (n, "novel_search/all/" + n) for n in [
            "學生校園", "職場激情", "經驗故事", "暴力虐待", "不倫戀情",
            "群體換伴", "人妻熟女", "科學幻想", "其他故事", "玄幻仙俠",
            "動漫修改", "長篇連載",
        ]
    ]),
}


def _is_novel(t):
    return str(t or "").startswith("novel")


def _is_image(t):
    return str(t or "").startswith(("18H", "doujin", "cg", "cwp"))


class Spider(BaseSpider):
    HOST = "https://mjv005.com"
    # 备用镜像：主域名被跳转/无响应时自动切换
    HOSTS = ["https://mjv005.com"]
    UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    TIMEOUT = 30
    AGE_PATH = "/zh/chinese_IamOverEighteenYearsOld/19/index.html"
    FALLBACK_PIC = "https://mjv011.com/images/1v.jpg"
    # (分类路径, 名称)
    CATS = [
        ("chinese_random/all", "中文字幕"),
        ("censored_random/all", "有码"),
        ("uncensored_random/all", "无码"),
        ("reducing-mosaic_random/all", "无码破解"),
        ("amateurjav_random/all", "素人"),
        ("animation_random/all", "H动画"),
        ("dt_random/all", "国产自拍"),
        ("18H_random/all", "18H漫画"),
        ("cg_random/all", "写真图集"),
        ("cwp_random/all", "国产写真"),
        ("novel_random/all", "小说"),
    ]

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = self.HOST
        self._session = None

    def getName(self):
        return "18AV"

    def init(self, extend=""):
        try:
            config = extend if isinstance(extend, dict) else json.loads(extend or "{}")
        except Exception:
            config = {}
        if not isinstance(config, dict):
            config = {}
        host = str(config.get("host") or config.get("siteUrl") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.host = host
        # 后台预热首页进缓存，不阻塞 init
        try:
            threading.Thread(target=self._prewarm, daemon=True).start()
        except Exception:
            pass
        return None

    def _prewarm(self):
        try:
            self._fetch_text(self._cat_url(self.CATS[0][0], 1))
        except Exception:
            pass

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m3u8|ts)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------- 工具 ----------
    def _headers(self, referer=None):
        return {
            "User-Agent": self.UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": referer or (self.host + "/"),
            # 年龄门 cookie 是固定值，直接带上，不依赖宿主保存 cookie
            "Cookie": "YES_Eighteen=IamOverEighteenYearsOld",
        }

    def _raw_fetch(self, url):
        # 忘川优先宿主 fetch（吃宿主 DOH 设置），其次 DOH 直连 IP 绕电信封锁，
        # 再 net.req/requests/urllib。哪条路拿到真内容就记住它，只走那条。
        methods = [self._try_fetch, self._try_requests,
                   self._try_urllib]
        known = getattr(self, "_method", None)
        if known is not None:
            methods = [known] + [m for m in methods if m is not known]
        candidates = []
        for method in methods:
            try:
                text = method(url)
            except Exception:
                text = ""
            if not text:
                continue
            candidates.append(text)
            if not self._blocked(text):
                self._method = method
                return text
        return max(candidates, key=len) if candidates else ""

    def _doh_ips(self, domain):
        # 用腾讯/阿里 DOH 解析真实 IP，绕开电信 DNS 污染
        cache = getattr(self, "_ip_cache", None)
        if cache is None:
            cache = self._ip_cache = {}
        if domain in cache:
            return cache[domain]
        import urllib.request
        ips = []
        for doh in ("https://doh.pub/dns-query", "https://dns.alidns.com/resolve"):
            try:
                req = urllib.request.Request(
                    "%s?name=%s&type=A" % (doh, domain),
                    headers={"Accept": "application/dns-json",
                             "User-Agent": self.UA})
                with urllib.request.urlopen(req, timeout=8) as r:
                    data = json.loads(r.read().decode("utf-8", "ignore"))
                ips = [a["data"] for a in data.get("Answer", [])
                       if a.get("type") == 1 and a.get("data")]
                if ips:
                    break
            except Exception:
                continue
        cache[domain] = ips
        return ips

    def _try_doh(self, url):
        # DOH 解析出 IP 后直连 IP + Host 头，走 http 明文，
        # 不暴露 SNI、不用本地 DNS，专绕电信封锁。
        import gzip
        import http.client
        from urllib.parse import urlparse
        u = urlparse(url)
        domain = u.hostname or ""
        if not domain:
            return ""
        path = u.path or "/"
        if u.query:
            path += "?" + u.query
        cookies = getattr(self, "_doh_cookies", None)
        if cookies is None:
            cookies = self._doh_cookies = {}
        for ip in self._doh_ips(domain):
            for _ in range(4):  # 跟随同站跳转（含 https->http 降级重试）
                try:
                    headers = self._headers()
                    headers["Host"] = domain
                    headers["Accept-Encoding"] = "gzip"
                    if cookies:
                        headers["Cookie"] = "; ".join(
                            "%s=%s" % kv for kv in cookies.items())
                    conn = http.client.HTTPConnection(ip, 80, timeout=8)
                    conn.request("GET", path, headers=headers)
                    r = conn.getresponse()
                    raw = r.read()
                    for k, v in r.getheaders():
                        if k.lower() == "set-cookie":
                            pair = v.split(";", 1)[0]
                            if "=" in pair:
                                ck, cv = pair.split("=", 1)
                                cookies[ck.strip()] = cv.strip()
                    if r.status in (301, 302, 303, 307, 308):
                        loc = r.getheader("Location") or ""
                        conn.close()
                        if not loc:
                            break
                        lu = urlparse(urljoin(url, loc))
                        if lu.hostname and lu.hostname != domain:
                            return ""  # 跳站外（如 stripchat），判失败
                        path = lu.path or "/"
                        if lu.query:
                            path += "?" + lu.query
                        continue
                    conn.close()
                    if r.status != 200 or not raw:
                        break
                    if (r.getheader("Content-Encoding") or "").lower() == "gzip":
                        raw = gzip.decompress(raw)
                    return raw.decode("utf-8", "ignore")
                except Exception:
                    break
        return ""

    def _try_net(self, url):
        net = getattr(self, "net", None)
        if net is None or not hasattr(net, "req"):
            return ""
        resp = net.req(url, {
            "headers": self._headers(),
            "timeout": 8000,
            "buffer": 3,
            "cookie": True,
        })
        if isinstance(resp, dict) and not resp.get("error"):
            raw = resp.get("content", b"") or b""
            if isinstance(raw, bytes):
                return raw.decode("utf-8", "ignore")
            return str(raw or "")
        return ""

    def _try_fetch(self, url):
        rsp = self.fetch(url, headers=self._headers(), timeout=8)
        text = getattr(rsp, "text", "") or ""
        if text:
            return text
        content = getattr(rsp, "content", b"") or b""
        if content:
            return content.decode("utf-8", "ignore") if isinstance(content, bytes) else str(content)
        return ""

    def _try_requests(self, url):
        import requests
        if self._session is None:
            self._session = requests.Session()
        r = self._session.get(url, headers=self._headers(), timeout=8)
        return r.text or "" if r.status_code == 200 else ""

    def _try_urllib(self, url):
        import http.cookiejar
        import urllib.request
        if getattr(self, "_opener", None) is None:
            self._opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        req = urllib.request.Request(url, headers=self._headers())
        with self._opener.open(req, timeout=8) as r:
            return r.read().decode("utf-8", "ignore")

    def _blocked(self, text):
        # 跳转页/地址发布页/年龄门都算没拿到真内容，继续换通道/镜像
        if not text:
            return True
        low = text.lower()
        if "stripchat" in low:
            return True
        if "地址发布页" in text or "地址發布頁" in text \
                or "发布页网址" in text:
            return True
        return len(text) < 3000 and ("同意" in text or "IamOverEighteenYearsOld" in text)

    def _fetch_once(self, url):
        return self._raw_fetch(url)

    def _fetch_text(self, url):
        # 页面缓存 120 秒（播放直链不缓存，保证新鲜）
        cache = getattr(self, "_page_cache", None)
        if cache is None:
            cache = self._page_cache = {}
        use_cache = "play.php" not in url
        if use_cache:
            ent = cache.get(url)
            if ent and time.time() - ent[0] < 120:
                return ent[1]
        text = self._fetch_once(url)
        if use_cache and text and not self._blocked(text):
            if len(cache) >= 200:
                cache.clear()
            cache[url] = (time.time(), text)
        return text

    def _clean(self, s):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _abs(self, url):
        url = html_lib.unescape(str(url or "")).strip()
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.host + url
        if url and not url.startswith("http"):
            return urljoin(self.host + "/", url)
        return url

    @staticmethod
    def _pg(pg):
        try:
            return max(1, int(pg))
        except Exception:
            return 1

    # ---------- 解析 ----------
    def _parse_list(self, page_html, tid=""):
        items = []
        if not page_html:
            return items
        if _is_novel(tid):
            for href, title in re.findall(
                    r"<div class='post'>\s*<div class='con'>\s*<h3[^>]*>"
                    r"<a[^>]*href=\"([^\"]+)\"[^>]*>([^<]+)</a></h3>", page_html):
                m = re.search(r"/([^/]+)_content/(\d+)/([^/]+)\.html", href)
                if m:
                    items.append({
                        "vod_id": "%s#%s#%s" % m.groups(),
                        "vod_name": self._clean(title),
                        "vod_pic": self.FALLBACK_PIC,
                        "vod_remarks": "",
                        "style": {"type": "rect", "ratio": 2.5},
                    })
            return items
        for part in page_html.split("<div class='post")[1:]:
            m = re.search(r'href="([^"]+_content/\d+/[^"/]+\.html)"', part)
            if not m:
                continue
            mm = re.search(r"/([^/]+)_content/(\d+)/([^/]+)\.html", m.group(1))
            mt = re.search(r"<h3[^>]*>\s*<a[^>]*>([^<]+)</a>", part)
            if not mm or not mt:
                continue
            ctype = mm.group(1)
            pic_m = (re.search(r"<img[^>]*src='([^']+)'", part)
                     or re.search(r'<img[^>]*src="([^"]+)"', part))
            date_m = re.search(r"<div class='meta'>([^<]*)</div>", part)
            items.append({
                "vod_id": "%s#%s#%s" % mm.groups(),
                "vod_name": self._clean(mt.group(1)),
                "vod_pic": self._abs(pic_m.group(1)) if pic_m else "",
                "vod_remarks": self._clean(date_m.group(1)) if date_m else "",
                "style": {"type": "rect", "ratio": _RATIOS.get(ctype, 1.49)},
            })
        if items:
            return items
        # 兜底：页面结构变了时按详情链接扫，标题取链接文本/附近 h3，图取附近 img
        seen = set()
        for m in re.finditer(
                r"<a[^>]+href=[\"']([^\"']*/([^/]+)_content/(\d+)/([^/]+)\.html)[\"'][^>]*>(.*?)</a>",
                page_html, re.S):
            ctype, num, slug = m.group(2), m.group(3), m.group(4)
            vid = "%s#%s#%s" % (ctype, num, slug)
            if vid in seen:
                continue
            window = page_html[max(0, m.start() - 600):m.end() + 600]
            title = self._clean(m.group(5))
            if not title or len(title) < 2:
                tm = re.search(r"<h3[^>]*>\s*<a[^>]*>([^<]+)</a>", window)
                title = self._clean(tm.group(1)) if tm else ""
            if not title:
                continue
            pic_m = re.search(r"<img[^>]+(?:data-original|data-src|src)=[\"']([^\"']+)[\"']", window)
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._abs(pic_m.group(1)) if pic_m else "",
                "vod_remarks": "",
                "style": {"type": "rect", "ratio": _RATIOS.get(ctype, 1.49)},
            })
        return items

    def _cat_url(self, tid, page):
        tid = str(tid or self.CATS[0][0]).strip("/")
        if page <= 1:
            return "%s/zh/%s/index.html" % (self.host, tid)
        return "%s/zh/%s/index_%d.html" % (self.host, tid, page)

    def _detail_url(self, ctype, num, slug):
        return "%s/zh/%s_content/%s/%s.html" % (self.host, ctype, num, slug)

    def _title_cover(self, page_html):
        m = re.search(r"<h1[^>]*>(.*?)</h1>", page_html, re.S)
        title = self._clean(m.group(1)) if m else ""
        if not title:
            m = re.search(r"<title>([^<]+)</title>", page_html)
            title = self._clean(m.group(1)) if m else ""
        cover = ""
        for pat in (r'"thumbnailUrl"\s*:\s*"([^"]+)"',
                    r'<meta[^>]*property="og:image"[^>]*content="([^"]+)"',
                    r"<div class='post'>.*?<img[^>]*src='([^']+)'"):
            m = re.search(pat, page_html, re.S)
            if m:
                cover = self._abs(m.group(1))
                break
        desc_m = re.search(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', page_html)
        desc = ""
        if desc_m:
            try:
                desc = json.loads('"' + desc_m.group(1) + '"')
            except Exception:
                desc = desc_m.group(1)
        return title, cover or self.FALLBACK_PIC, self._clean(desc)

    def _decrypt_id(self, enc, xor_key, base, aes_key, aes_iv):
        try:
            sep = chr(base + 97)
            s1 = "".join(chr(int(p, base) ^ xor_key) for p in enc.split(sep) if p)
            plain = _aes_cbc_decrypt(base64.b64decode(s1),
                                     aes_key.encode(), aes_iv.encode())
            return plain.decode("utf-8")
        except Exception:
            return ""

    # ---------- 宿主接口 ----------
    def homeContent(self, filter=False):
        filters = {}
        for tid, (group, opts) in _FILTERS.items():
            filters[tid] = [{
                "key": "sub",
                "name": group,
                "init": "",
                "value": [{"n": "全部", "v": ""}]
                         + [{"n": n, "v": v} for n, v in opts],
            }]
        return {
            "class": [{"type_id": tid, "type_name": name} for tid, name in self.CATS],
            "filters": filters,
        }

    def homeVideoContent(self):
        vids = self._parse_list(
            self._fetch_text(self._cat_url(self.CATS[0][0], 1)), self.CATS[0][0])
        return {"list": vids}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = self._pg(pg)
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        if not isinstance(extend, dict):
            extend = {}
        # 中文字幕分类清单走 folder 模式
        if isinstance(extend, dict) and extend.get("sub") == "chinese_categorylist/list":
            return self._category_folder()
        if "@" in str(tid):
            return self._folder_detail(str(tid), page)
        if isinstance(extend, dict) and extend.get("sub"):
            sub = quote(unquote(str(extend["sub"])), safe="/()")
            url = "%s/zh/%s/%d.html" % (self.host, sub, page)
            parse_tid = sub
        else:
            url = self._cat_url(tid, page)
            parse_tid = tid
        text = self._fetch_text(url)
        vids = self._parse_list(text, parse_tid)
        result = {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": len(vids) or 20,
            "total": 999999 if vids else 0,
        }
        if not vids:
            if "地址发布页" in (text or "") or "mm18news" in (text or "").lower():
                result["msg"] = "站点只给地址发布页：当前出口 IP 被识别为受限地区，换节点或开全局代理"
            elif "stripchat" in (text or "").lower():
                result["msg"] = "域名已被站点跳转（地区/IP 拦截），换镜像域名后用 extend 传 host"
            elif not text:
                result["msg"] = "站点无响应：域名可能已轮换或线路不通"
            else:
                result["msg"] = "列表解析为空：年龄门 cookie 未生效或页面结构已变"
        return result

    def _category_folder(self):
        page_html = self._fetch_text(
            self.host + "/zh/chinese_categorylist/list/index.html")
        lst = []
        for path, name in re.findall(
                r"<a[^>]+href=[\"']([^\"']*chinese_category/\d+/[^\"'/]+/[^\"']*)[\"'][^>]*>([^<]+)</a>",
                page_html or "", re.I):
            if path.startswith(self.host):
                path = path[len(self.host):]
            lst.append({
                "vod_id": path + "@",
                "vod_name": self._clean(name),
                "vod_pic": self.FALLBACK_PIC,
                "vod_tag": "folder",
                "vod_remarks": "分类",
                "style": {"type": "rect", "ratio": 2.5},
            })
        return {"list": lst, "page": 1, "pagecount": 1,
                "limit": len(lst) or 20, "total": len(lst)}

    def _folder_detail(self, tid, page):
        path = tid.replace("@", "")
        url = self.host + path
        if re.search(r"/\d+\.html$", url):
            url = re.sub(r"/\d+\.html$", "/%d.html" % page, url)
        else:
            url = url.rstrip("/") + ("/index.html" if page <= 1 else "/index_%d.html" % page)
        vids = self._parse_list(self._fetch_text(quote(url, safe="/:")), "chinese_category")
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": len(vids) or 20,
            "total": 999999 if vids else 0,
        }

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        vods = []
        for vid in ids or []:
            vod = self._detail(str(vid or ""))
            if vod:
                vods.append(vod)
        if not vods:
            return {"list": [], "msg": "未找到该影片"}
        return {"list": vods}

    def _detail(self, vid):
        parts = vid.split("#", 2)
        if len(parts) != 3 or not all(parts):
            return None
        ctype, num, slug = parts
        page_html = self._fetch_text(self._detail_url(ctype, num, slug))
        if not page_html:
            return None
        title, cover, desc = self._title_cover(page_html)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            "type_name": _TYPE_NAMES.get(ctype, ctype),
            "vod_actor": "",
            "vod_director": "",
            "vod_content": desc or title,
            "vod_remarks": "",
            "vod_play_from": "18AV",
            "style": {"type": "rect", "ratio": _RATIOS.get(ctype, 1.49)},
        }
        if _is_novel(ctype):
            m = (re.search(r"id=['\"]novel_content_txtsize['\"][^>]*>(.*?)</div>",
                           page_html, re.S)
                 or re.search(r"<span class='content_18h_wpcg'>([\s\S]*?)</span>\s*<div class='contents'",
                              page_html))
            content = self._clean(m.group(1)) if m else ""
            content = re.sub(r"\s+", " ", content.replace("&nbsp;", " ")).strip()[:3000]
            payload = json.dumps(
                {"title": title.replace("$", "＄").replace("#", "＃"),
                 "content": content.replace("$", "＄").replace("#", "＃")},
                ensure_ascii=False)
            vod["vod_play_url"] = "阅读$novel://" + payload
            vod["vod_tag"] = "text"
            vod["vod_player"] = "书"
            return vod
        if _is_image(ctype):
            imgs, seen = [], set()
            for img in re.findall(
                    r"src=['\"]([^'\"]*eemmhh0[12]\.com/[^'\"]+\.(?:jpg|png|webp))['\"]",
                    page_html, re.I):
                if img not in seen:
                    seen.add(img)
                    imgs.append(img)
            if not imgs:
                return None
            vod["vod_pic"] = vod["vod_bg"] = cover if cover != self.FALLBACK_PIC else imgs[0]
            vod["vod_remarks"] = "%dP" % len(imgs)
            vod["vod_play_url"] = "查看$pics://" + "&&".join(imgs)
            vod["vod_tag"] = "image"
            vod["vod_player"] = "画"
            return vod
        # 视频：解 mvarr 里的加密播放 id
        def grab(pat):
            m = re.search(pat, page_html)
            return m.group(1) if m else ""
        hade = grab(r"hadeedg252=(\d+)")
        hcde = grab(r"hcdeedg252=(\d+)")
        aes_key = grab(r"var argdeqweqweqwe = '([^']+)'")
        aes_iv = grab(r"var hdddedg252 = '([^']+)'")
        mm = re.search(r"mvarr\['10_1'\]=(\[.*?\]);", page_html, re.S)
        if not (hade and hcde and aes_key and aes_iv and mm):
            return None
        urls = []
        for enc in re.findall(r"\['[^']*','([^']*)','[^']*','([^']*)','[^']*','[^']*'\]",
                              mm.group(1)):
            enc_id, prefix = enc
            if not enc_id or not prefix:
                continue
            pid = self._decrypt_id(enc_id, int(hade), int(hcde), aes_key, aes_iv)
            if not pid:
                continue
            for res in ("1080", "720", "480"):
                urls.append("%sP$%s|%s|%s|%s" % (res, num, slug, pid, res))
        if not urls:
            return None
        vod["vod_play_url"] = "#".join(urls)
        return vod

    def searchContent(self, key, quick=False, pg="1"):
        key = str(key or "").strip()
        page = self._pg(pg)
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        url = "%s/zh/chinese_search/all/%s/%d.html" % (
            self.host, quote(key, safe=""), page)
        vids = self._parse_list(self._fetch_text(url))
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": len(vids) or 20,
            "total": len(vids),
        }

    def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or "").strip()
        if pid.startswith("novel://"):
            return {"parse": 0, "url": pid, "header": {}, "vod_player": "书"}
        if pid.startswith("pics://"):
            return {"parse": 0, "playUrl": "", "url": pid, "header": self._headers()}
        parts = pid.split("|", 3)
        if len(parts) != 4:
            return {"parse": 0, "msg": "无效的播放标识", "header": {}}
        _num, _slug, play_id, res = parts
        url = "%s/js/player/play.php?numresolution=%s&lo=on&id=%s" % (
            self.host, res, play_id)
        text = self._fetch_text(url)
        m3u8 = ""
        mm = re.search(r"videoSources\s*=\s*(\[.*?\]);", text or "", re.S)
        if mm:
            sources = re.findall(r"src:\s*'([^']+)'[^}]*?size:\s*(\d+)", mm.group(1), re.S)
            for u, size in sources:
                if size == res:
                    m3u8 = u
                    break
            if not m3u8 and sources:
                m3u8 = sources[0][0]
        if not m3u8:
            mm = re.search(r"https?://[^\s\"<>']+?\.m3u8[^\s\"<>']*", text or "")
            m3u8 = mm.group(0) if mm else ""
        if not m3u8:
            return {"parse": 0, "msg": "播放解析失败：未找到播放地址", "header": {}}
        result = {
            "parse": 0,
            "jx": 0,
            "playUrl": "",
            "url": m3u8,
            "header": {"User-Agent": self.UA, "Referer": self.host + "/"},
        }
        if not self.isVideoFormat(m3u8):
            result["format"] = "hls"
        return result

    def proxy(self, param):
        return [404, "text/plain; charset=utf-8", b"Proxy not configured", {}]
