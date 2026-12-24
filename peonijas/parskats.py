"""Statiska lapa docs/index.html ar visiem datiem iekšā."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

SABLONS = Path(__file__).with_name("sablons.html")


def dati(db, veikali: dict) -> dict:
    pedeja = dict(db.execute("SELECT veikals, max(datums) FROM parbaudes WHERE statuss='ok' GROUP BY 1").fetchall())
    dienas = {}
    for r in db.execute("SELECT veikals, datums FROM parbaudes WHERE statuss='ok' ORDER BY datums"):
        dienas.setdefault(r[0], []).append(r[1])

    def saistits(veikals, ieprieks, no):
        """Vai starp abiem ierakstiem nav pārbaudes, kurā preces nebija."""
        return int(not any(ieprieks < d < no for d in dienas.get(veikals, [])))
    skirnes = {}
    for r in db.execute("""SELECT p.*, s.nosaukums AS sn FROM piedavajumi p JOIN skirnes s ON s.atslega=p.skirne"""):
        v = [[c["no"], c["lidz"], c["cena"], c["pieejamiba"]] for c in
             db.execute("SELECT * FROM cenas WHERE piedavajums=? ORDER BY no, id", (r["id"],))]
        if not v:
            continue
        for i, x in enumerate(v):
            x.append(saistits(r["veikals"], v[i - 1][1], x[0]) if i else 0)
        skirnes.setdefault(r["skirne"], {"k": r["skirne"], "n": r["sn"], "p": []})["p"].append(
            {"v": r["veikals"], "u": r["url"], "t": r["nosaukums_veikala"], "q": r["skaits"], "a": r["atlikums"],
             "akt": v[-1][1] == pedeja.get(r["veikals"]), "h": v})
    st = []
    for kods, cfg in veikali.items():
        r = db.execute("SELECT * FROM parbaudes WHERE veikals=? ORDER BY datums DESC LIMIT 1", (kods,)).fetchone()
        st.append({"k": kods, "n": cfg["nosaukums"], "c": cfg.get("valsts", ""), "u": cfg["lapas"][0],
                   "d": r["datums"] if r else None, "s": r["statuss"] if r else "vēl nav pārbaudīts",
                   "sk": r["preces"] if r else 0, "m": int(bool(cfg.get("manuali"))),
                   **({"pl": cfg["parluka_lapas"], "rx": cfg["prece"]} if cfg.get("parluka_lapas") else {}), "z": r["piezime"] if r else "", "ok": pedeja.get(kods)})
    return {"veikali": st, "skirnes": sorted(skirnes.values(), key=lambda s: s["n"].lower())}


def uzrakstit(db, veikali, cels: Path, sinonimi: dict | None = None):
    """sinonimi: {varianta atslēga: pareizā atslēga}, lai lapā saglabātās atzīmes nepazustu."""
    j = json.dumps({**dati(db, veikali), "sin": sinonimi or {},
                    "t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "repo": os.environ.get("GITHUB_REPOSITORY", "gatissc/Peonijas")}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    cels.write_text(SABLONS.read_text("utf-8").replace("/*DATI*/null", j), "utf-8")
