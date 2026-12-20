import os, sys, json, time, pathlib, datetime as dt
from zoneinfo import ZoneInfo
import requests, pandas as pd
import config as C

TZ = ZoneInfo("Europe/Bratislava")
today = dt.datetime.now(TZ).date()
H = dict(C.HEADERS)
if os.getenv("UZ_TOKEN"):
    H["Authorization"] = "Bearer " + os.environ["UZ_TOKEN"]
pub = pathlib.Path("public"); pub.mkdir(exist_ok=True)
pathlib.Path("raw").mkdir(exist_ok=True)

names = list(C.STOPS); N = len(names)
idx = {n: i for i, n in enumerate(names)}

def make_pairs():
    pairs = []
    for a in names:
        for b in names:
            if a == b: continue
            if C.FULL_MATRIX or a in (names[0], names[-1]):
                pairs.append((a, b))
    return pairs

def direction(a, b): return "fwd" if idx[a] < idx[b] else "rev"
def pos(n, d): return idx[n] if d == "fwd" else N - 1 - idx[n]
DIR_TITLE = {"fwd": f"{names[0]} → {names[-1]}", "rev": f"{names[-1]} → {names[0]}"}

CLS_LABEL = {"C1": "1. trieda", "C2": "2. trieda",
             "Л": "Lux (Л)", "К": "Kupé (К)", "П": "Platzkart (П)"}
def norm_cls(c):
    return str(c).replace("С", "C").upper()

def fetch(a, b, date):
    r = requests.get(C.BASE_URL + C.TRIPS_PATH, headers=H, timeout=30,
        params={C.PARAM_FROM: C.STOPS[a], C.PARAM_TO: C.STOPS[b], C.PARAM_DATE: date})
    r.raise_for_status()
    return r.json()

def parse(data):   # UPRAV podla raw/sample.json
    trips = data.get("direct", data) if isinstance(data, dict) else data
    for t in trips:
        tr = t.get("train", {})
        for wc in tr.get("wagon_classes", []):
            yield {"train": str(tr.get("number")), "dep": t.get("departure_at"),
                   "cls": norm_cls(wc.get("id")), "free": wc.get("free_seats")}

rows, errors, saved = [], 0, False
for i in range(C.DAYS_AHEAD):
    date = (today + dt.timedelta(days=i)).isoformat()
    for a, b in make_pairs():
        try:
            data = fetch(a, b, date)
            if not saved:
                pathlib.Path("raw/sample.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2)); saved = True
            for x in parse(data):
                if C.TRAIN_NUMBERS and x["train"] not in C.TRAIN_NUMBERS: continue
                if C.CLASSES_SHOWN and x["cls"] not in C.CLASSES_SHOWN: continue
                rows.append({"date": date, "from": a, "to": b,
                             "dir": direction(a, b), **x})
        except requests.HTTPError as e:
            errors += 1
            print("HTTP", e.response.status_code, date, a, b)
            if e.response.status_code in (401, 403, 429): sys.exit(1)
        except Exception as e:
            errors += 1; print("ERR", date, a, b, e)
        time.sleep(C.SLEEP)

df = pd.DataFrame(rows)
if df.empty:
    print("Ziadne data"); sys.exit(1)
df["free"] = pd.to_numeric(df["free"], errors="coerce")
df.to_csv(pub / "uz.csv", index=False)

now = dt.datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
html = ["""<!doctype html><meta charset=utf-8><title>UZ obsadenosť</title>
<style>body{font-family:sans-serif;margin:20px}table{border-collapse:collapse;font-size:12px}
td,th{border:1px solid #ccc;padding:3px 6px;text-align:center}th{background:#f2f2f2}
.z{background:#c8f0c8}.o{background:#ffe8a8}.r{background:#ffb3b3}.n{color:#999}</style>"""]
html.append(f"<h1>Obsadenosť vlakov (UZ)</h1><p>Aktualizované: {now} · chýb: {errors} · "
            f"<a href='uz.csv'>CSV</a></p><p>Čísla = voľné miesta na úseku od odchodovej stanice po danú zastávku.</p>")

for d in ("fwd", "rev"):
    gd = df[df["dir"] == d]
    for train, g in gd.groupby("train"):
        dep = g["dep"].dropna().iloc[0] if g["dep"].notna().any() else ""
        html.append(f"<h2>{DIR_TITLE[d]} · vlak {train} {dep}</h2>")
        g = g.assign(pair=g["from"] + " → " + g["to"], clsl=g["cls"].map(lambda c: CLS_LABEL.get(c, c)))
        p = g.pivot_table(index="date", columns=["pair", "clsl"], values="free", aggfunc="sum")
        order = {(a + " → " + b): (pos(a, d), pos(b, d)) for a, b in make_pairs() if direction(a, b) == d}
        cls_order = [CLS_LABEL.get(c, c) for c in (C.CLASSES_SHOWN or [])]
        cols = sorted(p.columns, key=lambda c: (order.get(c[0], (99, 99)),
                      cls_order.index(c[1]) if c[1] in cls_order else 9))
        html.append(p[cols].to_html(na_rep="–", float_format="%.0f"))

html.append("""<script>document.querySelectorAll('td').forEach(c=>{
const v=parseInt(c.textContent);
if(isNaN(v)){c.className='n'}else if(v<=5){c.className='r'}else if(v<=20){c.className='o'}else{c.className='z'}});</script>""")
(pub / "index.html").write_text("\n".join(html), encoding="utf-8")
print("rows:", len(df), "errors:", errors)
