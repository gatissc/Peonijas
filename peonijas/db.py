"""SQLite datubāze. Jauna rinda tabulā `cenas` rodas tikai tad, kad cena vai
pieejamība mainās; ja nemainās, pagarina `lidz`. Tā vēsture ir pilna, bet fails mazs."""
import csv
import sqlite3
from pathlib import Path

SHEMA = """
CREATE TABLE IF NOT EXISTS skirnes(atslega TEXT PRIMARY KEY, nosaukums TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS piedavajumi(
  id INTEGER PRIMARY KEY, veikals TEXT NOT NULL, kods TEXT NOT NULL, url TEXT NOT NULL,
  nosaukums_veikala TEXT NOT NULL, skirne TEXT NOT NULL REFERENCES skirnes(atslega),
  skaits INTEGER NOT NULL DEFAULT 1, UNIQUE(veikals, kods));
CREATE TABLE IF NOT EXISTS cenas(
  id INTEGER PRIMARY KEY, piedavajums INTEGER NOT NULL REFERENCES piedavajumi(id),
  cena REAL NOT NULL, pieejamiba TEXT NOT NULL, no TEXT NOT NULL, lidz TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS cenas_p ON cenas(piedavajums, no);
CREATE TABLE IF NOT EXISTS parbaudes(
  veikals TEXT NOT NULL, datums TEXT NOT NULL, statuss TEXT NOT NULL, preces INTEGER NOT NULL,
  piezime TEXT NOT NULL DEFAULT '', PRIMARY KEY(veikals, datums));
"""
SKATS = """
DROP VIEW IF EXISTS cenu_vesture;
CREATE VIEW cenu_vesture AS
  SELECT s.nosaukums AS skirne, p.veikals, c.no, c.lidz, c.cena, p.skaits,
         round(c.cena / p.skaits, 2) AS cena_par_gab, c.pieejamiba, p.nosaukums_veikala,
         CASE WHEN c.id = (SELECT max(id) FROM cenas WHERE piedavajums = p.id) THEN p.atlikums END AS atlikums, p.url
  FROM cenas c JOIN piedavajumi p ON p.id = c.piedavajums JOIN skirnes s ON s.atslega = p.skirne
  ORDER BY s.nosaukums, p.veikals, c.no;
"""


def atvert(cels) -> sqlite3.Connection:
    db = sqlite3.connect(cels)
    db.row_factory = sqlite3.Row
    db.executescript(SHEMA)
    if "atlikums" not in [r[1] for r in db.execute("PRAGMA table_info(piedavajumi)")]:
        db.execute("ALTER TABLE piedavajumi ADD COLUMN atlikums INTEGER")   # pēdējais zināmais stādu skaits
    db.executescript(SKATS)
    # 1. versijā izlabota cenu nolasīšana (Loukykvět, DutchGrown), tāpēc pirmās dienas
    # kļūdainos datus izmet un savāc no jauna, lai vēsturē nerastos neīsti lēcieni.
    if db.execute("PRAGMA user_version").fetchone()[0] < 1:
        with db:
            for t in ("cenas", "piedavajumi", "skirnes", "parbaudes"):
                db.execute(f"DELETE FROM {t}")
        db.execute("PRAGMA user_version = 1")
    if db.execute("PRAGMA user_version").fetchone()[0] < 2:   # Loukykvět centi
        with db:
            db.execute("DELETE FROM cenas WHERE piedavajums IN (SELECT id FROM piedavajumi WHERE veikals='loukykvet')")
        db.execute("PRAGMA user_version = 2")
    if db.execute("PRAGMA user_version").fetchone()[0] < 3:   # Peonita simboliskās 3,71 EUR cenas
        with db:
            db.execute("DELETE FROM cenas WHERE cena < 5 AND pieejamiba='nav' AND piedavajums IN (SELECT id FROM piedavajumi WHERE veikals='peonita')")
        db.execute("PRAGMA user_version = 3")
    if db.execute("PRAGMA user_version").fetchone()[0] < 4:   # piedāvājumi, kam 3. solī izdzēsta vienīgā cena
        with db:
            db.execute("DELETE FROM piedavajumi WHERE id NOT IN (SELECT piedavajums FROM cenas)")
        db.execute("PRAGMA user_version = 4")
    return db


