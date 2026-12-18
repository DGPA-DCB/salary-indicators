"""中央政府總預算（法定）「各機關歲出一級用途別科目分析總表」下載（GitHub Actions）。
來源：主計總處「中央政府總預算」清單 https://www.dgbas.gov.tw/News.aspx?n=3625&sms=11333
1. 讀清單各頁，取得各年度項目（總預算案、總預算〔法定〕、追加預算等）連結，全部記入 log。
2. 法定預算（標題含「總預算」但不含「案」）及追加預算：進入內容頁，下載「各機關歲出一級用途別科目分析總表」
   （優先 xlsx，其次 xls、ods，並保留 PDF 連結），存於 raw/budget_ref/<年度>_<類別>/。
3. 輸出 opendata/budget_ref/log.json。只下載，不寫入彙整表或儀表板。遵守 robots.txt。"""
import json, os, re, time, ssl, urllib.request, urllib.parse, urllib.error, urllib.robotparser
UA = "DGPA-salary-indicators/1.0 (+https://github.com/DGPA-DCB/salary-indicators)"
src =open("scripts/dgbas_fetch.py", encoding="utf-8").read()
helpers = src[src.index("# --- 共用"):src.index("def ods_rows")]
exec(helpers)

BASE = "https://www.dgbas.gov.tw/"
LIST = BASE + "News.aspx?n=3625&sms=11333"
OUT = "opendata/budget_ref"; RAW = "raw/budget_ref"
os.makedirs(OUT, exist_ok=True); os.makedirs(RAW, exist_ok=True)
log = {"run": time.strftime("%Y-%m-%d %H:%M"), "list": [], "items": [], "errors": []}

def page_items(html):
    out = []
    for h, t in re.findall(r'href="(News_Content\.aspx\?n=3625&(?:amp;)?s=\d+)"[^>]*>\s*([^<]{4,120}?)\s*<', html):
        out.append((BASE + h.replace("&amp;", "&"), re.sub(r"\s+", "", t)))
    for h, t in re.findall(r'href="(News_Content\.aspx\?n=3625&(?:amp;)?s=\d+)"[^>]*title="([^"]{4,120})"', html):
        out.append((BASE + h.replace("&amp;", "&"), re.sub(r"\s+", "", t)))
    return out

seen = {}
for p in range(1, 9):
    urls = [LIST] if p == 1 else [LIST + f"&page={p}&PageSize=20", LIST + f"&page={p}"]
    got = False
    for u in urls:
        try:
            html = get(u).decode("utf-8", "replace")
        except Exception as e:
            log["errors"].append({"list": u, "err": str(e)[:200]}); continue
        new = [(h, t) for h, t in page_items(html) if h not in seen]
        if new:
            for h, t in new: seen[h] = t
            log["list"].append({"page": p, "url": u, "n": len(new)}); got = True; break
    if not got and p > 1: break
    time.sleep(1)

def pick_links(html):
    links = re.findall(r'href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    res = {}
    for h, inner in links:
        name = urllib.parse.unquote(h)
        txt = re.sub(r"<[^>]+>|\s+", "", inner)
        if "各機關歲出一級用途別科目分析總表" in name or ("各機關歲出一級用途別科目分析總表" in txt):
            ext = name.rsplit(".", 1)[-1].lower()
            if ext in ("xlsx", "xls", "ods", "pdf"):
                full = h if h.startswith("http") else urllib.parse.urljoin(BASE, h)
                res.setdefault(ext, full)
    return res

for url, title in seen.items():
    m = re.match(r"(\d{2,3})年度", title)
    item = {"title": title, "url": url, "year": int(m.group(1)) if m else None}
    kind = "案" if title.endswith("案") or "預算案" in title else ("追加" if "追加" in title else ("特別" if "特別" in title else "法定"))
    item["kind"] = kind
    if kind in ("法定", "追加") and item["year"]:
        try:
            html = get(url).decode("utf-8", "replace")
            links = pick_links(html); item["links"] = links
            for ext in ("xlsx", "xls", "ods"):
                if ext in links:
                    try:
                        b = get(links[ext])
                    except Exception as e:
                        item.setdefault("tried", []).append(f"{ext}: {str(e)[:80]}"); continue
                    d = f"{RAW}/{item['year']}_{kind}"
                    os.makedirs(d, exist_ok=True)
                    fn = f"{d}/各機關歲出一級用途別科目分析總表.{ext}"
                    open(fn, "wb").write(b); item["saved"] = fn; item["bytes"] = len(b); break
            if "saved" not in item: item["note"] = "內容頁未找到各機關歲出一級用途別科目分析總表"
        except Exception as e:
            item["error"] = str(e)[:300]
        time.sleep(1)
    log["items"].append(item)

log["items"].sort(key=lambda x: (x["year"] or 0, x["kind"]))
json.dump(log, open(f"{OUT}/log.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps([(i["year"], i["kind"], i.get("saved") or i.get("note") or i.get("error")) for i in log["items"]], ensure_ascii=False))
