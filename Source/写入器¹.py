import sys
sys.dont_write_bytecode = True

import os
import json
import hashlib
import urllib.request
import urllib.parse
from base.spider import Spider


class Spider(Spider):
    # ==================== 路径配置 ====================
    PY_PATH_1 = "/storage/emulated/0/Film-TV/File/py/Abalone"
    JS_PATH_1 = "/storage/emulated/0/Film-TV/File/js/Abalone"
    JAR_PATH_1 = "/storage/emulated/0/Film-TV/jar"
    HTML_PATH_1 = "/storage/emulated/0/Film-TV/File/html/Abalone"

    REGISTRY_PATH = "/storage/emulated/0/Film-TV/Abalone.json"
    GENERATED_PREFIX = "local_"

    # ==================== 图标（纯文字 SVG，真 base64，不依赖 emoji 字体） ====================
    ICON_PY    = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHRleHQgeD0iMTIiIHk9IjE2IiBmb250LXNpemU9IjE0Ij5QWSA8L3RleHQ+PC9zdmc+"
    ICON_JS    = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHRleHQgeD0iMTIiIHk9IjE2IiBmb250LXNpemU9IjE0Ij5KUyA8L3RleHQ+PC9zdmc+"
    ICON_JAR   = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHRleHQgeD0iMTIiIHk9IjE2IiBmb250LXNpemU9IjE0Ij5KQVI8L3RleHQ+PC9zdmc+"
    ICON_HTML  = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHRleHQgeD0iMTIiIHk9IjE2IiBmb250LXNpemU9IjE0Ij5IVE08L3RleHQ+PC9zdmc+"
    ICON_ALL   = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHRleHQgeD0iMTIiIHk9IjE2IiBmb250LXNpemU9IjE0Ij5BTEw8L3RleHQ+PC9zdmc+"
    ICON_CLEAR = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI+PHRleHQgeD0iMTIiIHk9IjE2IiBmb250LXNpemU9IjE0Ij5ERUw8L3RleHQ+PC9zdmc+"

    # ==================== 初始化 ====================
    def init(self, extend=""):
        self.py_paths = []
        if os.path.exists(self.PY_PATH_1):
            self.py_paths.append(self.PY_PATH_1)

        self.js_paths = []
        if os.path.exists(self.JS_PATH_1):
            self.js_paths.append(self.JS_PATH_1)

        self.jar_paths = []
        if os.path.exists(self.JAR_PATH_1):
            self.jar_paths.append(self.JAR_PATH_1)

        self.html_paths = []
        if os.path.exists(self.HTML_PATH_1):
            self.html_paths.append(self.HTML_PATH_1)

        self.target_path = self.REGISTRY_PATH
        if extend:
            ext = extend.strip().strip('"').strip("'").replace("file://", "")
            if ext.lower() == "auto":
                detected = self._detect_active_json()
                if detected:
                    self.target_path = detected
            elif ext:
                self.target_path = ext

        d = os.path.dirname(self.target_path)
        if d and not os.path.exists(d):
            try:
                os.makedirs(d)
            except:
                pass

    def getName(self):
        return "写入器 (PY+JS+JAR+HTML)"

    # ==================== 基础接口 ====================
    def _to_superscript(self, num):
        superscript_map = {
            '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴',
            '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹'
        }
        return ''.join(superscript_map[ch] for ch in str(num))

    def homeContent(self, filter):
        auto_items = self._get_injected_sites_raw()
        py_count, js_count, jar_count, html_count = self._count_injected_types(auto_items)
        py_sup = self._to_superscript(py_count)
        js_sup = self._to_superscript(js_count)
        jar_sup = self._to_superscript(jar_count)
        html_sup = self._to_superscript(html_count)
        class_name = f"已写入站点:   py{py_sup}   js{js_sup}   jar{jar_sup}   html{html_sup}"
        classes = [{"type_id": "injected", "type_name": class_name}]
        return {"class": classes, "list": []}

    def _count_injected_types(self, items):
        py = js = jar = html = 0
        for item in items:
            k = self._site_kind(item)
            if k == "jar":
                jar += 1
            elif k == "html":
                html += 1
            elif k == "js":
                js += 1
            elif k == "py":
                py += 1
        return py, js, jar, html

    def categoryContent(self, tid, pg, filter, extend):
        if tid == "injected":
            items = [
                {"vod_id": "__inject_py__", "vod_name": "Py 写入", "vod_remarks": "只扫描 Py 目录", "vod_pic": self.ICON_PY, "action": "inject_py", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__clear_py__", "vod_name": "Py 清除", "vod_remarks": "只移除 Py 站点", "vod_pic": self.ICON_CLEAR, "action": "clear_py", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__inject_js__", "vod_name": "Js 写入", "vod_remarks": "只扫描 Js 目录", "vod_pic": self.ICON_JS, "action": "inject_js", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__clear_js__", "vod_name": "Js 清除", "vod_remarks": "只移除 Js 站点", "vod_pic": self.ICON_CLEAR, "action": "clear_js", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__inject_jar__", "vod_name": "Jar 写入", "vod_remarks": "只扫描 Jar 目录", "vod_pic": self.ICON_JAR, "action": "inject_jar", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__clear_jar__", "vod_name": "Jar 清除", "vod_remarks": "只移除 Jar 站点", "vod_pic": self.ICON_CLEAR, "action": "clear_jar", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__inject_html__", "vod_name": "Html 写入", "vod_remarks": "只扫描 Html 目录", "vod_pic": self.ICON_HTML, "action": "inject_html", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__clear_html__", "vod_name": "Html 清除", "vod_remarks": "只移除 Html 站点", "vod_pic": self.ICON_CLEAR, "action": "clear_html", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__inject_all__", "vod_name": "全部写入", "vod_remarks": "扫描 Py + Js + Jar + Html 目录，写入所有站点", "vod_pic": self.ICON_ALL, "action": "inject_all", "style": {"type": "rect", "ratio": 1.48}},
                {"vod_id": "__clear_all__", "vod_name": "全部清除", "vod_remarks": "移除所有写入站点", "vod_pic": self.ICON_CLEAR, "action": "clear_all", "style": {"type": "rect", "ratio": 1.48}},
            ]
            return self._paged_result(items, pg)
        return {"list": []}

    def detailContent(self, array):
        return {"list": []}

    def action(self, action):
        if action == "inject_all":
            return self._action_inject_all()
        elif action == "clear_all":
            return self._action_clear_all()
        elif action == "inject_html":
            return self._action_inject_html()
        elif action == "clear_html":
            return self._action_clear_html()
        elif action == "inject_py":
            return self._action_inject_py()
        elif action == "clear_py":
            return self._action_clear_py()
        elif action == "inject_js":
            return self._action_inject_js()
        elif action == "clear_js":
            return self._action_clear_js()
        elif action == "inject_jar":
            return self._action_inject_jar()
        elif action == "clear_jar":
            return self._action_clear_jar()
        else:
            return {"code": 0, "msg": "未知操作"}

    def searchContent(self, key, quick, pg="1"):
        key = key.lower()
        items = []
        for path in self.html_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if key in f.lower() and f.endswith(".html") and not f.startswith("__"):
                    full_path = os.path.join(path, f)
                    items.append({"vod_id": hashlib.md5(full_path.encode()).hexdigest()[:16], "vod_name": f + " (HTML)", "vod_remarks": "文件", "vod_pic": self.ICON_HTML})
        for path in self.py_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if key in f.lower() and f.endswith(".py") and not f.startswith("__"):
                    full_path = os.path.join(path, f)
                    items.append({"vod_id": hashlib.md5(full_path.encode()).hexdigest()[:16], "vod_name": f + " (Py)", "vod_remarks": "文件", "vod_pic": self.ICON_PY})
        for path in self.js_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if key in f.lower() and f.endswith(".js") and not f.startswith("__"):
                    full_path = os.path.join(path, f)
                    items.append({"vod_id": hashlib.md5(full_path.encode()).hexdigest()[:16], "vod_name": f + " (Js)", "vod_remarks": "文件", "vod_pic": self.ICON_JS})
        for path in self.jar_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if key in f.lower() and f.endswith(".jar") and not f.startswith("__"):
                    full_path = os.path.join(path, f)
                    items.append({"vod_id": hashlib.md5(full_path.encode()).hexdigest()[:16], "vod_name": f + " (Jar)", "vod_remarks": "文件", "vod_pic": self.ICON_JAR})
        return self._paged_result(items, pg)

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0, "url": ""}

    def destroy(self):
        pass

    # ==================== 核心 ====================
    def _load_target(self):
        if not os.path.exists(self.target_path):
            return {"sites": []}
        try:
            with open(self.target_path, 'r', encoding='utf-8-sig') as f:
                data = json.load(f)
                if not isinstance(data, dict):
                    return None
                if "sites" not in data or not isinstance(data["sites"], list):
                    data["sites"] = []
                return data
        except Exception:
            return None

    def _save_target(self, data):
        tmp_path = self.target_path + ".tmp"
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.target_path)

    def _is_generated(self, site):
        return site.get("key", "").startswith(self.GENERATED_PREFIX)

    def _site_kind(self, site):
        if not self._is_generated(site):
            return None
        if site.get("jar"):
            return "jar"
        if site.get("homePage"):
            return "html"
        api = site.get("api", "")
        if isinstance(api, str) and api.lower().endswith(".js"):
            return "js"
        return "py"

    def _get_injected_sites_raw(self):
        data = self._load_target()
        if data is None:
            return []
        return [s for s in data.get("sites", []) if self._is_generated(s)]

    def _detect_active_json(self):
        try:
            for port in range(9978, 9999):
                try:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/manage/configs",
                        headers={"Accept": "application/json"}
                    )
                    with urllib.request.urlopen(req, timeout=0.5) as resp:
                        data = json.loads(resp.read().decode())
                        for item in data.get("items", []):
                            if item.get("type") == 0 and item.get("active"):
                                url = item.get("url", "")
                                if url.startswith("file://"):
                                    return url[7:]
                                elif os.path.exists(url):
                                    return url
                except Exception:
                    continue
        except Exception:
            pass
        return None

    def _build_site(self, file_path, ext):
        full_name = os.path.basename(file_path)
        base_name = os.path.splitext(full_name)[0]

        target_dir = os.path.dirname(os.path.abspath(self.target_path))
        rel_path = os.path.relpath(file_path, target_dir)
        file_url = "./" + rel_path.replace(os.sep, "/")
        if rel_path == ".":
            file_url = "./" + full_name

        if ext == '.py':
            key = self.GENERATED_PREFIX + base_name
            display_name = full_name[:-3] + "ᵖʸ" if full_name.endswith(".py") else full_name + "ᵖʸ"
            site = {
                "key": key, "name": display_name, "type": 3, "api": file_url,
                "searchable": 1, "quickSearch": 1, "filterable": 1, "order_num": 0,
                "style": {"type": "rect", "ratio": 1.755}, "ext": ""
            }
        elif ext == '.js':
            key = self.GENERATED_PREFIX + "js_" + base_name
            display_name = base_name + "ʲˢ"
            site = {
                "key": key, "name": display_name, "type": 3, "api": file_url,
                "searchable": 1, "quickSearch": 1, "filterable": 1, "changeable": 0,
                "style": {"type": "rect", "ratio": 1.755}, "ext": ""
            }
        elif ext == '.jar':
            key = self.GENERATED_PREFIX + base_name
            display_name = base_name + "ʲᵃʳ"
            site = {
                "key": key, "name": display_name, "type": 3, "api": "csp_" + base_name,
                "jar": file_url, "searchable": 1, "quickSearch": 1, "filterable": 1,
                "changeable": 0, "style": {"type": "rect", "ratio": 1.755}, "ext": ""
            }
        else:
            key = self.GENERATED_PREFIX + base_name
            display_name = full_name[:-5] + "ʰᵗᵐˡ" if full_name.endswith(".html") else full_name + "ʰᵗᵐˡ"
            site = {
                "key": key, "name": display_name, "type": 3, "homePage": file_url
            }
        return site

    def _scan_html(self):
        sites = []
        for path in self.html_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if f.endswith(".html") and not f.startswith("__"):
                    sites.append(self._build_site(os.path.join(path, f), '.html'))
        return sites

    def _scan_py(self):
        sites = []
        for path in self.py_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if f.endswith(".py") and not f.startswith("__"):
                    sites.append(self._build_site(os.path.join(path, f), '.py'))
        return sites

    def _scan_js(self):
        sites = []
        for path in self.js_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if f.endswith(".js") and not f.startswith("__"):
                    sites.append(self._build_site(os.path.join(path, f), '.js'))
        return sites

    def _scan_jar(self):
        sites = []
        for path in self.jar_paths:
            if not os.path.exists(path):
                continue
            for f in sorted(os.listdir(path)):
                if f.endswith(".jar") and not f.startswith("__"):
                    sites.append(self._build_site(os.path.join(path, f), '.jar'))
        return sites

    # ---------- 全部 ----------
    def _action_inject_all(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        sites = data.get("sites", [])
        manual = [s for s in sites if not self._is_generated(s)]
        new_sites = self._scan_py() + self._scan_js() + self._scan_jar() + self._scan_html()
        data["sites"] = new_sites + manual
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": f"✅ 已写入 {len(new_sites)} 个站点到 {os.path.basename(self.target_path)}（Py + Js + Jar + Html，已置顶）\n⚠️请刷新"}

    def _action_clear_all(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        data["sites"] = [s for s in data.get("sites", []) if not self._is_generated(s)]
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": "🗑 已移除所有写入站点\n⚠️请刷新"}

    # ---------- Py ----------
    def _action_inject_py(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        sites = data.get("sites", [])
        kept = [s for s in sites if self._site_kind(s) != "py"]
        new_sites = self._scan_py()
        data["sites"] = new_sites + kept
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": f"✅ 已写入 {len(new_sites)} 个 Py 站点到 {os.path.basename(self.target_path)}\n⚠️请刷新"}

    def _action_clear_py(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        data["sites"] = [s for s in data.get("sites", []) if self._site_kind(s) != "py"]
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": "🗑 已移除 Py 站点\n⚠️请刷新"}

    # ---------- Js ----------
    def _action_inject_js(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        sites = data.get("sites", [])
        kept = [s for s in sites if self._site_kind(s) != "js"]
        new_sites = self._scan_js()
        data["sites"] = new_sites + kept
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": f"✅ 已写入 {len(new_sites)} 个 Js 站点到 {os.path.basename(self.target_path)}\n⚠️请刷新"}

    def _action_clear_js(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        data["sites"] = [s for s in data.get("sites", []) if self._site_kind(s) != "js"]
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": "🗑 已移除 Js 站点\n⚠️请刷新"}

    # ---------- Jar ----------
    def _action_inject_jar(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        sites = data.get("sites", [])
        kept = [s for s in sites if self._site_kind(s) != "jar"]
        new_sites = self._scan_jar()
        data["sites"] = new_sites + kept
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": f"✅ 已写入 {len(new_sites)} 个 Jar 站点到 {os.path.basename(self.target_path)}\n⚠️请刷新"}

    def _action_clear_jar(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        data["sites"] = [s for s in data.get("sites", []) if self._site_kind(s) != "jar"]
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": "🗑 已移除 Jar 站点\n⚠️请刷新"}

    # ---------- Html ----------
    def _action_inject_html(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        sites = data.get("sites", [])
        kept = [s for s in sites if self._site_kind(s) != "html"]
        new_sites = self._scan_html()
        data["sites"] = new_sites + kept
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": f"✅ 已写入 {len(new_sites)} 个 Html 站点到 {os.path.basename(self.target_path)}\n⚠️请刷新"}

    def _action_clear_html(self):
        data = self._load_target()
        if data is None:
            return {"code": 0, "msg": "❌ 读取配置失败（JSON 解析错误），已中止，原文件未改动"}
        data["sites"] = [s for s in data.get("sites", []) if self._site_kind(s) != "html"]
        self._save_target(data)
        self._reload_app()
        return {"code": 0, "msg": "🗑 已移除 Html 站点\n⚠️请刷新"}

    # ==================== 重载 ====================
    def _reload_app(self):
        try:
            for port in range(9978, 9999):
                try:
                    req = urllib.request.Request(f"http://127.0.0.1:{port}/manage/configs", headers={"Accept": "application/json"})
                    with urllib.request.urlopen(req, timeout=0.5) as resp:
                        data = json.loads(resp.read().decode())
                        for item in data.get("items", []):
                            if item.get("type") == 0 and item.get("active"):
                                url = item.get("url", "")
                                if url:
                                    reload_req = urllib.request.Request(
                                        f"http://127.0.0.1:{port}/manage/config/use?type=0&url={urllib.parse.quote(url)}"
                                    )
                                    with urllib.request.urlopen(reload_req, timeout=0.5):
                                        pass
                                    return
                except Exception:
                    continue
        except Exception:
            pass

    def _paged_result(self, items, pg):
        return {"list": items, "page": 1, "pagecount": 1, "total": len(items)}