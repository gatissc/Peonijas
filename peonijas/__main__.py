"""python -m peonijas            - pārbauda visus veikalus
python -m peonijas zalumnica  - tikai vienu
python -m peonijas --izmegini zalumnica - parāda nolasīto, neko nesaglabā"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import yaml

from . import db as D
from . import parskats
from .lasitaji import BEZ_CENAS, Klients, Prece, Kluda, _norm, no_failiem, nolasit
from .skirnes import Sinonimi, atslega, lidzigas, skaits, skirne

SAKNE = Path(__file__).resolve().parent.parent


def no_parluka(teksts, visi):
    """Rezultātu lapas atsūtītās preces {veikals: [[nosaukums, saite, cena, pieejamība], ...]}.
    Pieņem tikai veikalus ar `manuali: true` un saites, kas tiešām ir šī veikala preces."""
    out = {}
    for kods, rindas in json.loads(teksts).items():
        cfg = visi.get(kods, {})
        if not cfg.get("manuali"):
            continue
        preces = {}
        for r in rindas:
            if len(r) != 4 or not isinstance(r[2], (int, float)) or not 0 < r[2] < 10000:
                continue
            n, u, c, st = str(r[0])[:160], str(r[1])[:300], float(r[2]), r[3]
            if urlsplit(u).netloc == urlsplit(cfg["lapas"][0]).netloc and re.search(cfg["prece"], u, re.I):
                preces.setdefault(_norm(u, u)[0], Prece(n, u, c, st if st in ("ir", "nav", "pasūtāma") else "nezināma"))
        if preces:
            out[kods] = list(preces.values())
    return out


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
        out.append((kods, p.url, p.nosaukums, a, n, skaits(f"{p.nosaukums} {p.variants}"), p.cena, p.pieejamiba, p.atlikums))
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
    ok, trukst, manuali = 0, [], 0
    parluks = {}
    if teksts := os.environ.get("PEONIJAS_LAPAS", "").strip():
        try:
            parluks = no_parluka(teksts, aktivie)
        except (ValueError, TypeError, AttributeError) as e:
            print(f"Nederīgi dati no pārlūka: {e}")
        if not parluks:
            print("Pārlūka atsūtītajos datos nav derīgu preču")
            return 1
        a.veikali = list(parluks)
    # Kad lapas atsūta lietotāja dators, pārējos veikalus otrreiz neapgrūtina.
    atsutiti = [k for k in aktivie if any((sakne / "manuali" / k).glob("auto-*.html"))]
    if os.environ.get("GITHUB_EVENT_NAME") == "push" and atsutiti and not a.veikali:
        a.veikali = atsutiti
    for kods in a.veikali or aktivie:
        faili = [f for f in (sakne / "manuali" / kods).glob("*") if f.suffix.lower() in (".html", ".htm")]
        if visi[kods].get("manuali") and not faili and kods not in parluks:
            print(f"[izlaists] {kods}: gaida pārlūkā saglabātu lapu mapē manuali/{kods}/", flush=True)
            manuali += 1
            continue
        automatiski = bool(faili) and kods not in parluks and all(f.name.startswith("auto-") for f in faili)
        BEZ_CENAS.clear()
        kl.termins = time.time() + visi[kods].get("laiks", 300)
        try:
            preces, piezime = (parluks[kods], "") if kods in parluks else (no_failiem(visi[kods], faili), "") if faili else nolasit(visi[kods], kl)
            if kurss := visi[kods].get("kurss"):
                for p in preces:
                    p.cena = round(p.cena / kurss, 2)
                piezime = piezime or f"Cenas pārrēķinātas no {visi[kods].get('valuta')} (1 EUR = {kurss})"
            if m := visi[kods].get("min_cena"):
                # Salīdzina cenu bez atlaides, lai akcijas laikā nepazustu parastās lētās šķirnes.
                preces = [p for p in preces if max(p.cena, p.pilna or 0) >= m or p.pieejamiba != "nav"]
            ier, izl = sagatavot(preces, sin)
            statuss = "ok" if ier or (piezime and not visi[kods].get("kurss")) else "kļūda"
            if statuss != "ok":
                piezime = f"Lapa atvērās, bet preces neatrada. Atbilde: {getattr(kl, 'pedeja', '?')}"
            # Datora automātiski sūtītās lapas var būt nepilnas; tad vecos datus nedzēš.
            if db and automatiski and statuss == "ok" and (bija := D.pedejais_skaits(db, kods)) and len(ier) < 0.7 * bija:
                raise Kluda(f"Automātiski atsūtītas tikai {len(ier)} preces, iepriekš bija {bija}. Ja tas ir pareizi, ielasi veikalu ar grāmatzīmi")
        except Kluda as e:
            ier, izl, statuss, piezime = [], [], "kļūda", str(e)
        except Exception as e:  # viens salūzis veikals nedrīkst apturēt pārējos
            ier, izl, statuss, piezime = [], [], "kļūda", f"{type(e).__name__}: {e}"
        ok += statuss == "ok"
        if statuss != "ok" and visi[kods].get("obligats"):
            trukst.append(kods)
        if faili and statuss != "ok":
            trukst.append(kods)
        print(f"[{statuss}] {kods}: {len(ier)} preces, izlaistas {len(izl)}, bez cenas {len(BEZ_CENAS)}. {piezime}", flush=True)
        if a.izmegini:
            for x in ier:
                print(f"   {x[4]:<32} {x[6]:>8.2f} EUR  x{x[5]}  {x[7]:<9} <- {x[2]}")
            for x in izl:
                print("   (izlaists)", x)
        else:
            D.saglabat(db, kods, datums, ier, statuss, piezime)
            if statuss == "ok" or automatiski:
                for f in faili:   # ielasīts; lai nākamreiz veco lapu neuzskatītu par jaunu
                    f.unlink()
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
    parskats.uzrakstit(db, aktivie, sakne / "docs" / "index.html",
                       {k: atslega(n) for k, n in sin.karte.items() if atslega(n) != k})
    db.close()
    if trukst:
        print("Neizdevās: " + ", ".join(trukst))
    return 0 if (ok or manuali) and not trukst else 1


if __name__ == "__main__":
    sys.exit(main())
