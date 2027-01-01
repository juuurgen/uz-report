import sys, re, json, time, uuid, random, pathlib, glob, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
from curl_cffi import requests as cr
import pandas as pd
import config as C
import rules as R

TZ = ZoneInfo("Europe/Bratislava")
KYIV = ZoneInfo("Europe/Kyiv")
today = dt.datetime.now(TZ).date()
STATE_URL = "https://juuurgen.github.io/uz-report/state.json"
TFMT = "%Y-%m-%dT%H:%M"

names = list(C.STATIONS); N = len(names)
idx = {n: i for i, n in enumerate(names)}
MISSING = "vypredané / chyba"
ok = set()

IMPS = ["safari17_0", "chrome"]
imp_i = 0
S = None
def new_session(rotate=False):
    global S, imp_i
    if rotate:
        imp_i += 1
    imp = IMPS[imp_i % len(IMPS)]
    S = cr.Session(impersonate=imp)
    S.headers.update({
        "accept": "application/json", "accept-language": "en",
        "origin": "https://booking.uz.gov.ua", "referer": "https://booking.uz.gov.ua/",
        "x-client-locale": "en", "x-session-id": str(uuid.uuid4()),
        "x-user-agent": "UZ/2 Web/1 User/guest"})
    print("session:", imp)

class Captcha(Exception): pass

def make_pairs():
    if C.FULL_MATRIX:
        return [(a, b) for a in names for b in names if a != b]
    org = names[0]
    fwd = [(org, b) for b in names[1:]]
    rev = [(a, org) for a in names[1:]]
    return fwd + rev

def direction(a, b): return "fwd" if idx[a] < idx[b] else "rev"
def pos(n, d): return idx[n] if d == "fwd" else N - 1 - idx[n]
DIR_TITLE = {"fwd": f"{names[0]} → {names[-1]}", "rev": f"{names[-1]} → {names[0]}"}

CLS_LABEL = {"C1": "1. trieda", "C2": "2. trieda",
             "Л": "Lux (Л)", "К": "Kupé (К)", "П": "Platzkart (П)"}
def norm_cls(c):
    return str(c).replace("С", "C").upper()

def train_no(s):
    m = re.match(r"\d+", s)
    return m.group() if m else s

def fetch(a, b, date):
    r = S.get(C.BASE_URL + "/trips", timeout=30, params={
        "with_transfers": 0, "with_mixed_transfers": 0, "date": date,
        "station_from_id": C.STATIONS[a], "station_to_id": C.STATIONS[b]})
    if r.status_code == 441:
        raise Captcha()
    if r.status_code != 200:
        raise RuntimeError("HTTP %s" % r.status_code)
    return r.json()

def parse(data):
    for t in (data.get("direct") or []):
        tr = t.get("train", {})
        dep = ""
        if t.get("depart_at"):
            dep = dt.datetime.fromtimestamp(t["depart_at"], KYIV).strftime("%H:%M")
        for wc in tr.get("wagon_classes", []):
            yield {"train": str(tr.get("number")), "dep": dep,
                   "cls": norm_cls(wc.get("id")), "free": wc.get("free_seats")}

pairs = make_pairs()
all_dates = [(today + dt.timedelta(days=i)).isoformat() for i in range(C.DAYS_AHEAD)]