def saglabat(db, veikals, datums, ieraksti, statuss="ok", piezime=""):
    """ieraksti: [(kods, url, nosaukums_veikalā, šķirnes atslēga, šķirne, skaits, cena, pieejamība, atlikums)]"""
    ieprieks = db.execute("SELECT max(datums) FROM parbaudes WHERE veikals=? AND statuss='ok' AND datums<?",
                          (veikals, datums)).fetchone()[0]
    with db:
        for kods, url, nos, atsl, skirne, sk, cena, pieej, *atl in ieraksti:
            db.execute("INSERT OR IGNORE INTO skirnes VALUES(?,?)", (atsl, skirne))
            db.execute("""INSERT INTO piedavajumi(veikals,kods,url,nosaukums_veikala,skirne,skaits,atlikums) VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(veikals,kods) DO UPDATE SET url=excluded.url, nosaukums_veikala=excluded.nosaukums_veikala,
                skirne=excluded.skirne, skaits=excluded.skaits, atlikums=excluded.atlikums""",
                       (veikals, kods, url, nos, atsl, sk, atl[0] if atl else None))
            pid = db.execute("SELECT id FROM piedavajumi WHERE veikals=? AND kods=?", (veikals, kods)).fetchone()[0]
            c = db.execute("SELECT * FROM cenas WHERE piedavajums=? ORDER BY no DESC, id DESC LIMIT 1", (pid,)).fetchone()
            tas_pats = c and abs(c["cena"] - cena) < 0.005 and c["pieejamiba"] == pieej
            nepartraukts = c and (c["lidz"] == datums or c["lidz"] == ieprieks)
            if tas_pats and nepartraukts:
                db.execute("UPDATE cenas SET lidz=? WHERE id=?", (datums, c["id"]))
            elif c and c["no"] == datums:   # atkārtota palaišana tajā pašā dienā
                db.execute("UPDATE cenas SET cena=?, pieejamiba=?, lidz=? WHERE id=?", (cena, pieej, datums, c["id"]))
            else:
                if c and c["lidz"] == datums:
                    # Šodien jau pagarināts ar veco cenu: atgriež iepriekšējo beigu datumu.
                    db.execute("UPDATE cenas SET lidz=? WHERE id=?", (max(ieprieks or c["no"], c["no"]), c["id"]))
                db.execute("INSERT INTO cenas(piedavajums,cena,pieejamiba,no,lidz) VALUES(?,?,?,?,?)",
                           (pid, cena, pieej, datums, datums))
        # Neizdevusies atkārtota pārbaude neaizstāj tās pašas dienas veiksmīgo.
        db.execute("""INSERT INTO parbaudes VALUES(?,?,?,?,?) ON CONFLICT(veikals,datums) DO UPDATE SET
            statuss=excluded.statuss, preces=excluded.preces, piezime=excluded.piezime
            WHERE excluded.statuss='ok' OR parbaudes.statuss<>'ok'""",
                   (veikals, datums, statuss, len(ieraksti), piezime))


def pedejais_skaits(db, veikals) -> int:
    """Cik preču bija pēdējā veiksmīgajā pārbaudē."""
    r = db.execute("SELECT preces FROM parbaudes WHERE veikals=? AND statuss='ok' ORDER BY datums DESC LIMIT 1", (veikals,)).fetchone()
    return r[0] if r else 0


def parrekinat_skirnes(db, funkcija):
    """Piemēro jaunākos sinonīmus arī vecajiem ierakstiem."""
    with db:
        for r in db.execute("SELECT id, nosaukums_veikala FROM piedavajumi").fetchall():
            if x := funkcija(r["nosaukums_veikala"]):
                db.execute("INSERT INTO skirnes VALUES(?,?) ON CONFLICT(atslega) DO UPDATE SET nosaukums="
                           "CASE WHEN ? THEN excluded.nosaukums ELSE nosaukums END", (*x[:2], x[2]))
                db.execute("UPDATE piedavajumi SET skirne=? WHERE id=?", (x[0], r["id"]))
        db.execute("DELETE FROM skirnes WHERE atslega NOT IN (SELECT skirne FROM piedavajumi)")


def eksports_csv(db, cels: Path):
    cur = db.execute("SELECT * FROM cenu_vesture")
    with open(cels, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([d[0] for d in cur.description])
        w.writerows(cur)
