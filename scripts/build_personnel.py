"""人事費共用明細資料（表5、表7及自訂統計表共用）。
輸入（均為官方原檔）：
  raw/local_budget/<年>_縣市總預算彙編.xls(x)、<年>_鄉鎮總預算彙編.xls(x)   主計總處各直轄市及縣(市)總預算彙編「用途別」工作表
  raw/central_final/<年>_總決算歲出用途別決算分析表.xls                     中央政府總決算各機關歲出用途別決算分析（總）表
  raw/budget_ref/<年>_法定/各機關歲出一級用途別科目分析總表.xls(x)            中央政府總預算參考表「各機關歲出一級用途別科目分析總表」
  raw/central_budget_seed.json                                              尚無原檔年度之法定預算（取自原表7，標示未核對）
輸出：opendata/personnel/personnel.json（金額單位：千元）。只整理資料與勾稽，不寫入彙整表。"""
import glob, json, os, re, time
import xlrd, openpyxl

OUT = "opendata/personnel"; os.makedirs(OUT, exist_ok=True)
checks = []
def chk(kind, year, msg, ok=False): checks.append({"kind": kind, "year": year, "ok": ok, "msg": msg})
def clean(s): return re.sub(r"[\s\u3000]", "", str(s if s is not None else ""))
def num(v):
    if v is None: return None
    if isinstance(v, (int, float)): return float(v)
    s = str(v).replace(",", "").strip()
    if s in ("", "-", "－", "_", "None"): return None
    try: return float(s)
    except ValueError: return None
def rows_of(f, sheet=None, idx=0):
    if f.endswith(".xls"):
        b = xlrd.open_workbook(f); s = b.sheet_by_name(sheet) if sheet else b.sheet_by_index(idx)
        return [[c.value for c in s.row(r)] for r in range(s.nrows)]
    w = openpyxl.load_workbook(f, data_only=True, read_only=True)
    ws = w[sheet] if sheet else w.worksheets[idx]
    return [list(r) for r in ws.iter_rows(values_only=True)]
def sheets_of(f):
    return xlrd.open_workbook(f, on_demand=True).sheet_names() if f.endswith(".xls") else openpyxl.load_workbook(f, read_only=True).sheetnames

# ---------------- 地方：各直轄市及縣(市)總預算彙編 ----------------
COUNTIES = [("臺北市", "直轄市"), ("高雄市", "直轄市"), ("新北市", "直轄市"), ("臺中市", "直轄市"), ("臺南市", "直轄市"), ("桃園市", "直轄市"),
            ("宜蘭縣", "臺灣省"), ("新竹縣", "臺灣省"), ("苗栗縣", "臺灣省"), ("彰化縣", "臺灣省"), ("南投縣", "臺灣省"), ("雲林縣", "臺灣省"), ("嘉義縣", "臺灣省"),
            ("屏東縣", "臺灣省"), ("臺東縣", "臺灣省"), ("花蓮縣", "臺灣省"), ("澎湖縣", "臺灣省"), ("基隆市", "臺灣省"), ("新竹市", "臺灣省"), ("嘉義市", "臺灣省"),
            ("金門縣", "福建省"), ("連江縣", "福建省")]
C_ALIAS = {"桃園縣": "桃園市"}
local = {}
for f in sorted(glob.glob("raw/local_budget/*_縣市總預算彙編.*")):
    y = int(os.path.basename(f)[:3]); d = {}; tot = None
    for r in rows_of(f, "用途別"):
        n = C_ALIAS.get(clean(r[0]), clean(r[0])); e, p = num(r[1] if len(r) > 1 else None), num(r[2] if len(r) > 2 else None)
        if e is None: continue
        if n == "總計": tot = [e, p or 0.0]
        elif n in dict(COUNTIES): d[n] = [e, p or 0.0]
    town = None
    ft = glob.glob(f"raw/local_budget/{y}_鄉鎮總預算彙編.*")
    if ft:
        sh = [s for s in sheets_of(ft[0]) if "用途別" in s]
        for r in rows_of(ft[0], sh[0]):
            if clean(r[0]) == "總計" and num(r[1]) is not None: town = [num(r[1]), num(r[2]) or 0.0]; break
    miss = [c for c, _ in COUNTIES if c not in d]
    if miss: chk("local", y, "缺少縣市：" + "、".join(miss))
    if tot:
        se = sum(v[0] for v in d.values()); sp = sum(v[1] for v in d.values())
        ok = abs(se - tot[0]) < 1 and abs(sp - tot[1]) < 1
        chk("local", y, f"22縣市加總 歲出{se:,.0f}／人事費{sp:,.0f}千元；原表總計 {tot[0]:,.0f}／{tot[1]:,.0f}千元", ok)
    local[y] = {"county": d, "total_src": tot, "town": town, "src": f, "town_src": ft[0] if ft else None}

