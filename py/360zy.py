#!/usr/bin/python
# -*- coding: utf-8 -*-
# TVBox / 忘川 Python 源：360zy（MacCMS / 海洋CMS 资源站）
# 结构照模板：class Spider(BaseSpider)，方法齐全。
# 取数走站内 JSON 接口（/api.php/provide/vod/），接口拿不到时回退 HTML 解析；
# 播放直连 m3u8（parse=0），头里带 iPhone Safari UA 和主站 Referer。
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
    HOST = "https://360zy.com"
    API = "/api.php/provide/vod/"
    UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
          "Mobile/15E148 Safari/604.1")
    TIMEOUT = 30
    # (分类 id, 名称)，均用接口实测有内容的分类
    CATS = [
        ("6", "动作片"),
        ("7", "喜剧片"),
        ("8", "爱情片"),
        ("9", "科幻片"),
        ("10", "恐怖片"),
        ("11", "剧情片"),
        ("12", "战争片"),
        ("20", "惊悚片"),
        ("22", "古装片"),
        ("23", "历史片"),
        ("24", "悬疑片"),
        ("25", "犯罪片"),
        ("45", "西部片"),
        ("26", "灾难片"),
        ("21", "家庭篇"),
        ("27", "纪录片"),
        ("28", "短片"),
        ("13", "国产剧"),
        ("14", "香港剧"),
        ("15", "韩国剧"),
        ("16", "欧美剧"),
        ("30", "台湾剧"),
        ("31", "日本剧"),
        ("32", "海外剧"),
        ("33", "泰国剧"),
        ("34", "大陆综艺"),
        ("35", "港台综艺"),
        ("36", "日韩综艺"),
        ("37", "欧美综艺"),
        ("38", "国产动漫"),
        ("40", "日韩动漫"),
        ("39", "欧美动漫"),
        ("29", "动画片"),
        ("46", "爽文短剧"),
        ("47", "现代都市"),
        ("49", "年代穿越"),
        ("50", "古装仙侠"),
        ("52", "女频恋爱"),
        ("53", "成长逆袭"),
        ("48", "脑洞悬疑"),
        ("5", "伦理片"),
        ("18", "NBA"),
        ("41", "足球"),
    ]

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = self.HOST
        self.img_proxy = "direct"

    def getName(self):
        return "360zy"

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
        return None

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m3u8)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------- 网络 / 工具 ----------

    def _headers(self, referer=None):
        ref = referer or (self.host + "/")
        return {"User-Agent": self.UA, "Referer": ref}

    def _fetch_text(self, url):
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

    def _api_json(self, params):
        query = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in params.items())
        text = self._fetch_text(self.host + self.API + "?" + query)
        if not text:
            return {}
        try:
            data = json.loads(text)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _clean(self, s):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", str(s or ""))).strip()

    def _pic(self, url):
        pic = html_lib.unescape(str(url or "")).strip()
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = self.host + pic
        elif pic and not pic.startswith("http"):
            pic = urljoin(self.host + "/", pic)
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

    @staticmethod
    def _pg(pg):
        try:
            return max(1, int(pg))
        except Exception:
            return 1

    def _from_api_item(self, v):
        vid = str(v.get("vod_id") or "")
        return {
            "vod_id": vid,
            "vod_name": str(v.get("vod_name") or ("video-" + vid)),
            "vod_pic": self._pic(v.get("vod_pic") or ""),
            "vod_remarks": str(v.get("vod_remarks") or ""),
        }

    # ---------- HTML 兜底解析 ----------

    def _parse_home_html(self, page_html):
        items, seen = [], set()
        for m in re.finditer(r'href="(/voddetail/(\d+)\.html)"[^>]*>([^<]{1,80})<', page_html or ""):
            path, vid, name = m.group(1), m.group(2), self._clean(m.group(3))
            if vid in seen:
                continue
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": name or ("video-" + vid),
                "vod_pic": "",
                "vod_remarks": "",
            })
        return items

    def _parse_type_html(self, page_html):
        items, seen = [], set()
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page_html or "", re.S):
            m = re.search(r'href="/voddetail/(\d+)\.html"[^>]*>([^<]+)<', tr)
            if not m:
                continue
            vid, name = m.group(1), self._clean(m.group(2))
            if vid in seen:
                continue
            seen.add(vid)
            bm = re.search(r'class="badge[^"]*"[^>]*>([^<]+)<', tr)
            tm = re.search(r'class="tdtime"[^>]*>\s*<font[^>]*>([^<]+)</font>', tr)
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": "",
                "vod_remarks": self._clean(bm.group(1)) if bm else (self._clean(tm.group(1))[:10] if tm else ""),
            })
        return items

    # ---------- 内容 ----------

    def homeContent(self, filter=False):
        videos = []
        data = self._api_json({"ac": "videolist", "pg": 1, "limit": 20})
        for v in (data.get("list") or []):
            try:
                videos.append(self._from_api_item(v))
            except Exception:
                continue
        if not videos:
            videos = self._parse_home_html(self._fetch_text(self.host + "/"))
        result = {
            "class": [{"type_id": tid, "type_name": name} for tid, name in self.CATS],
            "filters": {},
            "list": videos,
        }
        if not videos:
            result["msg"] = "360zy 首页空：站点响应慢或线路不通，稍后重试"
        return result

    def homeVideoContent(self):
        data = self._api_json({"ac": "videolist", "pg": 1, "limit": 20})
        vids = []
        for v in (data.get("list") or []):
            try:
                vids.append(self._from_api_item(v))
            except Exception:
                continue
        if not vids:
            vids = self._parse_home_html(self._fetch_text(self.host + "/"))
        return {"list": vids}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = self._pg(pg)
        tid = str(tid or self.CATS[0][0]).strip()
        data = self._api_json({"ac": "videolist", "t": tid, "pg": page, "limit": 20})
        vids = []
        for v in (data.get("list") or []):
            try:
                vids.append(self._from_api_item(v))
            except Exception:
                continue
        pagecount = page + 1
        try:
            pc = int(data.get("pagecount") or 0)
            if pc > 0:
                pagecount = pc
        except Exception:
            pass
        if not vids:
            url = "%s/vodtype/%s-%d.html" % (self.host, tid, page) if page > 1 else "%s/vodtype/%s.html" % (self.host, tid)
            vids = self._parse_type_html(self._fetch_text(url))
            pagecount = page + 1 if vids else page
        return {
            "list": vids,
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": 999999 if vids else 0,
        }

    def searchContent(self, key, quick=False, pg="1"):
        key = str(key or "").strip()
        page = self._pg(pg)
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        data = self._api_json({"ac": "videolist", "wd": key, "pg": page, "limit": 20})
        vids = []
        for v in (data.get("list") or []):
            try:
                vids.append(self._from_api_item(v))
            except Exception:
                continue
        pagecount = page + 1
        try:
            pc = int(data.get("pagecount") or 0)
            if pc > 0:
                pagecount = pc
        except Exception:
            pass
        return {
            "list": vids,
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": len(vids) if not data.get("total") else int(data.get("total") or len(vids)),
        }

    def _vid_from_ids(self, ids):
        if isinstance(ids, (list, tuple)):
            raw = str(ids[0]) if ids else ""
        else:
            raw = str(ids or "")
        raw = raw.strip()
        m = re.search(r"(?:voddetail/|/id/|vod_id=)?(\d{2,})", raw)
        if m:
            return m.group(1)
        return raw if raw.isdigit() else ""

    def detailContent(self, ids):
        vid = self._vid_from_ids(ids)
        if not vid:
            return {"list": []}
        data = self._api_json({"ac": "videolist", "ids": vid})
        items = data.get("list") or []
        if items:
            v = items[0]
            froms = [s.strip() for s in str(v.get("vod_play_from") or "360zy").split("$$$") if s.strip()]
            urls = [s.strip() for s in str(v.get("vod_play_url") or "").split("$$$")]
            play_from, play_url = [], []
            for i, u in enumerate(urls):
                if not u:
                    continue
                items_u = [x for x in u.split("#") if x]
                if not items_u:
                    continue
                play_from.append(froms[i] if i < len(froms) else "360zy")
                play_url.append("#".join(items_u))
            if not play_url:
                # 退一步：从详情页 HTML 里抓 m3u8
                html = self._fetch_text("%s/voddetail/%s.html" % (self.host, vid))
                eps = re.findall(
                    r'class="[^"]*play-item[^"]*"[^>]*>\s*([^$<]+?)\$<span[^>]*>\s*(https?://[^<]+?)\s*</span>',
                    html or "", re.S)
                if eps:
                    play_from = ["360zy"]
                    play_url = ["#".join("%s$%s" % (self._clean(n), u.strip()) for n, u in eps)]
            return {"list": [{
                "vod_id": vid,
                "vod_name": str(v.get("vod_name") or ("video-" + vid)),
                "vod_pic": self._pic(v.get("vod_pic") or ""),
                "vod_remarks": str(v.get("vod_remarks") or ""),
                "vod_actor": self._clean(v.get("vod_actor") or ""),
                "vod_director": self._clean(v.get("vod_director") or ""),
                "vod_content": self._clean(v.get("vod_content") or "")[:300],
                "vod_year": str(v.get("vod_year") or ""),
                "vod_area": str(v.get("vod_area") or ""),
                "vod_play_from": "$$$".join(play_from) or "360zy",
                "vod_play_url": "$$$".join(play_url),
            }]}
        # HTML 兜底
        html = self._fetch_text("%s/voddetail/%s.html" % (self.host, vid))
        if not html:
            return {"list": []}
        tm = re.search(r"<h1>([^<]{1,80})<span", html)
        name = self._clean(tm.group(1)) if tm else ("video-" + vid)
        pm = re.search(r'class="countimg[^"]*"[^>]*>\s*<img[^>]+src="([^"]+)"', html)
        eps = re.findall(
            r'class="[^"]*play-item[^"]*"[^>]*>\s*([^$<]+?)\$<span[^>]*>\s*(https?://[^<]+?)\s*</span>',
            html, re.S)
        play_url = "#".join("%s$%s" % (self._clean(n), u.strip()) for n, u in eps)
        return {"list": [{
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": self._pic(pm.group(1) if pm else ""),
            "vod_remarks": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": name,
            "vod_play_from": "360zy",
            "vod_play_url": play_url,
        }]}

    def playerContent(self, flag, id, vipFlags=None):
        raw = str(id or "").strip()
        headers = {"User-Agent": self.UA, "Referer": self.host + "/"}
        if not raw:
            return {"parse": 1, "jx": 0, "playUrl": "", "url": self.host + "/", "header": headers}
        # 已经是直链（m3u8 / mp4）
        if self.isVideoFormat(raw) and raw.startswith("http"):
            return {"parse": 0, "jx": 0, "playUrl": "", "url": raw, "header": headers}
        if raw.startswith("http") and ("m3u8" in raw or "/hls/" in raw):
            return {"parse": 0, "jx": 0, "playUrl": "", "url": raw, "header": headers}
        # 否则当成视频 id / 详情页链接，重新取一次最新直链
        vid = self._vid_from_ids(raw)
        if vid:
            data = self._api_json({"ac": "videolist", "ids": vid})
            items = data.get("list") or []
            if items:
                u = str(items[0].get("vod_play_url") or "")
                m = re.search(r"https?://[^#$\s]+\.(?:m3u8|mp4)[^#$\s]*", u)
                if m:
                    return {"parse": 0, "jx": 0, "playUrl": "", "url": m.group(0), "header": headers}
        return {"parse": 1, "jx": 0, "playUrl": "", "url": raw, "header": headers}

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
