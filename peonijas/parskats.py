"""Statiska lapa docs/index.html ar visiem datiem iekšā."""
import json
from pathlib import Path

SABLONS = Path(__file__).with_name("sablons.html")


def dati(db, veikali: dict) -> dict:
    pedeja = dict(db.execute("SELECT veikals, max(datums) FROM parbaudes WHERE statuss='ok' GROUP BY 1").fetchall())
    skirnes = {}
    for r in db.execute("""SELECT p.*, s.nosaukums AS sn FROM piedavajumi p JOIN skirnes s ON s.atslega=p.skirne"""):
        v = [[c["no"], c["lidz"], c["cena"], c["pieejamiba"]] for c in
             db.execute("SELECT * FROM cenas WHERE piedavajums=? ORDER BY no, id", (r["id"],))]
        if not v:
            continue
        skirnes.setdefault(r["skirne"], {"n": r["sn"], "p": []})["p"].append(
            {"v": r["veikals"], "u": r["url"], "t": r["nosaukums_veikala"], "q": r["skaits"],
             "akt": v[-1][1] == pedeja.get(r["veikals"]), "h": v})
    st = []
    for kods, cfg in veikali.items():
        r = db.execute("SELECT * FROM parbaudes WHERE veikals=? ORDER BY datums DESC LIMIT 1", (kods,)).fetchone()
        st.append({"k": kods, "n": cfg["nosaukums"], "c": cfg.get("valsts", ""), "u": cfg["lapas"][0],
                   "d": r["datums"] if r else None, "s": r["statuss"] if r else "vēl nav pārbaudīts",
                   "sk": r["preces"] if r else 0, "z": r["piezime"] if r else "", "ok": pedeja.get(kods)})
    return {"veikali": st, "skirnes": sorted(skirnes.values(), key=lambda s: s["n"].lower())}


def uzrakstit(db, veikali, cels: Path):
    j = json.dumps(dati(db, veikali), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    cels.write_text(SABLONS.read_text("utf-8").replace("/*DATI*/null", j), "utf-8")