# ---------------- 中央：主管機關對照 ----------------
AGENCIES = [
    ("總統府", "總統府主管", []), ("行政院", "行政院主管", []), ("立法院", "立法院主管", []), ("司法院", "司法院主管", []),
    ("考試院", "考試院主管", []), ("監察院", "監察院主管", []), ("內政部", "內政部主管", []), ("外交部", "外交部主管", []),
    ("國防部", "國防部主管", []), ("財政部", "財政部主管", []), ("教育部", "教育部主管", []), ("法務部", "法務部主管", []),
    ("經濟部", "經濟部主管", []), ("交通部", "交通部主管", []), ("蒙藏委員會", "蒙藏委員會主管(106年行政院組織調整)", []),
    ("勞動部", "勞動部主管", ["勞工委員會"]), ("僑務委員會", "僑務委員會主管", []),
    ("原子能委員會", "原子能委員會(112.9.27改制為核能安全委員會)行政院主管", ["核能安全委員會"]),
    ("農業部", "農業部(112年以前為農業委員會)主管", ["農業委員會"]), ("衛生福利部", "衛生福利部主管", ["衛生署"]),
    ("環境部", "環境部(112年以前為環境保護署)主管", ["環境保護署"]), ("文化部", "文化部主管", []),
    ("數位發展部", "數位發展部主管(111.8.27成立)", []), ("運動部", "運動部主管", []),
    ("國家科學及技術委員會", "國家科學及技術委員會(111年以前為科技部)主管", ["科技部", "國家科學委員會"]),
    ("金融監督管理委員會", "金融監督管理委員會主管", []), ("海洋委員會", "海洋委員會主管(107.4.28以前海岸巡防署主管)", ["海岸巡防署"]),
    ("國軍退除役官兵輔導委員會", "國軍退除役官兵輔導委員會主管", []), ("省市地方政府", "省市地方政府", ["直轄市及縣市政府"]),
    ("調整軍公教人員待遇準備", "調整軍公教人員待遇準備", []), ("保留數", "保留數", [])]
AKEY = {}
for k, _, al in AGENCIES:
    for n in [k] + al: AKEY[n] = k
def agency_key(name):
    n = clean(name); n = re.split(r"[\(（]", n)[0].replace("主管", "")
    return AKEY.get(n), n

def central_final(f):
    y = int(os.path.basename(f)[:3]); names = sheets_of(f)
    out, extra, tot = {}, {}, None
    if y <= 104:
        R = rows_of(f, "Sheet1")
        hdr = next(15 + [clean(x) for x in r[15:]].index("合計") for r in R[:10] if "合計" in [clean(x) for x in r[15:]])
        for r in R:
            if clean(r[1]) or clean(r[2]): continue
            nm = clean(r[4]); v = num(r[5])
            if "合" in nm and "計" in nm and v is not None and tot is None: tot = (v / 1000, num(r[hdr]) / 1000)
            elif clean(r[0]) and nm:
                k, raw = agency_key(nm)
                if k: out.setdefault(k, (v or 0) / 1000)
                elif v: extra[raw] = v / 1000
    else:
        R = rows_of(f, "總表" if "總表" in names else ("Sheet1" if "Sheet1" in names else names[0]))
        for r in R:
            r = list(r) + [None] * (4 - len(r))
            if isinstance(r[2], int) and not isinstance(r[2], bool): r[2] = float(r[2])
            nm = clean(r[1]); v = num(r[3])
            if not nm: continue
            if "合" in nm and "計" in nm and isinstance(r[2], float):
                if tot is None: tot = ((v or 0) / 1000, r[2] / 1000)
                continue
            if not isinstance(r[2], float) and num(r[2]) is None and v is None: continue
            k, raw = agency_key(nm)
            if k: out.setdefault(k, (v or 0) / 1000)
            elif v: extra[raw] = v / 1000
    return y, out, extra, tot

