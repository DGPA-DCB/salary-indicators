"""探勘：主計總處網站中「地方總預算彙編」「中央政府總決算」清單頁位置。"""
import re,json,traceback,os,html,time,ssl,urllib.request,urllib.parse,urllib.error,urllib.robotparser
UA = "DGPA-salary-indicators/1.0 (+https://github.com/DGPA-DCB/salary-indicators)"
os.makedirs('opendata/probe',exist_ok=True)
out={"err":[],"pages":{}}
src=open('scripts/dgbas_fetch.py',encoding='utf-8').read(); exec(src[src.index("# --- 共用"):src.index("def ods_rows")])
B="https://www.dgbas.gov.tw/"
KW=re.compile(r"預算|決算|彙編")
def links(u):
    p=get(u).decode("utf-8","replace")
    res=[]
    for h,inner in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',p,re.S):
        t=re.sub(r"\s+","",html.unescape(re.sub(r"<[^>]+>","",inner)))
        if KW.search(t) and len(t)<60: res.append([t,html.unescape(h)])
    for h,t in re.findall(r'<a[^>]+href="([^"]+)"[^>]*title="([^"]+)"',p):
        if KW.search(t): res.append([t,html.unescape(h)])
    return res
for u in [B, B+"News.aspx?n=3625&sms=11333", B+"SiteMap.aspx", B+"cp.aspx?n=1"]:
    try: out["pages"][u]=links(u); time.sleep(1)
    except Exception: out["err"].append([u,traceback.format_exc()[-300:]])
# 追一層：名稱含彙編、總決算、地方 的清單
cand={}
for u,ls in out["pages"].items():
    for t,h in ls:
        if re.search(r"彙編|總決算|地方|縣",t) and ("News.aspx" in h or "cp.aspx" in h or "Default" in h or h.startswith("/") or h.startswith("News")):
            cand[t]=h if h.startswith("http") else B+h.lstrip("/")
out["cand"]=cand
out["sub"]={}
for t,u in list(cand.items())[:15]:
    try: out["sub"][t]={"url":u,"links":links(u)[:80]}; time.sleep(1)
    except Exception: out["err"].append([u,traceback.format_exc()[-300:]])
json.dump(out,open("opendata/probe/out.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
