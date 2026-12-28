"""地方總預算彙編、中央政府總決算原檔自動下載（GitHub Actions）。
A. 主計總處「直轄市及縣市總預算彙編」https://www.dgbas.gov.tw/News.aspx?n=1525&sms=10694
   各年度內容頁 → 「○年度直轄市及縣(市)總預算彙編(excel)」→ raw/local_budget/<年>_縣市總預算彙編.<副檔名>
                 「附錄○年度鄉鎮市及直轄市原住民區總預算彙編(excel)」→ raw/local_budget/<年>_鄉鎮總預算彙編.<副檔名>
B. 主計總處「中央政府總決算」https://www.dgbas.gov.tw/News.aspx?n=3831&sms=11520
   各年度內容頁 →「16用途分析」（各機關歲出用途別決算分析表）→ raw/central_final/<年>_總決算歲出用途別決算分析表.<副檔名>
只補「程式庫尚無」的年度，既有檔案（含承辦人提供者）一律不覆蓋。優先 xlsx／xls，其次 ods。
輸出 opendata/sources/log.json。只下載，不寫入彙整表或儀表板。遵守 robots.txt。"""
import base64, glob, html, json, os, re, time, ssl, urllib.request, urllib.parse, urllib.error, urllib.robotparser
UA = "DGPA-salary-indicators/1.0 (+https://github.com/DGPA-DCB/salary-indicators)"
src = open("scripts/dgbas_fetch.py", encoding="utf-8").read()
exec(src[src.index("# --- 共用"):src.index("def ods_rows")])
B = "https://www.dgbas.gov.tw/"
os.makedirs("opendata/sources", exist_ok=True)
log = {"run": time.strftime("%Y-%m-%d %H:%M"), "local": [], "final": [], "errors": []}
PREF = {"xlsx": 0, "xls": 1, "ods": 2}

def items(lst_url, n):
    p = get(lst_url).decode("utf-8", "replace"); out = {}
    for h, t in re.findall(r'href="(News_Content\.aspx\?n=%s&(?:amp;)?s=\d+)"[^>]*title="([^"]+)"' % n, p) + \
                re.findall(r'href="(News_Content\.aspx\?n=%s&(?:amp;)?s=\d+)"[^>]*>\s*([^<]+?)\s*<' % n, p):
        m = re.match(r"\s*(\d{2,3})年度", html.unescape(t))
        if m: out.setdefault(int(m.group(1)), (B + html.unescape(h), re.sub(r"\s+", "", html.unescape(t))))
    return out

def files(page_url):
    """回傳 [(檔名, 副檔名, 下載網址)]；Download.ashx 由參數 u 解出檔名。"""
    p = get(page_url).decode("utf-8", "replace"); res = []
    for h in re.findall(r'href="([^"]+)"', p):
        h = html.unescape(h); full = h if h.startswith("http") else urllib.parse.urljoin(B, h)
        name = None
        if "Download.ashx" in h:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(h).query).get("u", [""])[0]
            try: name = base64.b64decode(q + "=" * (-len(q) % 4)).decode("utf-8", "replace").rsplit("/", 1)[-1]
            except Exception: name = None
        elif re.search(r"\.(xlsx?|ods)$", h, re.I):
            name = urllib.parse.unquote(h).rsplit("/", 1)[-1]
        if name:
            ext = name.rsplit(".", 1)[-1].lower()
            if ext in PREF: res.append((name, ext, full))
    return res

def have(pattern): return bool(glob.glob(pattern))

def save(url, path):
    d = get(url)
    if len(d) < 2000 or d[:15].lower().startswith(b"<!doctype") or d[:5].lower() == b"<html":
        raise RuntimeError(f"回應不是檔案（{len(d)} bytes）")
    open(path, "wb").write(d); return len(d)

def best(cands):
    return sorted(cands, key=lambda x: PREF[x[1]])[0] if cands else None

# A. 地方總預算彙編
try:
    for y, (u, t) in sorted(items(B + "News.aspx?n=1525&sms=10694", 1525).items()):
        if y < 100: continue
        need = {k: not have(f"raw/local_budget/{y}_{k}總預算彙編.*") for k in ("縣市", "鄉鎮")}
        rec = {"year": y, "title": t, "url": u}
        if not any(need.values()): rec["result"] = "已有"; log["local"].append(rec); continue
        fl = files(u); time.sleep(1)
        for k in ("縣市", "鄉鎮"):
            if not need[k]: continue
            c = [f for f in fl if (f[0].startswith("附錄") or "鄉鎮" in f[0]) == (k == "鄉鎮") and "總預算彙編" in f[0]]
            b = best(c)
            if not b: rec[k] = "內容頁無試算表檔"; continue
            try:
                n = save(b[2], f"raw/local_budget/{y}_{k}總預算彙編.{b[1]}"); rec[k] = f"已下載 {b[0]}（{n:,} bytes）"
            except Exception as e: rec[k] = f"下載失敗：{str(e)[:150]}"
            time.sleep(1)
        log["local"].append(rec)
except Exception as e: log["errors"].append({"step": "local", "err": str(e)[:300]})

# B. 中央政府總決算 用途別決算分析表
try:
    for y, (u, t) in sorted(items(B + "News.aspx?n=3831&sms=11520", 3831).items()):
        if y < 100: continue
        rec = {"year": y, "url": u}
        if have(f"raw/central_final/{y}_總決算歲出用途別決算分析表.*"): rec["result"] = "已有"; log["final"].append(rec); continue
        fl = files(u); time.sleep(1)
        c = [f for f in fl if re.search(r"用途分析|用途別決算分析|用途別科目決算分析", f[0])]
        b = best(c)
        if not b: rec["result"] = "內容頁找不到用途分析表"; log["final"].append(rec); continue
        try:
            n = save(b[2], f"raw/central_final/{y}_總決算歲出用途別決算分析表.{b[1]}"); rec["result"] = f"已下載 {b[0]}（{n:,} bytes）"
        except Exception as e: rec["result"] = f"下載失敗：{str(e)[:150]}"
        log["final"].append(rec); time.sleep(1)
except Exception as e: log["errors"].append({"step": "final", "err": str(e)[:300]})

json.dump(log, open("opendata/sources/log.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(log["errors"], ensure_ascii=False), [r for r in log["local"] + log["final"] if r.get("result") != "已有"])