def central_budget(f):
    R = rows_of(f); pc = None; namec = None
    for r in R[:12]:
        cs = [clean(x) for x in r]
        if "人事費" in cs: pc = cs.index("人事費")
        if "名稱" in cs: namec = cs.index("名稱")
        if pc is not None and namec is not None: break
    if namec is None: namec = 1
    out, extra, tot = {}, {}, None
    for r in R:
        if pc is None or len(r) <= pc: continue
        kuan = clean(r[0]); nm = clean(r[namec]) if namec is not None and namec < len(r) else ""
        v = num(r[pc])
        sub = clean(r[1]) if namec == 2 else ""
        if not kuan and (("合" in nm and "計" in nm) or (nm == "" and v)) and tot is None and v:
            tot = v; continue
        if not kuan or sub or not re.match(r"^\d+(\.0)?$", kuan) or not nm: continue
        k, raw = agency_key(nm)
        if k: out.setdefault(k, v or 0.0)
        elif v: extra[raw] = v
    return out, extra, tot

central = {}
_cf = {}
for f in sorted(glob.glob("raw/central_final/*_總決算歲出用途別決算分析表.*")):
    if f.rsplit(".", 1)[-1] in ("xls", "xlsx"): _cf.setdefault(os.path.basename(f)[:3], f)   # 同年度優先 .xls
for f in [_cf[k] for k in sorted(_cf)]:
    y, out, extra, tot = central_final(f)
    c = central.setdefault(y, {}); c["final"] = out; c["final_src"] = f; c["final_total_src"] = tot[0] if tot else None
    c["expenditure_total"] = tot[1] if tot else None
    s = sum(out.values())
    chk("central_final", y, f"各主管加總{s:,.1f}千元；原表合計{tot[0]:,.1f}千元" + (f"；未對照列：{extra}" if extra else ""), bool(tot and abs(s - tot[0]) < 2 and not extra))
for f in sorted(glob.glob("raw/budget_ref/*_法定/各機關歲出一級用途別科目分析總表.*")):
    y = int(os.path.basename(os.path.dirname(f))[:3])
    out, extra, tot = central_budget(f)
    c = central.setdefault(y, {}); c["budget"] = out; c["budget_src"] = f; c["budget_total_src"] = tot; c["budget_basis"] = "主計總處原檔"
    s = sum(out.values())
    chk("central_budget", y, f"各主管加總{s:,.0f}千元；原表合計{(tot or 0):,.0f}千元" + (f"；未對照列：{extra}" if extra else ""), bool(tot and abs(s - tot) < 2 and not extra))
seed = json.load(open("raw/central_budget_seed.json", encoding="utf-8")) if os.path.exists("raw/central_budget_seed.json") else {}
for ys, v in seed.get("years", {}).items():
    y = int(ys); c = central.setdefault(y, {})
    if "budget" not in c:
        c["budget"] = v; c["budget_src"] = seed.get("source"); c["budget_basis"] = "原表7數值（未與主計總處原檔核對）"
        c["budget_total_src"] = None
        chk("central_budget", y, "尚無主計總處原檔，暫用原表7數值（未核對）")

res = {"generated": time.strftime("%Y-%m-%d %H:%M"), "unit": "千元",
       "local": {"counties": [{"name": n, "group": g} for n, g in COUNTIES], "years": {str(k): v for k, v in sorted(local.items())}},
       "central": {"agencies": [{"key": k, "label": lb} for k, lb, _ in AGENCIES], "years": {str(k): v for k, v in sorted(central.items())}},
       "checks": checks}
json.dump(res, open(f"{OUT}/personnel.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
bad = [c for c in checks if not c["ok"]]
print(f"地方 {len(local)} 年、中央 {len(central)} 年；勾稽不符 {len(bad)} 項")
for c in bad: print(" ", c)
