#!/usr/bin/python
# -*- coding: utf-8 -*-
# TVBox / 忘川 Python 源：9191md（MacCMS 站）
# 播放写法参考能播的模板：iPhone Safari UA + 主站 Referer、
# parse=0 直连 m3u8、集数 id 存播放页 URL，播放时重新提取新鲜地址。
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
    HOST = "http://www.9191md.me"
    UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
          "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
          "Mobile/15E148 Safari/604.1")
    TIMEOUT = 30
    # (分类 id, 名称)；均已实测存在
    CATS = [
        ("25", "91视频"),
        ("1", "麻豆视频"),
        ("9", "成人头条"),
        ("4", "蜜桃传媒"),
        ("5", "皇家华人"),
        ("6", "星空传媒"),
        ("7", "精东影业"),
        ("8", "海角社区"),
        ("2", "91制片厂"),
        ("10", "乌鸦传媒"),
        ("20", "兔子先生"),
        ("21", "杏吧原创"),
        ("22", "玩偶姐姐"),
        ("23", "mini传媒"),
        ("3", "天美传媒"),
        ("24", "大象传媒"),
        ("29", "萝莉社"),
        ("26", "PsychoPorn"),
        ("27", "糖心Vlog"),
        ("30", "性视界"),
    ]

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = self.HOST
        self.img_proxy = "direct"

    def getName(self):
        return "9191md"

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

    def _headers(self, referer=None):
        ref = referer or (self.host + "/")
        if not str(ref).endswith("/") and "." not in str(ref).rsplit("/", 1)[-1]:
            ref = str(ref) + "/"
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

    def _clean(self, s):
        return html_lib.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _pic(self, url):
        pic = html_lib.unescape(str(url or "")).strip()
        if pic.startswith("//"):
            pic = "http:" + pic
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

    def _parse_list(self, page_html):
        items, seen = [], set()
        if not page_html:
            return items
        # wap 版（iPhone UA）用 <div class="video-item"> 卡片；PC 版用 <li> 块
        blocks = re.findall(
            r'<div[^>]*class="video-item"[^>]*>(.*?)(?=<div[^>]*class="video-item"|</div>\s*</div>\s*</div>)',
            page_html, re.S)
        if not blocks:
            blocks = re.findall(r"<li[^>]*>(.*?)</li>", page_html, re.S)
        for block in blocks:
            m = re.search(
                r'href="([^"]*/vod/play/id/(\d+)/sid/(\d+)/nid/(\d+)\.html)"', block)
            if not m:
                continue
            path, vid = m.group(1), m.group(2)
            if vid in seen or "vod/play/id" not in path:
                continue
            seen.add(vid)
            img_m = re.search(
                r'<img[^>]+(?:data-src|data-original|data-lazy|src)="([^"]+)"', block)
            title = ""
            t_div = re.search(r'<div[^>]*class="title"[^>]*>(.*?)</div>', block, re.S)
            if t_div:
                title = self._clean(t_div.group(1))
            if not title:
                alt_m = re.search(r'alt="([^"]*)"', block)
                title = self._clean(alt_m.group(1)) if alt_m and alt_m.group(1).strip() else ""
            if not title:
                for p in re.findall(r"<p[^>]*>(.*?)</p>", block, re.S):
                    t = self._clean(p)
                    if t and not re.search(r"更新|观看|^\d{2}-\d{2}$", t):
                        title = t
                        break
            date_m = (re.search(r'<div[^>]*class="time"[^>]*>\s*([^<]+?)\s*</div>', block)
                      or re.search(r"<i>\s*([^<]+?)\s*</i>", block))
            hits_m = (re.search(r'<div[^>]*class="view"[^>]*>\s*([^<]+?)\s*</div>', block)
                      or re.search(r"<strong>\s*([^<]+?)\s*</strong>", block))
            remark = self._clean(date_m.group(1)) if date_m else ""
            if not remark and hits_m:
                remark = self._clean(hits_m.group(1))
            items.append({
                "vod_id": urljoin(self.host + "/", path),
                "vod_name": title or ("video-" + vid),
                "vod_pic": self._pic(img_m.group(1) if img_m else ""),
                "vod_remarks": remark,
            })
        return items

    def _list_url(self, tid, page):
        tid = str(tid or self.CATS[0][0]).strip().strip("/")
        base = "%s/index.php/vod/type/id/%s" % (self.host, tid)
        if page <= 1:
            return base + ".html"
        return "%s/page/%d.html" % (base, page)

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
            result["msg"] = "9191md 首页空：站点响应慢或线路不通，稍后重试"
        return result

    def homeVideoContent(self):
        return {"list": self._parse_list(self._fetch_text(self.host + "/"))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = self._pg(pg)
        vids = self._parse_list(self._fetch_text(self._list_url(tid, page)))
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": 60,
            "total": 999999 if vids else 0,
        }

    def _player_data(self, page_html):
        data = {}
        m = re.search(r"var\s+player_aaaa\s*=\s*(\{.*?\})\s*;?\s*</script>", page_html or "", re.S)
        if m:
            raw = m.group(1)
            try:
                data = json.loads(raw)
            except Exception:
                data = {}
                um = re.search(r'"url"\s*:\s*"((?:\\.|[^"\\])*)"', raw)
                if um:
                    data["url"] = um.group(1).replace("\\/", "/")
                nm = re.search(r'"vod_name"\s*:\s*"((?:\\.|[^"\\])*)"', raw)
                if nm:
                    data["vod_name"] = nm.group(1)
                fm = re.search(r'"from"\s*:\s*"((?:\\.|[^"\\])*)"', raw)
                if fm:
                    data["from"] = fm.group(1)
        return data

    def _detail_page(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        page = (ids[0] if ids else "") or ""
        if page and not page.startswith("http"):
            page = urljoin(self.host + "/", page.lstrip("/"))
        return page

    def detailContent(self, ids):
        page = self._detail_page(ids)
        if not page:
            return {"list": []}
        page_html = self._fetch_text(page)
        pdata = self._player_data(page_html)
        vod_name = str(((pdata.get("vod_data") or {}).get("vod_name")) or pdata.get("vod_name") or "")
        if not vod_name:
            tm = re.search(r"<title>(.*?)</title>", page_html or "", re.S)
            if tm:
                vod_name = self._clean(tm.group(1)).split(" - ")[0].split("_")[0]
        if not vod_name:
            m = re.search(r"/vod/play/id/(\d+)", page)
            vod_name = "video-" + (m.group(1) if m else "0")
        pic_m = re.search(r'(?:property|name)="(?:og:image|twitter:image)"[^>]*content="([^"]+)"', page_html or "")
        desc_m = re.search(r'name="description"\s+content="([^"]+)"', page_html or "")
        from_name = str(pdata.get("from") or "9191md")
        return {"list": [{
            "vod_id": page,
            "vod_name": vod_name,
            "vod_pic": self._pic(pic_m.group(1) if pic_m else ""),
            "vod_remarks": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": self._clean(desc_m.group(1))[:300] if desc_m else vod_name,
            "vod_play_from": from_name,
            # 集数 id 只存播放页 URL，播放时重新提取新鲜 m3u8
            "vod_play_url": "正片$" + page,
        }]}

    def searchContent(self, key, quick=False, pg="1"):
        key = str(key or "").strip()
        page = self._pg(pg)
        if not key:
            return {"list": [], "page": page, "pagecount": 1, "limit": 60, "total": 0}
        kw = quote(key, safe="")
        if page <= 1:
            url = "%s/index.php/vod/search.html?wd=%s" % (self.host, kw)
        else:
            url = "%s/index.php/vod/search/page/%d/wd/%s.html" % (self.host, page, kw)
        vids = self._parse_list(self._fetch_text(url))
        return {
            "list": vids,
            "page": page,
            "pagecount": page + 1 if vids else page,
            "limit": 60,
            "total": len(vids),
        }

    def playerContent(self, flag, id, vipFlags=None):
        page = str(id or "").strip()
        headers = {"User-Agent": self.UA, "Referer": self.host + "/"}
        if not page:
            return {"parse": 1, "jx": 0, "playUrl": "", "url": self.host + "/", "header": headers}
        if self.isVideoFormat(page) and "http" in page:
            return {"parse": 0, "jx": 0, "playUrl": "", "url": page, "header": headers}
        if not page.startswith("http"):
            page = urljoin(self.host + "/", page.lstrip("/"))
        media = ""
        try:
            import requests
            sess = requests.Session()
            r = sess.get(page, headers=headers, timeout=self.TIMEOUT)
            if r.status_code == 200:
                media = str(self._player_data(r.text or "").get("url") or "").replace("\\/", "/")
        except Exception:
            media = ""
        if not media:
            media = str(self._player_data(self._fetch_text(page)).get("url") or "").replace("\\/", "/")
        if media:
            play_headers = dict(headers)
            play_headers["Referer"] = page
            return {"parse": 0, "jx": 0, "playUrl": "", "url": media, "header": play_headers}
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
