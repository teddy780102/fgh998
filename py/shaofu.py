#!/usr/bin/python
# -*- coding: utf-8 -*-
# TVBox / 忘川 Python 源：少妇喝多了（MacCMS，速度优化版：预热+页面缓存）
# 播放写法：iPhone Safari UA + 主站 Referer、parse=0 直连 m3u8、
# 集数 id 存播放页 URL，播放时重新提取 player_data 并按 encrypt 解码。
# 注意：根路径是伪装落地页，内容页直达；分类从页面导航动态解析，
# 只保留本站 /vodtype/{id}.html，自动过滤导航里的外跳广告。
# 域名会轮换时，用 extend 传 {"host": "https://新域名"} 覆盖。
import base64
import gzip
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


class Spider(BaseSpider):
    HOST = "https://sjsfcd6h.shaofu36.xyz"
    UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
          "Mobile/15E148 Safari/604.1")
    TIMEOUT = 8
    # 首页列表取这个分类页（根路径是伪装页，没有内容）
    HOME_TID = "55"
    # 导航解析失败时的兜底分类 (id, 名称)，实测本站 32 个分类
    CATS = [
        ("55", "国产精品"), ("63", "华语精品"), ("58", "黑料吃瓜"),
        ("60", "欧美大屌"), ("57", "动漫禁漫"), ("65", "学生合集"),
        ("64", "乱伦精品"), ("61", "探花约炮"), ("80", "日本有码"),
        ("81", "主播网红"), ("12", "国产视频"), ("20", "中文字幕"),
        ("21", "国产传媒"), ("22", "日本有码"), ("23", "日本无码"),
        ("24", "欧美无码"), ("69", "强奸乱伦"), ("70", "制服诱惑"),
        ("71", "国产主播"), ("72", "激情动漫"), ("25", "明星换脸"),
        ("26", "抖阴视频"), ("88", "女优明星"), ("56", "网曝黑料"),
        ("73", "伦理三级"), ("74", "字幕解说"), ("75", "捆绑调教"),
        ("76", "萝莉少女"), ("77", "极品媚黑"), ("78", "女同性恋"),
        ("84", "网红头条"), ("85", "人妖系列"),
    ]

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = self.HOST
        self.img_proxy = "direct"

    def getName(self):
        return "少妇喝多了"

    def init(self, extend=""):
        try:
            config = extend if isinstance(extend, dict) else json.loads(extend or "{}")
        except Exception:
            config = {}
        host = str(config.get("host") or config.get("siteUrl") or "").strip().rstrip("/")
        if host.startswith(("http://", "https://")):
            self.host = host
        mode = str(config.get("img_proxy") or "").strip().lower()
        if mode in ("direct", "proxy"):
            self.img_proxy = mode
        # 后台预热首页进缓存，不阻塞 init
        try:
            threading.Thread(target=self._prewarm, daemon=True).start()
        except Exception:
            pass
        return None

    def _prewarm(self):
        try:
            self._fetch_text(self._list_url(self.HOME_TID, 1))
        except Exception:
            pass

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m3u8)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------- 工具 ----------
    def _headers(self, referer=None):
        return {"User-Agent": self.UA, "Referer": referer or (self.host + "/")}

    def _fetch_text(self, url):
        # 页面缓存 120 秒（播放页不缓存，保证直链新鲜）；同页并发只请求一次
        lock = getattr(self, "_fetch_lock", None)
        if lock is None:
            lock = self._fetch_lock = threading.Lock()
        with lock:
            return self._fetch_text_locked(url)

    def _fetch_text_locked(self, url):
        cache = getattr(self, "_page_cache", None)
        if cache is None:
            cache = self._page_cache = {}
        use_cache = "/vodplay/" not in url
        if use_cache:
            ent = cache.get(url)
            if ent and time.time() - ent[0] < 120:
                return ent[1]
        text = self._fetch_raw(url)
        if use_cache and text and "<html" in text.lower():
            if len(cache) >= 200:
                cache.clear()
            cache[url] = (time.time(), text)
        return text

    def _decode(self, raw):
        if isinstance(raw, str):
            raw = raw.encode("latin1", "ignore")
        if raw[:2] == b"\x1f\x8b":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return raw.decode("utf-8", "ignore")

    def _fetch_raw(self, url):
        headers = self._headers()
        try:
            rsp = self.fetch(url, headers=headers, timeout=self.TIMEOUT)
            content = getattr(rsp, "content", b"") or b""
            if content:
                text = self._decode(content)
                if "<html" in text.lower():
                    return text
            text = getattr(rsp, "text", "") or ""
            if text and "<html" in text.lower():
                return text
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
                return self._decode(r.read())
        except Exception:
            return ""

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

    def _pic(self, url):
        pic = self._abs(url)
        if pic and self.img_proxy == "proxy":
            try:
                encoded = base64.urlsafe_b64encode(pic.encode("utf-8")).decode("ascii").rstrip("=")
                proxy = self.getProxyUrl() or ""
                if proxy:
                    sep = "&" if "?" in proxy else "?"
                    return "%s%surl=%s&type=img" % (proxy, sep, encoded)
            except Exception:
                pass
        return pic

    @staticmethod
    def _pg(pg):
        try:
            return max(1, int(pg))
        except Exception:
            return 1

    def _page_result(self, vids, page):
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": 20,
            "total": 999999 if vids else 0,
        }

    # ---------- 解析 ----------
    def _parse_cats(self, page_html):
        cats, seen = [], set()
        for tid, name in re.findall(
                r'<a[^>]+href="(?:https?://[^"/]+)?/vodtype/(\d+)\.html"[^>]*>(.*?)</a>',
                page_html or "", re.S):
            name = self._clean(name)
            if not name or tid in seen or name in ("首页", "上一页", "下一页", "尾页"):
                continue
            seen.add(tid)
            cats.append((tid, name))
        return cats or list(self.CATS)

    def _parse_list(self, page_html):
        items, seen = [], {}
        if not page_html:
            return items
        # 卡片是 <a href="/voddetail/{id}.html"> 包封面+标题
        for path, vid, attrs, inner in re.findall(
                r'<a[^>]+href="([^"]*/voddetail/(\d+)\.html)"([^>]*)>(.*?)</a>',
                page_html, re.S):
            img_m = re.search(
                r'<img[^>]+(?:data-original|data-src|data-lazy|src)="([^"]+)"', inner)
            title_m = (re.search(r'title="([^"]*)"', attrs or "")
                       or re.search(r'alt="([^"]*)"', inner))
            title = self._clean(title_m.group(1)) if title_m else ""
            if not title:
                title = self._clean(inner)
            pic = self._pic(img_m.group(1)) if img_m else ""
            if vid in seen:
                old = seen[vid]
                if not old["vod_pic"] and pic:
                    old["vod_pic"] = pic
                if len(title) > len(old["vod_name"]):
                    old["vod_name"] = title
                continue
            item = {
                "vod_id": self._abs(path),
                "vod_name": title or ("video-" + vid),
                "vod_pic": pic,
                "vod_remarks": "",
            }
            seen[vid] = item
            items.append(item)
        return items

    def _list_url(self, tid, page):
        tid = re.sub(r"\D", "", str(tid or self.HOME_TID)) or self.HOME_TID
        if page <= 1:
            return "%s/vodtype/%s.html" % (self.host, tid)
        return "%s/vodtype/%s-%d.html" % (self.host, tid, page)

    def _player_data(self, page_html):
        m = re.search(r"var\s+player_data\s*=\s*(\{)", page_html or "")
        if not m:
            return {}
        start = m.start(1)
        depth, in_str, esc = 0, False, False
        for i in range(start, len(page_html)):
            ch = page_html[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(page_html[start:i + 1])
                    except Exception:
                        return {}
        return {}

    def _decode_url(self, url, encrypt):
        url = str(url or "").strip()
        try:
            encrypt = int(encrypt or 0)
        except Exception:
            encrypt = 0
        try:
            if encrypt == 1:
                url = unquote(url)
            elif encrypt == 2:
                url = unquote(base64.b64decode(url).decode("utf-8", "ignore"))
        except Exception:
            pass
        return url.replace("\\/", "/")

    # ---------- 宿主接口 ----------
    def homeContent(self, filter=False):
        page_html = self._fetch_text(self._list_url(self.HOME_TID, 1))
        videos = self._parse_list(page_html)
        result = {
            "class": [{"type_id": tid, "type_name": name}
                      for tid, name in self._parse_cats(page_html)],
            "filters": {},
            "list": videos,
        }
        if not videos:
            result["msg"] = "少妇喝多了 首页空：站点响应慢、域名已轮换或线路不通，稍后重试"
        return result

    def homeVideoContent(self):
        return {"list": self._parse_list(self._fetch_text(self._list_url(self.HOME_TID, 1)))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = self._pg(pg)
        vids = self._parse_list(self._fetch_text(self._list_url(tid, page)))
        return self._page_result(vids, page)

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        page = self._abs((ids[0] if ids else "") or "")
        if not page:
            return {"list": []}
        page_html = self._fetch_text(page)
        tm = re.search(r"<title>(.*?)</title>", page_html or "", re.S)
        vod_name = ""
        if tm:
            vod_name = self._clean(tm.group(1)).split("详情介绍")[0].strip()
        if not vod_name:
            m = re.search(r"/voddetail/(\d+)", page)
            vod_name = "video-" + (m.group(1) if m else "0")
        pic_m = (re.search(r'(?:property|name)="(?:og:image|twitter:image)"[^>]*content="([^"]+)"',
                           page_html or "")
                 or re.search(r'<img[^>]+(?:data-original|data-src|src)="([^"]*/upload/vod/[^"]+)"',
                              page_html or ""))
        desc_m = re.search(r'name="description"\s+content="([^"]+)"', page_html or "")
        # 播放链接按线路 sid 分组：/vodplay/{id}-{sid}-{nid}.html
        lines, seen = {}, set()
        for play_path, sid, nid in re.findall(
                r'href="([^"]*/vodplay/\d+-(\d+)-(\d+)\.html)"', page_html or ""):
            play_url = self._abs(play_path)
            if play_url in seen:
                continue
            seen.add(play_url)
            lines.setdefault(sid, []).append((int(nid), play_url))
        if not lines:
            m = re.search(r"/voddetail/(\d+)", page)
            if m:
                lines = {"1": [(1, "%s/vodplay/%s-1-1.html" % (self.host, m.group(1)))]}
        play_from, play_url = [], []
        for sid in sorted(lines, key=lambda s: int(s)):
            eps = sorted(lines[sid])
            play_from.append("线路" + sid)
            play_url.append("#".join(
                "%s$%s" % ("正片" if len(eps) == 1 else "第%d集" % nid, url)
                for nid, url in eps))
        return {"list": [{
            "vod_id": page,
            "vod_name": vod_name,
            "vod_pic": self._pic(pic_m.group(1) if pic_m else ""),
            "vod_remarks": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": self._clean(desc_m.group(1))[:300] if desc_m else vod_name,
            "vod_play_from": "$$$".join(play_from),
            # 集数 id 只存播放页 URL，播放时重新提取新鲜 m3u8
            "vod_play_url": "$$$".join(play_url),
        }]}

    def searchContent(self, key, quick=False, pg="1"):
        # 站点搜索当前服务端失效（wd 被吞，恒无结果），先按标准 MacCMS 写法，
        # 站点修好后自动可用；无结果时正常返回空列表。
        key = str(key or "").strip()
        page = self._pg(pg)
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        url = "%s/vodsearch/-------------.html?wd=%s" % (self.host, quote(key, safe=""))
        vids = self._parse_list(self._fetch_text(url))
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": 20,
            "total": len(vids),
        }

    def playerContent(self, flag, id, vipFlags=None):
        page = self._abs(str(id or "").strip())
        headers = self._headers()
        if not page:
            return {"parse": 1, "jx": 0, "playUrl": "", "url": self.host + "/", "header": headers}
        if self.isVideoFormat(page):
            return {"parse": 0, "jx": 0, "playUrl": "", "url": page, "header": headers}
        page_html = self._fetch_text(page)
        data = self._player_data(page_html)
        media = self._decode_url(data.get("url"), data.get("encrypt"))
        if not media:
            m = re.search(r"(https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*)", page_html or "")
            media = m.group(1) if m else ""
        if media:
            play_headers = dict(headers)
            play_headers["Referer"] = page
            return {"parse": 0, "jx": 0, "playUrl": "",
                    "url": self._abs(media), "header": play_headers}
        return {"parse": 1, "jx": 0, "playUrl": "", "url": page, "header": headers}

    def localProxy(self, param):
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
                import requests
                r = requests.get(url, headers=headers, timeout=self.TIMEOUT)
                if r.status_code == 200:
                    data = r.content
            except Exception:
                data = None
            if not data:
                return [404, "text/plain", b""]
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
