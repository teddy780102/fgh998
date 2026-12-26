#!/usr/bin/python
# -*- coding: utf-8 -*-
# TVBox / 忘川 Python 源：sosalkino（KVS 站）
# 播放写法参考能播的吃瓜全家桶：iPhone Safari UA + 主站 Referer、
# parse=0 直连、集数 id 存详情页 URL，播放时重新提取新鲜 get_file。
import base64
import html as html_lib
import json
import re
import sys
from urllib.parse import quote, urljoin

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


class Spider(BaseSpider):
    HOST = "https://m1.sosalkino.fit"
    UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
          "Mobile/15E148 Safari/604.1")
    TIMEOUT = 30
    # (路径, 名称)；路径均已实测存在，分页形式 /{路径}/{页码}/
    CATS = [
        ("latest-updates", "最新"),
        ("most-popular", "最热"),
        ("most-popular/today", "今日最热"),
        ("most-popular/week", "本周最热"),
        ("most-popular/month", "本月最热"),
        ("top-rated", "高分"),
        ("top-rated/today", "今日高分"),
        ("categories/4k-porno", "4K"),
        ("categories/anal", "Anal"),
        ("categories/blondinki", "Blondinki"),
        ("categories/aziatki", "Aziatki"),
        ("categories/bdsm", "BDSM"),
        ("categories/casting", "Casting"),
    ]

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = self.HOST
        self.img_proxy = "direct"

    def getName(self):
        return "sosalkino"

    def init(self, extend=""):
        try:
            config = extend if isinstance(extend, dict) else json.loads(extend or "{}")
        except Exception:
            config = {}
        host = str(config.get("host") or config.get("siteUrl") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.host = host
        # 封面路线可切：direct 直连（默认，实测 200 JPEG）/ proxy 本地代理转发
        mode = str(config.get("img_proxy") or "").strip().lower()
        if mode in ("direct", "proxy"):
            self.img_proxy = mode
        return None

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m3u8)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _headers(self, referer=None):
        return {"User-Agent": self.UA, "Referer": (referer or self.host) + "/"
                if not str(referer or "").endswith("/") else referer}

    def _fetch_text(self, url):
        # 宿主 fetch/net 优先（带 DOH/代理/验证凭据），requests/urllib 兜底
        headers = self._headers()
        try:
            rsp = self.fetch(url, headers=headers, timeout=self.TIMEOUT)
            text = getattr(rsp, "text", "") or ""
            if text:
                return text
            content = getattr(rsp, "content", b"") or b""
            if content:
                return content.decode("utf-8", "ignore") if isinstance(content, bytes) else str(content)
        except Exception:
            pass
        try:
            import requests
            r = requests.get(url, headers=headers, timeout=self.TIMEOUT)
            if r.status_code == 200:
                return r.text or ""
        except Exception:
            pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=self.TIMEOUT) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _clean(self, s):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _pic(self, url):
        pic = html_lib.unescape(str(url or "")).strip()
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = self.host + pic
        if pic and self.img_proxy == "proxy":
            try:
                encoded = base64.urlsafe_b64encode(pic.encode("utf-8")).decode("ascii").rstrip("=")
                proxy = self.getProxyUrl() or ""
                if proxy:
                    site_key = str(getattr(self, "siteKey", "") or "")
                    if site_key and "siteKey=" not in proxy:
                        proxy += ("&" if "?" in proxy else "?") + "siteKey=" + quote(site_key, safe="")
                    sep = "&" if "?" in proxy else "?"
                    return "%s%surl=%s&type=img" % (proxy, sep, encoded)
            except Exception:
                pass
        return pic

    def _parse_list(self, page_html):
        items, seen = [], set()
        if not page_html:
            return items
        # 卡片：<a ... href=".../videos/{slug}/"> ... es-thumb_img ... es-duration ... es-title
        for m in re.finditer(
                r'href="(?:https?://[^/"]+)?(/videos/[^"]+/)"(.*?)</a>',
                page_html, re.S):
            path, block = m.group(1), m.group(2)
            if path in seen or "videos_screenshots" not in block:
                continue
            pic_m = re.search(r'(?:src|data-src|data-original)="([^"]*videos_screenshots[^"]+)"', block)
            title_m = re.search(r'class="es-title">\s*(.*?)\s*</p>', block, re.S)
            if not title_m:
                title_m = re.search(r'class="[^"]*title[^"]*">\s*(.*?)\s*</', block, re.S)
            alt_m = re.search(r'alt="([^"]+)"', block)
            title = self._clean(title_m.group(1) if title_m else (alt_m.group(1) if alt_m else ""))
            if not title:
                title = path.strip("/").split("/")[-1].replace("-", " ")
            dur_m = re.search(r'class="(?:es-)?duration">\s*([^<]+)</span>', block)
            seen.add(path)
            items.append({
                "vod_id": self.host + path,
                "vod_name": title,
                "vod_pic": self._pic(pic_m.group(1) if pic_m else ""),
                "vod_remarks": self._clean(dur_m.group(1)) if dur_m else "",
            })
        return items

    def _page_url(self, tid, page):
        tid = str(tid or "latest-updates").strip("/")
        if page <= 1:
            return "%s/%s/" % (self.host, tid)
        return "%s/%s/%d/" % (self.host, tid, page)

    @staticmethod
    def _pg(pg):
        try:
            return max(1, int(pg))
        except Exception:
            return 1

    def homeContent(self, filter=False):
        videos = self._parse_list(self._fetch_text(self.host + "/"))
        result = {
            "class": [{"type_id": tid, "type_name": name} for tid, name in self.CATS],
            "filters": {},
            "list": videos,
        }
        if not videos:
            result["msg"] = "sosalkino 首页空：站点响应慢或线路不通，稍后重试"
        return result

    def homeVideoContent(self):
        return {"list": self._parse_list(self._fetch_text(self.host + "/"))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = self._pg(pg)
        vids = self._parse_list(self._fetch_text(self._page_url(tid, page)))
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": 60,
            "total": 999999 if vids else 0,
        }

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        page = (ids[0] if ids else "") or ""
        if not page:
            return {"list": []}
        if not page.startswith("http"):
            page = urljoin(self.host + "/", page.lstrip("/"))
        page_html = self._fetch_text(page)
        title = page.rstrip("/").split("/")[-1].replace("-", " ").strip() or "视频"
        t = re.search(r'property="og:title"\s+content="([^"]+)"', page_html or "")
        if t:
            title = self._clean(t.group(1)) or title
        pic_m = re.search(r'property="og:image"\s+content="([^"]+)"', page_html or "")
        desc_m = re.search(r'name="description"\s+content="([^"]+)"', page_html or "")
        return {"list": [{
            "vod_id": page,
            "vod_name": title,
            "vod_pic": self._pic(pic_m.group(1) if pic_m else ""),
            "vod_remarks": "",
            "vod_actor": "",
            "vod_content": self._clean(desc_m.group(1))[:300] if desc_m else title,
            "vod_play_from": "sosalkino",
            # 集数 id 只存详情页 URL，播放时重新提取新鲜 get_file
            "vod_play_url": "正片$" + page,
        }]}

    def searchContent(self, key, quick=False, pg="1"):
        key = str(key or "").strip()
        page = self._pg(pg)
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 60, "total": 0}
        url = "%s/search/%s/" % (self.host, quote(key, safe=""))
        if page > 1:
            url += "%d/" % page
        vids = self._parse_list(self._fetch_text(url))
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": 60,
            "total": len(vids),
        }

    def _extract_media(self, page_html):
        """详情页 get_file 档位：排除 preview、按 video_id 过滤本视频、选最高清。
        实测关键：地址必须带 .mp4/ 尾斜杠，无斜杠的 download 版返回 403，
        带斜杠版 Range 请求 206 video/mp4。"""
        text = (page_html or "").replace("\\/", "/").replace("&amp;", "&")
        vid_m = re.search(r'name="video_id"\s+value="(\d+)"', text)
        vid = vid_m.group(1) if vid_m else ""
        cands = []
        for raw in re.findall(r'["\']([^"\']*get_file/[^"\']+\.mp4[^"\']*)["\']', text, re.I):
            url = urljoin(self.host + "/", html_lib.unescape(raw))
            low = url.lower()
            if "preview" in low:
                continue
            if vid and ("/%s/" % vid not in url and "/%s_" % vid not in url):
                continue  # 相关推荐里别的视频的 get_file
            q_m = re.search(r"_(\d+)p\.mp4", low)
            quality = int(q_m.group(1)) if q_m else 0
            # 带尾斜杠的才是可播流地址，排在前面
            slash = 1 if url.split("?")[0].endswith("/") else 0
            if url not in [c[2] for c in cands]:
                cands.append((slash, quality, url))
        if not cands:
            # 兜底：裸 mp4/m3u8
            for raw in re.findall(r'["\'](https?://[^"\']+\.(?:mp4|m3u8)[^"\']*)["\']', text, re.I):
                if "preview" not in raw.lower():
                    cands.append((0, 0, raw))
                    break
        if not cands:
            return ""
        cands.sort(key=lambda c: (-c[0], -c[1]))
        return cands[0][2]

    def playerContent(self, flag, id, vipFlags=None):
        page = str(id or "").strip()
        headers = {"User-Agent": self.UA, "Referer": self.host + "/"}
        if not page:
            return {"parse": 1, "jx": 0, "playUrl": "", "url": self.host + "/", "header": headers}
        if self.isVideoFormat(page) and "get_file" in page:
            return {"parse": 0, "jx": 0, "playUrl": "", "url": page, "header": headers}
        if not page.startswith("http"):
            page = urljoin(self.host + "/", page.lstrip("/"))
        # get_file 的 hash 绑会话：无 Cookie 请求 403，带详情页会话
        # Cookie（PHPSESSID/kt_acctoken）Range 请求 206。必须同会话
        # 抓详情页提取地址，并把 Cookie 放进播放头。
        media, cookie = "", ""
        try:
            import requests
            sess = requests.Session()
            r = sess.get(page, headers=headers, timeout=self.TIMEOUT)
            if r.status_code == 200:
                media = self._extract_media(r.text or "")
                cookie = "; ".join("%s=%s" % (c.name, c.value) for c in sess.cookies)
        except Exception:
            media, cookie = "", ""
        if not media:
            media = self._extract_media(self._fetch_text(page))
        if media:
            play_headers = dict(headers)
            play_headers["Referer"] = page
            if cookie:
                play_headers["Cookie"] = cookie
            return {"parse": 0, "jx": 0, "playUrl": "", "url": media, "header": play_headers}
        return {"parse": 1, "jx": 0, "playUrl": "", "url": page, "header": headers}

    def localProxy(self, param):
        # ext img_proxy=proxy 时封面走这里转发（与列表同一通道）
        try:
            if str(param.get("type") or "") != "img":
                return [404, "text/plain", b""]
            encoded = str(param.get("url") or "")
            if not encoded:
                return [404, "text/plain", b""]
            try:
                padded = encoded + "=" * (-len(encoded) % 4)
                url = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
            except Exception:
                url = encoded
            headers = self._headers()
            headers["Accept"] = "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"
            data = None
            try:
                net = getattr(self, "net", None)
                if net is not None and hasattr(net, "req"):
                    resp = net.req(url, {"headers": headers, "timeout": self.TIMEOUT * 1000,
                                         "cookie": True, "buffer": 3})
                    if isinstance(resp, dict) and resp.get("code") == 200:
                        content = resp.get("content")
                        if isinstance(content, (bytes, bytearray)) and content:
                            data = bytes(content)
                        elif isinstance(content, list) and content:
                            data = bytes(content)
                        elif isinstance(content, str) and content:
                            try:
                                data = base64.b64decode(content)
                            except Exception:
                                data = None
            except Exception:
                data = None
            if not data:
                import requests
                r = requests.get(url, headers=headers, timeout=self.TIMEOUT)
                if r.status_code != 200:
                    return [r.status_code, "text/plain", b""]
                data = r.content
            if data.startswith(b"\x89PNG"):
                ctype = "image/png"
            elif data.startswith(b"RIFF"):
                ctype = "image/webp"
            else:
                ctype = "image/jpeg"
            return [200, ctype, data, {"Content-Type": ctype}]
        except Exception:
            return [404, "text/plain", b""]

    def proxy(self, param):
        return self.localProxy(param)