def collect(shard):
    pathlib.Path("raw").mkdir(exist_ok=True)
    if pathlib.Path("prev", f"shard_{shard}.json").exists():
        print("Cast", shard, "je uz hotova z predchadzajuceho pokusu")
        return
    new_session()
    my_dates = all_dates[shard::C.SHARDS]
    rows, done, errors, captchas, blocked = [], [], 0, 0, False
    for date in my_dates:
        if blocked: break
        for a, b in pairs:
            data = None
            for attempt in range(3):
                try:
                    data = fetch(a, b, date); break
                except Captcha:
                    captchas += 1
                    print("CAPTCHA", date, a, b, "pokus", attempt + 1)
                    if not done and attempt >= 1:
                        print("Blokovane uz na zaciatku, koncim (workflow skusi novy server)")
                        sys.exit(3)
                    time.sleep(C.CAPTCHA_WAIT_START if not done else C.CAPTCHA_WAIT * (attempt + 1))
                    new_session(rotate=True)
                except Exception as e:
                    errors += 1; print("ERR", date, a, b, e); break
            else:
                blocked = True; break
            if data is not None:
                done.append([date, a, b])
                for x in parse(data):
                    if C.TRAIN_NUMBERS and train_no(x["train"]) not in C.TRAIN_NUMBERS: continue
                    if C.CLASSES_SHOWN and x["cls"] not in C.CLASSES_SHOWN: continue
                    rows.append({"date": date, "from": a, "to": b,
                                 "dir": direction(a, b), **x})
            time.sleep(C.SLEEP + random.random() * C.JITTER)
    if not done:
        print("Ziadne data"); sys.exit(1)
    out = {"shard": shard, "t": dt.datetime.now(TZ).strftime(TFMT), "rows": rows, "ok": done,
           "errors": errors, "captchas": captchas, "blocked": blocked}
    pathlib.Path("raw", f"shard_{shard}.json").write_text(
        json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("Cast", shard, "hotova: dotazov", len(done), "riadkov", len(rows),
          "chyb", errors, "captcha", captchas)

def status(g, date, a, b):
    if (date, a, b) not in ok:
        return None
    s = g[(g["date"] == date) & (g["from"] == a) & (g["to"] == b)]
    if s.empty:
        return "obs"
    fr = s["free"].fillna(0)
    isfirst = s["cls"].isin(R.FIRST_CLASS)
    if fr[~isfirst].sum() > 0:
        return ""
    if fr[isfirst].sum() > 0:
        return "1"
    return "obs"

def decide(g, date, d, tdates):
    sts = []
    for s in R.KEY_STATIONS:
        a, b = (names[0], s) if d == "fwd" else (s, names[0])
        sts.append(status(g, date, a, b))
    if None in sts or date not in tdates:
        return R.LEVELS["?"], ""
    lvl, ban = R.RULES[tuple(sts)]
    return R.LEVELS[lvl], R.BAN[d].get(ban, "")

def load_prev():
    try:
        url = STATE_URL + "?x=" + str(int(time.time()))
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print("Predchadzajuci stav nedostupny:", e)
        return None

def fmt_t(t):
    return dt.datetime.strptime(t, TFMT).strftime("%d.%m. %H:%M")

def render():
    global ok
    pub = pathlib.Path("public"); pub.mkdir(exist_ok=True)
    files = sorted(glob.glob("shards/**/shard_*.json", recursive=True))
    loaded, seen = [], set()
    for f in files:
        d0 = json.loads(pathlib.Path(f).read_text(encoding="utf-8"))
        if d0["shard"] in seen: continue
        seen.add(d0["shard"]); loaded.append(d0)
    if not loaded:
        print("Ziadne casti zberu"); sys.exit(1)

    rows, ok_t = [], {}
    for d0 in loaded:
        for r in d0["rows"]:
            r2 = dict(r); r2["t"] = d0["t"]; rows.append(r2)
        for x in d0["ok"]:
            ok_t[(x[0], x[1], x[2])] = d0["t"]

    carried = {}
    prev = load_prev()
    if prev:
        dset = set(all_dates)
        for x in prev.get("ok", []):
            k = (x[0], x[1], x[2])
            if k[0] in dset and k not in ok_t:
                ok_t[k] = x[3]; carried[k] = x[3]
        for r in prev.get("rows", []):
            if (r["date"], r["from"], r["to"]) in carried:
                rows.append(r)
    ok = set(ok_t)
    stale_by_date = {}
    for (d1, a1, b1), t in carried.items():
        stale_by_date[d1] = min(stale_by_date.get(d1, t), t)

    errors = sum(d0["errors"] for d0 in loaded)
    captchas = sum(d0["captchas"] for d0 in loaded)
    missing = C.SHARDS - len(loaded)
    blocked = missing > 0 or any(d0["blocked"] for d0 in loaded)
    print("casti:", len(loaded), "z", C.SHARDS, "chyb", errors, "captcha", captchas,
          "prenesenych usekov:", len(carried))

    state = {"rows": rows, "ok": [[k[0], k[1], k[2], t] for k, t in ok_t.items()]}
    (pub / "state.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    df = pd.DataFrame(rows)
    if df.empty:
        print("Ziadne data"); sys.exit(1)
    df["free"] = pd.to_numeric(df["free"], errors="coerce")
    df.to_csv(pub / "uz.csv", index=False)

    now = dt.datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
    html = ["""<!doctype html><meta charset=utf-8><title>UZ obsadenosť</title>
<style>body{font-family:sans-serif;margin:20px}table{border-collapse:collapse;font-size:12px}
td,th{border:1px solid #ccc;padding:3px 6px;text-align:center}th{background:#f2f2f2}
.z{background:#c8f0c8}.o{background:#ffe8a8}.r{background:#ffb3b3}.n{color:#999}
.v{background:#e6e6e6;color:#a00;font-size:10px}
.pN{background:#92d050;font-weight:bold}.p2{background:#ffff00;font-weight:bold}.p3{background:#ffc000;font-weight:bold}
.p4{background:#ff0000;color:#fff;font-weight:bold}.p5{background:#da70d6;font-weight:bold}.pZ{background:#a6a6a6;font-weight:bold}.pq{background:#eee;color:#666}
.w{background:#ffe0e0;padding:8px}td.st{background:#ffe0e0;color:#a00;font-weight:bold;white-space:nowrap}
.box{background:#eef4ff;border:1px solid #9bb8f0;padding:8px 12px;margin:10px 0;font-size:13px}</style>"""]
    html.append(f"<h1>Obsadenosť vlakov (UZ)</h1><p>Aktualizované: {now} · chýb: {errors} · captcha: {captchas} · "
                f"<a href='uz.csv'>CSV</a></p>")
    html.append("<div class=box><b>Automatická aktualizácia</b><br>"
                "Stránka sa aktualizuje 12× denne, každé 2 hodiny (0:00, 2:00, 4:00, …, 22:00 SEČ; v lete o hodinu neskôr). "
                "Zber zvyčajne trvá do 15 minút, pri opakovaných pokusoch aj dlhšie.<br>"
                "Ak UZ zber zablokuje (captcha), pre dotknuté dni zostanú zobrazené posledné známe údaje. Označené sú ⚠ v stĺpci „Aktuálnosť“ "
                "s časom, od kedy sú údaje staré, a pri ďalšej aktualizácii sa skúsia obnoviť. "
                "Ak pre deň nie sú žiadne staršie údaje, je tam „? bez dát“. "
                "Ak sa nenačíta nič, stránka zostane vo svojej predchádzajúcej verzii.<br>"
                "Čas poslednej aktualizácie je v riadku „Aktualizované“ vyššie.</div>")
    html.append(f"<p>Čísla = voľné miesta na úseku. "
                f"„{MISSING}“ = UZ nevrátilo žiadne miesta (vypredané, vlak nejazdí alebo chyba zberu). "
                f"Stĺpec „Uplatniť“ vychádza z tabuľky pravidiel: obs = obsadené, 1 = zostala len 1. trieda, prázdne = voľné.</p>")
    html.append("<p><b>Legenda:</b> N nevybráno · 2 normál · 3 stred · 4 špička · 5 superšpička · Z zákaz predaja · ? bez dát · ⚠ staršie údaje</p>")
    if carried or blocked:
        html.append("<p class=w>Pre časť dní sa nepodarilo načítať nové údaje (captcha UZ). Tam, kde existovali staršie údaje, sú zobrazené a označené ⚠ v stĺpci „Aktuálnosť“; inak je „? bez dát“.</p>")

    for d in ("fwd", "rev"):
        gd = df[df["dir"] == d]
        for train, g in gd.groupby("train"):
            html.append(f"<h2>{DIR_TITLE[d]} · vlak {train}</h2>")
            tdates = set(g["date"])
            g = g.assign(pair=g["from"] + " → " + g["to"], clsl=g["cls"].map(lambda c: CLS_LABEL.get(c, c)))
            p = g.pivot_table(index="date", columns=["pair", "clsl"], values="free", aggfunc="sum")
            pairs_d = sorted([(a, b) for a, b in pairs if direction(a, b) == d],
                             key=lambda x: (pos(x[0], d), pos(x[1], d)))
            cls_order = [CLS_LABEL.get(c, c) for c in (C.CLASSES_SHOWN or [])]
            classes = sorted(g["clsl"].unique(), key=lambda c: (cls_order.index(c) if c in cls_order else 9, c))
            cols = pd.MultiIndex.from_tuples([(a + " → " + b, c) for a, b in pairs_d for c in classes])
            p = p.reindex(index=all_dates, columns=cols)
            disp = p.apply(lambda col: col.map(lambda v: MISSING if pd.isna(v) else str(int(v))))
            res = [decide(g, dte, d, tdates) for dte in all_dates]
            disp[("Uplatniť", "Pásmo")] = [r[0] for r in res]
            disp[("Uplatniť", "Dodatok")] = [r[1] for r in res]
            disp[("Aktuálnosť", "Údaje z")] = [("⚠ " + fmt_t(stale_by_date[x])) if x in stale_by_date else "" for x in all_dates]
            html.append(disp.to_html())

    html.append("""<script>document.querySelectorAll('td').forEach(c=>{
const t=c.textContent.trim();const v=parseInt(t);const m=t.match(/^([N2345Z?]): /);
if(m){c.className='p'+(m[1]=='?'?'q':m[1])}
else if(t.startsWith('⚠')){c.className='st'}
else if(t.startsWith('vyp')){c.className='v'}else if(isNaN(v)){c.className='n'}else if(v<=5){c.className='r'}else if(v<=20){c.className='o'}else{c.className='z'}});</script>""")
    (pub / "index.html").write_text("\n".join(html), encoding="utf-8")
    print("rows:", len(df))

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "collect":
        collect(int(sys.argv[2]))
    elif mode == "render":
        render()
    else:
        print("pouzitie: uz_report.py collect <cast> | render")
        sys.exit(2)
