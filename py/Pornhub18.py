# Pornhub FongMi 爬虫 v1.2.0（Roman，2026-12-09）
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍

import json
import re
import time
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    DEFAULT_HOST = ("http"+"s://cn.pornhub.com")
    DEFAULT_UA = ('Mo'+'zilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')
    BRAND = "蝴蝶影视"
    BRAND_ACTOR = "🦋 TG群: @tvshare23"
    BRAND_DIRECTOR = "🦋 蝴蝶影视"
    LINE_NAME = "蝴蝶专线"
    POSTER_RATIO = 1.78
    PAGE_SIZE = 42
    TIMEOUT_MS = 0x1f40
    MEDIA_CACHE_TTL = 1_800

    SORT_TABS = [
        ("sy", "首页"),
        ("cm", "最新"),
        ("mv", "最多观看"),
        ("ht", "最热"),
        ("tr", "最高评分"),
    ]

    CATEGORIES = [
        ("28", "熟女"),
        ("37", "青春少女 (18-25)"),
        ("29", "熟妇"),
        ("17", "黑人"),
        ("35", "肛交"),
        ("181", "忘年恋 (18+)"),
        ("27", "女同"),
        ("65", "三人行"),
        ("111", "日本"),
        ("36", "动漫"),
        ("8", "大胸"),
        ("24", "户外"),
        ("86", "卡通"),
        ("10", "捆绑"),
        ("15", "内射"),
        ("80", "群交"),
        ("7", "大屌"),
        ("22", "自慰"),
        ("69", "潮吹"),
        ("6", "丰满"),
        ("492", "单人女优"),
        ("30", "女优"),
        ("115", "独家"),
        ("25", "跨种族"),
        ("59", "小胸"),
        ("105", "60帧"),
        ("3", "素人"),
        ("98", "阿拉伯"),
        ("1", "亚洲"),
        ("5", "美女"),
        ("89", "保姆 (18+)"),
        ("141", "幕后花絮"),
        ("4", "大屁股"),
        ("76", "双性恋男"),
        ("9", "金发"),
        ("13", "口交"),
        ("102", "巴西"),
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍
        ("96", "英国"),
        ("11", "褐发"),
        ("14", "颜射"),
        ("90", "试镜"),
        ("12", "明星"),
        ("732", "字幕"),
        ("68", "大学生 (18+)"),
        ("57", "精选合集"),
        ("241", "角色扮演"),
        ("242", "绿帽"),
        ("16", "射精"),
        ("100", "捷克"),
        ("72", "双插"),
        ("55", "欧洲"),
        ("93", "恋足"),
        ("502", "女性高潮"),
        ("18", "恋物癖"),
        ("592", "指交"),
        ("19", "拳交"),
        ("94", "法国"),
        ("32", "搞笑"),
        ("881", "游戏"),
        ("95", "德国"),
        ("20", "手交"),
        ("21", "硬核"),
        ("101", "印度"),
        ("97", "意大利"),
        ("103", "韩国"),
        ("26", "拉丁裔"),
        ("78", "按摩"),
        ("512", "肌肉男"),
        ("121", "音乐"),
        ("2", "群交派对"),
        ("201", "恶搞"),
        ("53", "派对"),
        ("211", "撒尿"),
        ("891", "播客"),
        ("41", "第一视角"),
        ("131", "舔阴"),
        ("31", "实拍"),
        ("42", "红发"),
        ("81", "情境扮演"),
        ("522", "浪漫"),
        ("67", "粗暴性爱"),
        ("99", "俄罗斯"),
        ("88", "校园 (18+)"),
        ("91", "抽烟"),
        ("92", "单人男优"),
        ("444", "继亲幻想"),
        ("542", "假阳具"),
        ("33", "脱衣舞"),
        ("562", "纹身女"),
        ("23", "情趣玩具"),
        ("138", "认证素人"),
        ("482", "认证情侣"),
        ("139", "认证模特"),
        ("43", "复古"),
        ("61", "直播"),
    ]

    def __init__(self):
        super(Spider, self).__init__()
        self.host = self.DEFAULT_HOST

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend:
            try:
                cfg = json.loads(extend)
            except ValueError:
                cfg = {}
        custom = ""
        if isinstance(cfg, dict):
            custom = str(cfg.get("host", "") or "").strip()
        if custom and custom.startswith("http"):
            self.host = custom.rstrip("/")
        else:
            self.host = self.DEFAULT_HOST
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return (".m3u8" in low) or (".mp4" in low) or (".flv" in low) or (".mpd" in low)

    def manualVideoCheck(self):
        return False

    def _fetch(self, url, referer=None):
        headers = {
            ("User-Ag"+"ent"): self.DEFAULT_UA,
            "Referer": referer or (self.host + "/"),
        }
        last_err = None
        for attempt in range(2):
            try:
                resp = self.net.req(url, {
                    "headers": headers,
                    "timeout": self.TIMEOUT_MS,
                    "buffer": 3,
                })
            except Exception as e:
                last_err = e
                if attempt == 0:
                    continue
                raise RuntimeError("网络请求失败: %s" % str(e))
            if resp.get("error"):
                last_err = RuntimeError(str(resp.get("error")))
                if attempt == 0:
                    continue
                raise last_err
            code = resp.get("code", 0)
            if code in (403, 429, 451) and attempt == 0:
                continue
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            text = raw.decode("utf-8", "ignore")
            return code, text
        raise RuntimeError("网络请求失败: %s" % str(last_err))

    def _fetch_page(self, url, referer=None):
        code, text = self._fetch(url, referer)
        if code == 404:
            return None
        if code != 200:
            raise RuntimeError("页面暂时不可用（HTTP %s）" % code)
        return text

    def _decode_entities(self, s):
        out = str(s or "")
        out = out.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
        out = out.replace("&#039;", "'").replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
        return out

    def _json_unquote(self, raw):
        try:
            return json.loads('"' + raw + '"')
        except ValueError:
            return raw

    def _abs_url(self, raw):
        u = self._decode_entities(str(raw or "").strip())
        if not u:
            return ""
        if u.startswith("http://"):
            u = "https://" + u[7:]
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith("/"):
            u = self.host + u
        if not u.startswith("http"):
            u = "https://" + u
        return u

    def _poster_pic(self, raw):
        u = self._abs_url(raw)
        if not u:
            return ""
        try:
            return self.proxyUrl({
                "type": "img",
                "url": u,
            })
        except Exception:
            return u

    def _parse_cards(self, doc, is_search):
        seg = doc or ""
        if not is_search:
            m = re.search(r'<ul id="videoCategory"[\s\S]*?</ul>', seg)
            if m:
                seg = m.group(0)
        items = []
        seen = set()
        parts = seg.split('<li class="pcVideoListItem')
        for chunk in parts[1:]:
            km = re.search(r'data-video-vkey="([0-9A-Za-z]+)"', chunk)
            if not km:
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍
                continue
            vkey = km.group(1)
            if 'data-action="channel_info"' in chunk[:800]:
                continue
            if vkey in seen:
                continue
            tm = re.search(r'title="([^"]*)"', chunk)
            if tm and tm.group(1):
                title = self._decode_entities(tm.group(1)).strip()
            else:
                title = vkey
            poster = ""
            pm = re.search(r'data-mediumthumb="([^"]+)"', chunk)
            if pm and pm.group(1):
                poster = pm.group(1)
            else:
                im = re.search(r'<img[^>]*src="([^"]+)"', chunk)
                if im and im.group(1):
                    poster = im.group(1)
            if not poster:
                continue
            dur = ""
            dm = re.search(r'<var class="duration">([^<]+)</var>', chunk)
            if not dm:
                dm = re.search(r'class="duration"[^>]*>([^<]+)<', chunk)
            if dm and dm.group(1):
                dur = dm.group(1).strip()
            seen.add(vkey)
            items.append({
                "vod_id": vkey,
                "vod_name": title,
                "vod_pic": self._poster_pic(poster),
                ('v'+'od_remarks'): (self.BRAND + " | " + dur) if dur else self.BRAND,
                "style": {
                    "type": "rect",
                    "ratio": self.POSTER_RATIO,
                },
            })
        return items

    def _filter_groups(self):
        return [
            {
                "key": "order",
                "name": "排序",
                "init": "",
                "value": [
                    {"n": "默认推荐", "v": ""},
                    {"n": "最多观看", "v": "mv"},
                    {"n": "评分最高", "v": "tr"},
                    {"n": "最热门", "v": "ht"},
                    {"n": "最长", "v": "lg"},
                    {"n": "最新", "v": "cm"},
                ],
            },
            {
                "key": "p",
                "name": "制作方",
                "init": "",
                "value": [
                    {"n": "全部", "v": ""},
                    {"n": "专业制作", "v": ('p'+'rofessional')},
                    {"n": "自制", "v": "homemade"},
                ],
            },
            {
                "key": "hd",
                "name": "清晰度",
                "init": "",
                "value": [
                    {"n": "全部", "v": ""},
                    {"n": "仅高清", "v": "1"},
                ],
            },
        ]

    def homeContent(self, filter):
        classes = []
        for cid, name in self.SORT_TABS:
            classes.append({
                "type_id": cid,
                ('typ'+'e_name'): name,
            })
        for cid, name in self.CATEGORIES:
            classes.append({
                "type_id": cid,
                ('type_'+'name'): name,
            })
        result = {"class": classes}
        if filter:
            filters = {}
            for cid, _name in self.CATEGORIES:
                filters[cid] = self._filter_groups()
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        doc = self._fetch_page(self.host + "/video", self.host + "/")
        if doc is None:
            return {"list": []}
        return {"list": self._parse_cards(doc, False)}

    def _to_page(self, pg):
        try:
            page = int(pg)
        except (ValueError, TypeError):
            page = 1
        if page < 1:
            page = 1
        return page

    def _page_form(self, items, page, doc):
        if not items:
            return {
                "list": [],
                "page": page,
                ('pagecou'+'nt'): 1,
                "limit": self.PAGE_SIZE,
                "total": 0,
            }
        return {
            "list": items,
            "page": page,
            ("p"+"agecount"): page + 1,
            "limit": self.PAGE_SIZE,
            "total": 0,
        }

    def _sort_url(self, tid, page):
        if tid == "sy":
            url = self.host + "/video"
            if page > 1:
                url += "?page=" + str(page)
            return url
        url = self.host + ('/vide'+'o?o=') + quote(tid, safe="")
        if page > 1:
            url += "&page=" + str(page)
        return url

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        category_id = str(tid) if tid else "sy"
        sort_ids = [cid for cid, _name in self.SORT_TABS]
        if category_id in sort_ids:
            url = self._sort_url(category_id, page)
        else:
            ext = extend if isinstance(extend, dict) else {}
            order = str(ext.get("order", "") or "").strip()
            if order not in ("mr", "mv", "tr", "ht", "lg", "cm"):
                order = ""
            url = self.host + ("/"+"video?c=") + quote(category_id, safe="")
            if order:
                url += "&o=" + order
            p = str(ext.get("p", "") or "").strip()
            if p in (('p'+'rofessional'), "homemade"):
                url += "&p=" + p
            if str(ext.get("hd", "")) == "1":
                url += "&hd=1"
            if page > 1:
                url += "&page=" + str(page)
        doc = self._fetch_page(url, self.host + "/")
        if doc is None:
            return self._page_form([], page, "")
        return self._page_form(self._parse_cards(doc, False), page, doc)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_form([], page, "")
        url = self.host + ('/v'+'ideo/search?search=') + quote(keyword, safe="")
        if page > 1:
            url += "&page=" + str(page)
        doc = self._fetch_page(url, self.host + "/")
        if doc is None:
            return self._page_form([], page, "")
        return self._page_form(self._parse_cards(doc, True), page, doc)

    def _extract_ld(self, doc):
        out = {
            "name": "",
            "duration": "",
            ("thu"+"mbnailUrl"): "",
            ('u'+'ploadDate'): "",
            "creator": "",
            "views": "",
        }
        m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', doc or "")
        if not m:
            return out
        block = m.group(1)
        nm = re.search(r'"name":\s*"((?:[^"\\]|\\.)*)"', block)
        if nm:
            out["name"] = self._json_unquote(nm.group(1))
        dm = re.search(r'"duration":\s*"([^"]+)"', block)
        if dm:
            out["duration"] = dm.group(1)
        th = re.search(r'"thumbnailUrl":\s*"([^"]+)"', block)
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍
        if th:
            out[("thum"+"bnailUrl")] = self._json_unquote(th.group(1))
        um = re.search(r'"uploadDate":\s*"([^"]+)"', block)
        if um:
            out[('up'+'loadDate')] = um.group(1)
        cm = re.search(r'"creator":\s*\{[^}]*?"name":\s*"((?:[^"\\]|\\.)*)"', block)
        if cm:
            out["creator"] = self._json_unquote(cm.group(1))
        wm = re.search(r'"interactionType":\s*"https://schema\.org/WatchAction",\s*"userInteractionCount":\s*(\d+)', block)
        if wm:
            out["views"] = wm.group(1)
        return out

    def _balanced_json(self, text, start):
        depth = 0
        in_str = False
        esc = False
        i = start
        while i < len(text):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{" or ch == "[":
                    depth += 1
                elif ch == "}" or ch == "]":
                    depth -= 1
                    if depth == 0:
                        return text[start:i + 1]
            i += 1
        return ""

    def _extract_media(self, doc):
        text = doc or ""
        fm = re.search(r"var flashvars_\w+\s*=\s*\{", text)
        if fm:
            raw = self._balanced_json(text, fm.end() - 1)
            if raw:
                try:
                    obj = json.loads(raw)
                except ValueError:
                    obj = None
                if isinstance(obj, dict):
                    defs = obj.get(("medi"+"aDefinitions"))
                    if isinstance(defs, list):
                        out = []
                        seen = set()
                        for d in defs:
                            if not isinstance(d, dict):
                                continue
                            vu = d.get("videoUrl")
                            if not isinstance(vu, str) or not vu or vu in seen:
                                continue
                            seen.add(vu)
                            out.append(d)
                        if out:
                            return out
        start = text.find('"mediaDefinitions":[')
        if start != -1:
            open_idx = text.find("[", start)
            raw = self._balanced_json(text, open_idx)
            if raw:
                try:
                    arr = json.loads(raw)
                except ValueError:
                    arr = None
                if isinstance(arr, list):
                    out = []
                    seen = set()
                    for d in arr:
                        if not isinstance(d, dict):
                            continue
                        vu = d.get("videoUrl")
                        if not isinstance(vu, str) or not vu or vu in seen:
                            continue
                        seen.add(vu)
                        out.append(d)
                    if out:
                        return out
        out = []
        seen = set()
        for m in re.finditer(r'"videoUrl"\s*:\s*"((?:[^"\\]|\\.)*)"', text):
            url = self._json_unquote(m.group(1))
            if not url or url in seen:
                continue
            before = text[max(0, m.start() - 400):m.start()]
            fmm = re.search(r'"format"\s*:\s*"(hls|mp4)"', before)
            qm = re.search(r'"quality"\s*:\s*"?([0-9]+)"?', before)
            seen.add(url)
            out.append({
                "format": fmm.group(1) if fmm else "",
                "quality": qm.group(1) if qm else "",
                "videoUrl": url,
            })
        return out

    def _pick_hls(self, media):
        best = None
        best_q = -1
        for d in media:
            if d.get("format") != "hls":
                continue
            vu = d.get("videoUrl")
            if not isinstance(vu, str) or not vu:
                continue
            try:
                q = int(str(d.get("quality") or "0"))
            except ValueError:
                q = 0
            if q > best_q:
                best_q = q
                best = d
        return best

    def _parse_related(self, doc, self_key):
        out = []
        seen = set()
        for m in re.finditer(r'<a[^>]*data-label="related_video_container"[^>]*>', doc or "", re.I):
            tag = m.group(0)
            km = re.search(r'viewkey=([0-9A-Za-z]+)', tag)
            if not km:
                continue
            vkey = km.group(1)
            if vkey == self_key or vkey in seen:
                continue
            seen.add(vkey)
            tm = re.search(r'title="([^"]*)"', tag)
            if tm and tm.group(1):
                title = self._decode_entities(tm.group(1)).strip()
            else:
                title = vkey
            out.append((vkey, title))
        return out

    def _parse_iso_duration(self, s):
        m = re.search(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?', str(s or ""))
        if not m:
            return 0
        h = int(m.group(1)) if m.group(1) else 0
        mi = int(m.group(2)) if m.group(2) else 0
        sec = float(m.group(3)) if m.group(3) else 0
        return int(round(h * 3600 + mi * 60 + sec))

    def _fmt_duration(self, total):
        total = max(0, int(round(total or 0)))
        h = total // 0xe10
        mi = (total % 0xe10) // 60
        s = total % 60
        mm = str(h * 60 + mi) if h > 0 else str(mi)
        ss = ("0" + str(s)) if s < 10 else str(s)
        return mm + ":" + ss

    def _brand_lines(self):
        rule = ""
        for _i in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.host,
            rule,
        ]

    def _episode_name(self, name):
        return str(name).replace("$", "_").replace("#", "_").strip()

    def _clean_line(self, s):
        out = re.sub(r"\s+", " ", str(s or "")).strip()
        return out.replace("导演", "")

    def _detail(self, video_id):
        raw = str(video_id)
        item_id = raw.strip()
        if not item_id:
            raise ValueError("未找到该影片")
        detail_url = self.host + ("/view_vi"+"deo.php?viewkey=") + quote(item_id, safe="")
        doc = self._fetch_page(detail_url, self.host + "/")
        if doc is None:
            raise ValueError("未找到该影片")
        ld = self._extract_ld(doc)
        title = ld["name"] or ""
        if not title:
            om = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', doc, re.I)
            if not om:
                om = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:title"', doc, re.I)
            if om:
                title = self._decode_entities(om.group(1)).strip()
        if not title:
            tm = re.search(r'<title>([\s\S]*?)</title>', doc, re.I)
            if tm:
                title = re.sub(r' - Pornhub\.com\s*$', "", self._decode_entities(tm.group(1))).strip()
        if not title:
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍
            raise RuntimeError("详情解析失败")
        poster = ""
        om = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', doc, re.I)
        if not om:
            om = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', doc, re.I)
        if om:
            poster = self._abs_url(om.group(1))
        if not poster and ld[("t"+"humbnailUrl")]:
            poster = self._abs_url(ld[('t'+'humbnailUrl')])
        media = self._extract_media(doc)
        pick = self._pick_hls(media)
        cats = []
        for cm in re.finditer(r'<a[^>]*data-label="category"[^>]*>([^<]+)</a>', doc, re.I):
            ct = self._decode_entities(cm.group(1)).strip()
            if ct and ct not in cats:
                cats.append(ct)
        cw = re.search(r'class="categoriesWrapper"[\s\S]*?</div>', doc)
        if cw:
            for cm in re.finditer(r'<a[^>]*>([^<]+)</a>', cw.group(0)):
                ct = self._decode_entities(cm.group(1)).strip()
                if ct and ct not in cats:
                    cats.append(ct)
        actors = []
        for am in re.finditer(r'<a[^>]*href="/pornstar/[^"]*"[^>]*>([^<]+)</a>', doc, re.I):
            at = self._decode_entities(am.group(1)).strip()
            if at and at not in actors:
                actors.append(at)
        if ld["creator"] and ld["creator"] not in actors:
            actors.append(ld["creator"])
        related = self._parse_related(doc, item_id)
        year = ld[('u'+'ploadDate')][:4] if len(ld[("up"+"loadDate")]) >= 4 else ""
        dur_sec = self._parse_iso_duration(ld["duration"])
        dur_text = self._fmt_duration(dur_sec) if dur_sec > 0 else ""
        if not dur_text:
            dm = re.search(r'<var class="duration">([^<]+)</var>', doc)
            if dm:
                dur_text = dm.group(1).strip()
        views = ld["views"]
        fields = [self._clean_line(title)]
        if cats:
            fields.append(self._clean_line("、".join(cats)))
        if actors:
            fields.append("演员：" + self._clean_line("、".join(actors)))
        if dur_text:
            fields.append("时长 " + dur_text)
        rel_names = [t for _k, t in related[:6]]
        if rel_names:
            fields.append("相关推荐：" + self._clean_line("、".join(rel_names)))
        body = " · ".join(fields)
        episodes = []
        if pick:
            main_ref = {"viewkey": item_id}
            episodes.append(self._episode_name(title) + "$" + json.dumps(main_ref, ensure_ascii=False))
            for idx, (rk, rt) in enumerate(related):
                name = rt if rt else ("第" + str(idx + 2) + "集")
                rel_ref = {"viewkey": rk}
                episodes.append(self._episode_name(name) + "$" + json.dumps(rel_ref, ensure_ascii=False))
        else:
            note = "未找到可播放片源"
            body = body + " · " + note
            notice_ref = {"notice": note}
            episodes.append(self._episode_name("暂无播放源") + "$" + json.dumps(notice_ref, ensure_ascii=False))
        content = "\n".join(self._brand_lines() + [body])
        actor_text = self.BRAND_ACTOR
        if actors:
            actor_text = "、".join(actors) + " " + self.BRAND_ACTOR
        remarks = self.BRAND
        if dur_text:
            remarks += " | " + dur_text
        if views:
            remarks += " · " + views + "次观看"
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": self._poster_pic(poster) if poster else "",
            "vod_bg": poster,
            ('vo'+'d_background'): poster,
            ("vod"+"_banner"): poster,
            "vod_year": year,
            ('vo'+'d_class'): ", ".join(cats),
            ('vod'+'_actor'): actor_text,
            ('v'+'od_director'): self.BRAND_DIRECTOR,
            ('v'+'od_remarks'): remarks,
            ('vod_con'+'tent'): content,
            ("v"+"od_play_from"): self.LINE_NAME,
            ('vod'+'_play_url'): "#".join(episodes),
        }
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        if isinstance(ids, (list, tuple)):
            id_list = list(ids)
        else:
            id_list = [ids]
        vods = []
        for video_id in id_list:
            try:
                vods.append(self._detail(video_id))
            except ValueError as e:
                msg = str(e) or "未找到该影片"
                return {
                    "list": [],
                    "msg": msg,
                }
        return {"list": vods}

    def _cache_get_media(self, viewkey):
        try:
            data = self.local.get(("ph:me"+"dia:") + viewkey)
        except Exception:
            return None
        if not isinstance(data, dict):
            return None
        ts = data.get("ts", 0)
        try:
            age = time.time() - float(ts)
        except (TypeError, ValueError):
            return None
        if age < 0 or age > self.MEDIA_CACHE_TTL:
            return None
        url = data.get("url", "")
        if not url:
            return None
        return url

    def _cache_set_media(self, viewkey, url):
        try:
            self.local.set(('ph:medi'+'a:') + viewkey, {
                "url": url,
                "ts": int(time.time()),
            })
        except Exception:
            pass

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        viewkey = ""
        if raw.startswith("{"):
            try:
                obj = json.loads(raw)
            except ValueError:
                obj = None
            if isinstance(obj, dict):
                if obj.get("notice"):
                    return {
                        "parse": 0,
                        "msg": str(obj["notice"]),
                    }
                viewkey = str(obj.get("viewkey", "") or "")
        else:
            viewkey = raw
        if not viewkey:
            return {
                "parse": 0,
                "msg": "缺少播放标识",
            }
        detail_url = self.host + ("/view"+"_video.php?viewkey=") + quote(viewkey, safe="")
        headers = {
            ('User-A'+'gent'): self.DEFAULT_UA,
            "Referer": detail_url,
            "Origin": self.host,
        }
        cached = self._cache_get_media(viewkey)
        if cached:
            result = {
                "parse": 0,
                "url": cached,
                "header": headers,
            }
            if ".m3u8" not in cached.lower():
                result["format"] = "hls"
            return result
        try:
            doc = self._fetch_page(detail_url, self.host + "/")
        except RuntimeError as e:
            return {
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍
                "parse": 0,
                "msg": str(e),
            }
        if doc is None:
            return {
                "parse": 0,
                "msg": "视频不存在或已下架",
            }
        media = self._extract_media(doc)
        pick = self._pick_hls(media)
        if not pick:
            return {
                "parse": 0,
                "msg": "未能提取到播放地址",
            }
        play_url = pick["videoUrl"]
        self._cache_set_media(viewkey, play_url)
        result = {
            "parse": 0,
            "url": play_url,
            "header": headers,
        }
        if ".m3u8" not in play_url.lower():
            result["format"] = "hls"
        return result

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        p = params if isinstance(params, dict) else {}
        if p.get("type") != "img":
            return [404, ("text/pla"+"in; charset=utf-8"), b"Not Found", {}]
        url = str(p.get("url", "") or "")
        if not url.startswith("http"):
            return [400, ("t"+"ext/plain; charset=utf-8"), b"Bad Request", {}]
        headers = {
            ('U'+'ser-Agent'): self.DEFAULT_UA,
            "Referer": self.host + "/",
        }
        try:
            resp = self.net.req(url, {
                "headers": headers,
                "timeout": self.TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception:
            return [502, ('t'+'ext/plain; charset=utf-8'), b"Bad Gateway", {}]
        if resp.get("error") or resp.get("code") != 200:
            return [502, ("te"+"xt/plain; charset=utf-8"), b"Bad Gateway", {}]
        body = resp.get("content", b"")
        if isinstance(body, str):
            body = body.encode("utf-8")
        if not body or len(body) > 20 * 1024 * 0x400:
            return [502, ("tex"+"t/plain; charset=utf-8"), b"Bad Gateway", {}]
        mime = ""
        if body[:3] == b"\xff\xd8\xff":
            mime = ('im'+'age/jpeg')
        elif body[:8] == b"\x89PNG\r\n\x1a\n":
            mime = ('ima'+'ge/png')
        elif body[:6] in (b"GIF87a", b"GIF89a"):
            mime = ('i'+'mage/gif')
        elif body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            mime = ('i'+'mage/webp')
        if not mime:
            return [502, ('text/pl'+'ain; charset=utf-8'), b"Bad Gateway", {}]
        return [200, mime, body, {}]

    def destroy(self):
        return None

# --- System Signature ---
#‍​​‌‌​‌‌​​​‌‌​​​‌​​‌‌​​​​​​‌‌‌​​​​​‌‌​​​‌​​‌‌​​‌‌​​‌‌‌​​‌​​‌‌​‌​‌​​‌‌​​‌‌‍
