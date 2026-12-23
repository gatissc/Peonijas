"""python -m peonijas            - pārbauda visus veikalus
python -m peonijas zalumnica  - tikai vienu
python -m peonijas --izmegini zalumnica - parāda nolasīto, neko nesaglabā"""
import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from . import db as D
from . import parskats
from .lasitaji import Klients, Kluda, _norm, nolasit
from .skirnes import Sinonimi, lidzigas, skaits, skirne

SAKNE = Path(__file__).resolve().parent.parent


def sagatavot(preces, sin):
    out, izlaisti, redz = [], [], set()
    for p in preces:
        s = skirne(p.nosaukums)
        kods = p.url if "#" in p.url else _norm(p.url, p.url)[0]
        if not s or kods in redz:
            izlaisti.append(p.nosaukums)
            continue
        redz.add(kods)
        a, n = sin(s)
        out.append((kods, p.url, p.nosaukums, a, n, skaits(f"{p.nosaukums} {p.variants}"), p.cena, p.pieejamiba))
    return out, izlaisti


def main(argv=None, klients=None, sakne=SAKNE, datums=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("veikali", nargs="*")
    ap.add_argument("--izmegini", action="store_true")
    a = ap.parse_args(argv)
    visi = yaml.safe_load((SAKNE / "veikali.yaml").read_text("utf-8"))
    aktivie = {k: v for k, v in visi.items() if v.get("aktivs", True)}
    if nezin := set(a.veikali) - set(visi):
        ap.error("nav tāda veikala: " + ", ".join(nezin))
    sin = Sinonimi(yaml.safe_load((SAKNE / "sinonimi.yaml").read_text("utf-8")))
    datums = datums or datetime.now(ZoneInfo("Europe/Riga")).date().isoformat()
    kl = klients or Klients()
    for m in ("data", "docs"):
        (sakne / m).mkdir(exist_ok=True)
    db = None if a.izmegini else D.atvert(sakne / "data" / "peonijas.db")
    ok, trukst = 0, []
    for kods in a.veikali or aktivie:
        try:
            preces, piezime = nolasit(visi[kods], kl)
            ier, izl = sagatavot(preces, sin)
            statuss = "ok" if ier or piezime else "kļūda"
            if statuss != "ok":
                piezime = "Lapa atvērās, bet preces neatrada - iespējams, mainījies izkārtojums"
        except Kluda as e:
            ier, izl, statuss, piezime = [], [], "kļūda", str(e)
        except Exception as e:  # viens salūzis veikals nedrīkst apturēt pārējos
            ier, izl, statuss, piezime = [], [], "kļūda", f"{type(e).__name__}: {e}"
        ok += statuss == "ok"
        if statuss != "ok" and visi[kods].get("obligats"):
            trukst.append(kods)
        print(f"[{statuss}] {kods}: {len(ier)} preces, izlaistas {len(izl)}. {piezime}", flush=True)
        if a.izmegini:
            for x in ier:
                print(f"   {x[4]:<32} {x[6]:>8.2f} EUR  x{x[5]}  {x[7]:<9} <- {x[2]}")
            for x in izl:
                print("   (izlaists)", x)
        else:
            D.saglabat(db, kods, datums, ier, statuss, piezime)
    if a.izmegini:
        return 0

    def parreikins(raw):
        s = skirne(raw)
        if not s:
            return None
        atsl, n = sin(s)
        return atsl, n, int(atsl in sin.karte)
    D.parrekinat_skirnes(db, parreikins)
    D.eksports_csv(db, sakne / "data" / "cenu_vesture.csv")
    with open(sakne / "data" / "iespejamas_sakritibas.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["skirne_1", "skirne_2", "lidziba"])
        w.writerows(lidzigas(dict(tuple(r) for r in db.execute("SELECT * FROM skirnes"))))
    parskats.uzrakstit(db, aktivie, sakne / "docs" / "index.html")
    db.close()
    if trukst:
        print("Neizdevās obligātie veikali: " + ", ".join(trukst))
    return 0 if ok and not trukst else 1


if __name__ == "__main__":
    sys.exit(main())
