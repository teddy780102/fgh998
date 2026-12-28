# -*- coding: utf-8 -*-
# 专属聚合优化版：失效源已删、重复源已去重、带缓存与预热
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        pass

class Spider(BaseSpider):
    sources = {
        's1': {'name': '杏吧资源', 'api': 'https://xingba111.com/api.php/provide/vod/'},
        's2': {'name': '极品资源', 'api': 'https://jipinvip1.com/api.php/provide/vod/'},
        's5': {'name': '黑料资源', 'api': 'https://heiliaozyapi.com/api.php/seaxml/vod/'},
        's7': {'name': '奶香香资源', 'api': 'https://naixxzy.com/api.php/provide/vod/'},
        's8': {'name': '桃花资源', 'api': 'https://thzy1.me/api.php/provide/vod/'},
        's9': {'name': 'CK伦理资源', 'api': 'https://ckzy.me/api.php/provide/vod/'},
        's10': {'name': '大奶子资源', 'api': 'https://apidanaizi.com/api.php/provide/vod/'},
        's13': {'name': '滴滴资源', 'api': 'https://api.ddapi.cc/api.php/provide/vod/at/json/'},
        's14': {'name': '豆豆资源', 'api': 'https://api.douapi.cc/api.php/provide/vod/'},
        's15': {'name': '鲨鱼资源', 'api': 'https://shayuapi.com/api.php/provide/vod/'},
        's20': {'name': '玉兔资源', 'api': 'https://apiyutu.com/api.php/provide/vod/'},
        's23': {'name': 'jkun资源', 'api': 'https://jkunzyapi.com/api.php/provide/vod/'},
        's25': {'name': '越南资源', 'api': 'https://www.vnzyz.com/api.php/provide/vod/'},
        's29': {'name': 'lsb资源', 'api': 'https://apilsbzy1.com/api.php/provide/vod/'},
        's32': {'name': '火速论理资源', 'api': 'https://api.huosuapi.cc/api.php/provide/vod/'},
        's33': {'name': '嘿嘿资源', 'api': 'https://api.heiapi.cc/api.php/provide/vod/'},
    }
    UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"
    CACHE_TTL = 120

    def getName(self):
        return "专属聚合"

    def init(self, extend=""):
        self._cache = {}
        self._session = None
        threading.Thread(target=lambda: self.homeContent(False), daemon=True).start()

    def _get(self, url, timeout=6):
        ent = getattr(self, "_cache", {}).get(url)
        if ent and time.time() - ent[0] < self.CACHE_TTL:
            return ent[1]
        data = {}
        # 多通道：宿主 fetch -> requests -> urllib，拿到真 JSON 才算
        for method in (self._try_fetch, self._try_requests, self._try_urllib):
            try:
                text = method(url, timeout)
                parsed = json.loads(text) if text else {}
            except Exception:
                continue
            if isinstance(parsed, dict) and (parsed.get("list") is not None or parsed.get("class")):
                data = parsed
                break
        if data:
            if not hasattr(self, "_cache"):
                self._cache = {}
            if len(self._cache) > 300:
                self._cache.clear()
            self._cache[url] = (time.time(), data)
        return data

    def _try_fetch(self, url, timeout):
        rsp = super().fetch(url, headers={"User-Agent": self.UA}, timeout=timeout)
        text = getattr(rsp, "text", "") or ""
        if not text:
            content = getattr(rsp, "content", b"") or b""
            text = content.decode("utf-8", "ignore") if isinstance(content, bytes) else str(content)
        return text

    def _try_requests(self, url, timeout):
        import requests
        if getattr(self, "_session", None) is None:
            self._session = requests.Session()
        r = self._session.get(url, headers={"User-Agent": self.UA}, timeout=timeout, verify=False)
        return r.text or "" if r.status_code == 200 else ""

    def _try_urllib(self, url, timeout):
        import urllib.request, ssl
        req = urllib.request.Request(url, headers={"User-Agent": self.UA})
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return r.read().decode("utf-8", "ignore")

    def _clean(self, item, key, name, detail=False):
        item = dict(item)
        if not detail:
            item["vod_id"] = "%s@@%s" % (key, item.get("vod_id", ""))
        item["vod_remarks"] = "%s | %s" % (name, item.get("vod_remarks") or "")
        # 只留 m3u8 线路
        froms = (item.get("vod_play_from") or "").split("$$$")
        urls = (item.get("vod_play_url") or "").split("$$$")
        keep = [(f, u) for f, u in zip(froms, urls) if ".m3u8" in u] or list(zip(froms, urls))
        if keep and item.get("vod_play_from"):
            item["vod_play_from"] = "$$$".join("%s-%s" % (name, f) for f, u in keep)
            item["vod_play_url"] = "$$$".join(u for f, u in keep)
        item.pop("vod_down_from", None)
        item.pop("vod_down_url", None)
        return item

    def homeContent(self, filter=False):
        classes = [{"type_id": k, "type_name": v["name"]} for k, v in self.sources.items()]
        def load(item):
            k, v = item
            data = self._get(v["api"] + "?ac=list", 4)
            vals = [{"n": "全部(最新)", "v": ""}] + [
                {"n": c.get("type_name", ""), "v": str(c.get("type_id", ""))}
                for c in data.get("class") or []]
            return k, vals
        filters = {}
        with ThreadPoolExecutor(max_workers=16) as ex:
            for fut in as_completed([ex.submit(load, it) for it in self.sources.items()]):
                try:
                    k, vals = fut.result()
                    filters[k] = [{"key": "cateId", "name": "分类", "value": vals}]
                except Exception:
                    pass
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        first = next(iter(self.sources))
        return self.categoryContent(first, 1, False, {})

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        if tid not in self.sources:
            return {"list": [], "page": pg, "pagecount": 1, "limit": 20, "total": 0}
        src = self.sources[tid]
        cate = (extend or {}).get("cateId", "") if isinstance(extend, dict) else ""
        url = "%s?ac=detail&pg=%s" % (src["api"], pg)
        if cate:
            url += "&t=" + str(cate)
        data = self._get(url)
        result = [self._clean(i, tid, src["name"]) for i in data.get("list") or []]
        return {"list": result, "page": data.get("page", pg),
                "pagecount": data.get("pagecount", 1), "limit": data.get("limit", 20),
                "total": data.get("total", len(result))}

    def detailContent(self, ids):
        ids = ids[0] if isinstance(ids, list) else ids
        if "@@" not in str(ids):
            return {"list": []}
        key, real = str(ids).split("@@", 1)
        if key not in self.sources:
            return {"list": []}
        src = self.sources[key]
        data = self._get("%s?ac=detail&ids=%s" % (src["api"], real))
        result = []
        for i in data.get("list") or []:
            c = self._clean(i, key, src["name"], True)
            c["vod_id"] = ids
            result.append(c)
        return {"list": result}

    def searchContent(self, key, quick=False, pg=1):
        def one(item):
            k, v = item
            data = self._get("%s?ac=detail&wd=%s&pg=%s" % (v["api"], quote(str(key)), pg), 6)
            return [self._clean(i, k, v["name"]) for i in data.get("list") or []], data.get("pagecount", 1)
        result, max_page = [], 1
        with ThreadPoolExecutor(max_workers=16) as ex:
            for fut in as_completed([ex.submit(one, it) for it in self.sources.items()]):
                try:
                    lst, pc = fut.result()
                    result.extend(lst)
                    max_page = max(max_page, int(pc or 1))
                except Exception:
                    pass
        return {"list": result, "page": pg, "pagecount": max_page, "limit": 40, "total": len(result)}

    def playerContent(self, flag, id, vipFlags=None):
        return {"parse": 0, "playUrl": "", "url": id, "header": {"User-Agent": self.UA}}

    def isVideoFormat(self, url):
        return ".m3u8" in str(url)

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [200, "text/plain", "ok"]

    def destroy(self):
        pass
