"""Veikalu lapu lejupielāde un preču nolasīšana."""
import json
import os
import re
import time
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

_REPO = os.environ.get("GITHUB_REPOSITORY")
AGENTS = "PeonijuCenuMonitors/1.0" + (f" (+https://github.com/{_REPO})" if _REPO else "")
PAUZE = 2.0
MAX_LAPAS = 30

_SK = r"(\d{1,3}(?:[ .]\d{3})+(?:,\d{2})?|\d{1,5}(?:[.,]\d{1,2})?)"
CENA = re.compile(rf"(?:€|\bEUR\b)\s*{_SK}(?!\d)|(?<![\d.,]){_SK}\s*(?:€|\bEUR\b)", re.I)
_VECA = re.compile(r"(?:^|[-_ ])(?:old|del|was|compare|crossed|regular-old)(?:$|[-_ ])", re.I)

NAV = re.compile(r"izpārdot|nav noliktavā|nav krājumā|nav pārdošanā|slut i lager|atlikums:?\s*(?:nav|0\b)|nav pieejam|sold[ _]?out|out[ -]of[ -]stock|out_of_season|"
                 r"ausverkauft|nicht vorrätig", re.I)
PASUT = re.compile(r"plānota pieejamība|pēc pasūtījuma|pre-?order|presale|vorbestell", re.I)
IR = re.compile(r"ir noliktavā|pieejams|atlikums:|in stock|instock|vorrätig|last \d+ pcs|"
                r"pievienot grozam|ielikt grozā|add to (?:cart|basket)", re.I)
TUKSS = re.compile(r"nav produktu|nav preču|no products", re.I)


BEZ_CENAS = set()   # preču saites bez cenas, tikai žurnālam


class Kluda(Exception):
    pass


@dataclass
class Prece:
    nosaukums: str
    url: str
    cena: float
    pieejamiba: str = "nezināma"   # ir | pasūtāma | nav | nezināma
    variants: str = ""
    atlikums: int | None = None    # stādu skaits, ja veikals to rāda
    pilna: float | None = None     # cena bez atlaides, ja veikals to norāda


class Klients:
    def __init__(self, pauze=PAUZE):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": AGENTS, "Accept-Language": "lv,en;q=0.8"})
        self.pauze, self.robots, self.termins = pauze, {}, None

    def _atlauts(self, url):
        u = urlsplit(url)
        saime = f"{u.scheme}://{u.netloc}"
        if saime not in self.robots:
            rp = RobotFileParser()
            try:
                r = self.s.get(saime + "/robots.txt", timeout=20)
                rp.parse(r.text.splitlines() if r.ok else [])
            except requests.RequestException:
                rp.parse([])
            self.robots[saime] = rp
        return self.robots[saime].can_fetch(AGENTS, url)

    def get(self, url) -> str:
        if not self._atlauts(url):
            raise Kluda(f"robots.txt neatļauj: {url}")
        if self.termins and time.time() > self.termins:
            raise Kluda("veikals atbild pārāk lēni, pārtraukts")
        r = None
        for meginajums in range(3):
            time.sleep(self.pauze * (1 + 4 * meginajums))
            try:
                r = self.s.get(url, timeout=40)
            except requests.RequestException as e:
                iemesls = type(e).__name__
                continue
            if r.status_code < 500 and r.status_code != 429:
                break
            iemesls = f"HTTP {r.status_code}"
        else:
            raise Kluda(f"{iemesls}: {url}")
        if not r.ok:
            raise Kluda(f"HTTP {r.status_code}: {url}")
        if "charset" not in r.headers.get("content-type", "").lower():
            r.encoding = r.apparent_encoding
        m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.I | re.S)
        self.pedeja = f"\"{re.sub(r'\s+', ' ', m.group(1)).strip()[:80] if m else 'bez virsraksta'}\", {len(r.text) // 1024} KB"
        return r.text


def skaitlis(t: str) -> float:
    t = t.replace(" ", "")
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", t):
        t = t.replace(".", "")
    return float(t)


def atrast_cenu(teksts: str) -> float | None:
    teksts = teksts.replace("\xa0", " ")
    # Centi mēdz būt atsevišķā elementā: "€7,<sup>59</sup>" tekstā kļūst par "€7, 59"
    teksts = re.sub(r"(€\s*\d{1,4})\s*([.,])\s*(\d{2})(?!\d)", r"\1\2\3", teksts)
    teksts = re.sub(r"(?<!\d)(\d{1,4})\s*([.,])\s*(\d{2})(?=\s*€)", r"\1\2\3", teksts)
    m = CENA.search(teksts)
    if not m:
        return None
    v = skaitlis(m.group(1) or m.group(2))
    # "30,25 € 26,32 €": divas cenas līdzās nozīmē veco un akcijas cenu.
    m2 = CENA.match(teksts, m.end() + len(teksts[m.end():]) - len(teksts[m.end():].lstrip()))
    if m2 and 0 < (v2 := skaitlis(m2.group(1) or m2.group(2))) < v:
        v = v2
    return v if v > 0 else None


def pieejamiba(teksts: str) -> str:
    for rx, st in ((NAV, "nav"), (PASUT, "pasūtāma"), (IR, "ir")):
        if rx.search(teksts):
            return st
    return "nezināma"


def _norm(baze, href):
    u = urldefrag(urljoin(baze, href.strip()))[0]
    # Viena prece mēdz būt sasniedzama caur vairākām kategorijām.
    u = re.sub(r"/collections/[^/]+(?=/products/)", "", u)
    if "product_id=" in u:
        u = re.sub(r"(?<=[?&])path=[^&]*&", "", u)
    return re.sub(r"^https?://(www\.)?", "", u).rstrip("/"), u


def _nosaukums(saites, kartite):
    """Garākais jēdzīgais teksts starp saitēm, virsrakstiem un attēlu alt."""
    def ok(t):
        return t and len(t) > 2 and not CENA.search(t) and not re.fullmatch(
            r"(?:quick view|lasīt vairāk|skatīt\b.*|pievienot.*|ielikt.*|add to.*|read more|details|view.*)", t, re.I)
    virsraksti = [h.get_text(" ", strip=True) for h in kartite.find_all(re.compile(r"^h[1-6]$"))]
    teksti = [a.get_text(" ", strip=True) for a in saites]
    alti = [i.get("alt", "").strip() for a in saites for i in a.find_all("img")]
    titli = [(a.get("title") or "").strip() for a in saites]
    for grupa in (virsraksti, teksti, titli, alti):
        labie = [t for t in grupa if ok(t) and len(t) < 160]
        if labie:
            nos = max(labie, key=len)
            if re.search(r"(?:\.\.\.|…)$", nos):   # veikals nosaukumu apcirtis; pilnais mēdz būt pie attēla
                sak = nos.rstrip(".… ")
                nos = next((t for t in titli + alti if t.startswith(sak) and not t.endswith(("...", "…"))), nos)
            return nos
    # Visa kartīte ir viena saite: nosaukums ir teksts pirms cenas.
    for t in teksti:
        if (m := CENA.search(t)) and len(t[:m.start()].strip()) > 2:
            return t[:m.start()].strip()
    return None


def no_html(html: str, url: str, prece_rx: str) -> list[Prece]:
    """Nav atkarīgs no CSS klasēm: preci atrod pēc saites un kāpj augšup kokā,
    līdz atrod cenu, neieejot blakus preces kartītē."""
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "template", "del", "s", "strike"]):
        t.decompose()
    for t in [x for x in soup.find_all(class_=True) if _VECA.search(" ".join(x["class"]))]:
        if not t.decomposed and len(t.get_text(strip=True)) < 40:
            t.decompose()
    for t in soup.find_all(class_="screen-reader-text"):   # "Original price was: 14,00 €"
        t.decompose()
    rx, grupas, pilnie = re.compile(prece_rx, re.I), {}, {}
    for a in soup.find_all("a", href=True):
        k, pilns = _norm(url, a["href"])
        if rx.search(pilns) and k != _norm(url, url)[0]:
            grupas.setdefault(k, []).append(a)
            pilnie.setdefault(k, pilns)
            a["data-prece"] = k
    preces, atr = [], set()
    for k, saites in grupas.items():
        for a in saites:
            mezgls, atrasta = a, None
            for _ in range(9):
                citas = {x["data-prece"] for x in mezgls.find_all(attrs={"data-prece": True})} - {k}
                if citas or mezgls.name in ("body", "html", None):
                    break
                atrasta = mezgls
                cena = atrast_cenu(mezgls.get_text(" ", strip=True))
                if cena is not None and _nosaukums([x for x in saites if x is mezgls or mezgls in x.parents] or saites, mezgls):
                    break
                mezgls = mezgls.parent
            if atrasta is None or atrast_cenu(atrasta.get_text(" ", strip=True)) is None:
                continue
            # Noliktavas uzraksts var būt līmeni augstāk nekā cena.
            karte = atrasta
            while (karte.parent is not None and karte.parent.name not in ("body", "html", "[document]", None)
                   and not ({x["data-prece"] for x in karte.parent.find_all(attrs={"data-prece": True})} - {k})):
                karte = karte.parent
            nos = _nosaukums(saites, karte)
            if nos:
                teksts = karte.get_text(" ", strip=True)
                klases = " ".join(karte.get("class", []))
                klases = klases.replace("outofstock", "out of stock")
                atr.add(k)
                preces.append(Prece(nos, pilnie[k], atrast_cenu(atrasta.get_text(" ", strip=True)),
                                    pieejamiba(teksts + " " + klases)))
                break
    BEZ_CENAS.update(set(grupas) - atr)
    return preces


def no_virsrakstiem(html: str, url: str) -> list[Prece]:
    """Sarakstiem bez preču saitēm: kartīte ir virsraksts ar cenu tuvumā."""
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "template", "del", "s", "strike"]):
        t.decompose()
    baze, out = url.split("?")[0], {}
    h_rx = re.compile(r"^h[1-6]$")
    for h in soup.find_all(h_rx):
        nos = h.get_text(" ", strip=True)
        karte = h
        while (karte.parent is not None and karte.parent.name not in ("body", "html", "[document]")
               and len(karte.parent.find_all(h_rx, limit=6)) < 6
               and all(x is h or x.get_text(" ", strip=True) in ("", nos) or atrast_cenu(x.get_text(" ", strip=True))
                       for x in karte.parent.find_all(h_rx))):
            karte = karte.parent
        teksts = karte.get_text(" ", strip=True)
        # Cenu meklē aiz virsraksta, lai neķertu ciparus nosaukumā.
        cena = atrast_cenu(teksts.split(nos, 1)[-1]) if nos else None
        if not nos or cena is None:
            continue
        m = re.search(r"""["'(]((?:https?://[^"'()\s]+)?/[^"'()\s]*prece/[a-z0-9-]+)""", str(karte))
        img = karte.find("img", src=True)
        slug = re.sub(r"[^a-z0-9]+", "-", (urlsplit(img["src"]).path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                                           if img else nos).lower()).strip("-")
        sk = re.search(r"(\d+)\s*gab", nos)
        kods = urljoin(url, m.group(1)) if m else f"{baze}#{slug}-{sk.group(1) if sk else 1}"
        out.setdefault(kods, Prece(nos, kods, cena, pieejamiba(teksts)))
    return list(out.values())


def no_failiem(cfg: dict, faili) -> list[Prece]:
    """Lapas, ko lietotājs pats saglabājis pārlūkā."""
    out = {}
    for f in sorted(faili):
        # Automātiski sūtītā failā ir vairākas lapas, katra aiz savas atzīmes.
        for lapa in re.split(r"<!--LAPA [^>]*-->", f.read_bytes().decode("utf-8", "replace")):
            for p in no_html(lapa, cfg["lapas"][0], cfg["prece"]) if lapa.strip() else []:
                out.setdefault(_norm(p.url, p.url)[0], p)
    return list(out.values())


def no_shopify(teksts: str, veikals_url: str) -> list[Prece]:
    out = []
    for p in json.loads(teksts)["products"]:
        varianti = [v for v in p.get("variants", []) if float(v.get("price") or 0) > 0]
        if not varianti:
            continue
        # "6 roots" variantam cena mēdz būt norādīta par vienu sakni, tāpēc ņem mazāko
        # iepakojumu, nevis zemāko cenu.
        def gab(v):
            m = re.search(r"\d+", v.get("title") or "")
            return int(m.group()) if m else 1
        v = min(varianti, key=lambda v: (gab(v), float(v["price"])))
        vt = "" if v.get("title") in (None, "Default Title") else v["title"]
        u = urlsplit(veikals_url)
        out.append(Prece(p["title"], f"{u.scheme}://{u.netloc}/products/{p['handle']}", float(v["price"]),
                         "ir" if any(x.get("available") for x in varianti) else "nav", vt,
                         pilna=float(v.get("compare_at_price") or 0) or None))
    return out


def no_teksta(html: str, url: str, rinda: str) -> list[Prece]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style"]):
        t.decompose()
    teksts = re.sub(r"\s+", " ", soup.get_text(" "))
    atrasti = list(re.finditer(rinda, teksts))
    out, redz = [], set()
    for i, m in enumerate(atrasti):
        n = m["nosaukums"].strip()
        if n.lower() in redz:
            continue
        redz.add(n.lower())
        beigas = atrasti[i + 1].start() if i + 1 < len(atrasti) else m.end() + 200
        st = "nav" if NAV.search(teksts[m.start():beigas]) else "nezināma"
        out.append(Prece(n, f"{url}#{re.sub(r'[^a-z0-9]+', '-', n.lower()).strip('-')}", skaitlis(m["cena"]), st))
    return out


def _lapa_n(baze, sablons, n):
    if sablons.startswith("http"):
        return sablons.format(n=n, n0=n - 1)
    if sablons.startswith("?") and "?" in baze:
        sablons = "&" + sablons[1:]
    return baze + sablons.format(n=n)


def nolasit(cfg: dict, kl) -> tuple[list[Prece], str]:
    pirma = None
    for lapa in [None, *cfg.get("varianti", [])]:
        try:
            return _nolasit(cfg if lapa is None else {**cfg, "lapas": [lapa]}, kl)
        except Kluda as e:
            pirma = pirma or e
    raise pirma


def pieejamiba_no_lapas(html: str, etikete: str) -> tuple[str, int | None]:
    """(pieejamība, atlikums) no preces lapas lauka `etikete`; blakus preču uzrakstus neņem vērā."""
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style"]):
        t.decompose()
    m = re.search(re.escape(etikete) + r"\s*:?\s*(.{1,40})", re.sub(r"\s+", " ", soup.get_text(" ")), re.I)
    if not m:
        return "nezināma", None
    v = m.group(1)
    if n := re.match(r"(\d{1,5})\b(?!\s*(?:cm|[.,]\d))", v):
        return ("ir", int(n.group(1))) if int(n.group(1)) else ("nav", 0)
    if NAV.search(v):
        return "nav", None
    if PASUT.search(v):
        return "pasūtāma", None
    return ("ir" if re.search(r"\bir\b|pieejam|noliktav", v, re.I) else "nezināma"), None


def precizet(preces: list[Prece], cfg: dict, kl):
    """Kur sarakstā pieejamība nav redzama, to paskatās katras preces lapā."""
    atteikts = False
    for p in preces:
        if p.pieejamiba in ("nav", "pasūtāma"):
            continue
        p.pieejamiba = "nezināma"   # poga "Ielikt grozā" vien neko nepierāda
        if atteikts or "#" in p.url:
            continue
        try:
            p.pieejamiba, p.atlikums = pieejamiba_no_lapas(kl.get(p.url), cfg["detalas"])
        except Kluda as e:
            atteikts = "HTTP 404" not in str(e)


def _nolasit(cfg: dict, kl) -> tuple[list[Prece], str]:
    """Atgriež (preces, piezīme). Kļūda jebkurā lapā nozīmē nepilnu veikalu -> izņēmums."""
    if cfg["tips"] == "teksts":
        out = []
        for u in cfg["lapas"]:
            out += no_teksta(kl.get(u), u, cfg["rinda"])
        return out, ""
    if cfg["tips"] == "shopify":
        try:
            out = []
            for u in cfg["lapas"]:
                for n in range(1, MAX_LAPAS):
                    d = no_shopify(kl.get(f"{u}/products.json?limit=250&page={n}"), u)
                    out += d
                    if len(d) < 200:
                        break
            if out:
                return out, ""
        except (Kluda, ValueError, KeyError, TypeError):
            pass  # turpina kā parastu lapu
    rinda, apmekletas, preces, tuksa = list(cfg["lapas"]), set(), {}, False
    while rinda and len(apmekletas) < MAX_LAPAS:
        baze = rinda.pop(0)
        if _norm(baze, baze)[0] in apmekletas:
            continue
        apmekletas.add(_norm(baze, baze)[0])
        for n in range(1, MAX_LAPAS + 1):
            u = baze if n == 1 else _lapa_n(baze, cfg["nakama"], n)
            try:
                html = kl.get(u)
            except Kluda as e:
                if n > 1 and "HTTP 404" in str(e):
                    break   # aiz pēdējās lapas
                raise
            tuksa = tuksa or bool(TUKSS.search(html))
            jaunas = 0
            if cfg.get("tikai_seko") and baze in cfg["lapas"]:
                atrasts = []
            else:
                atrasts = no_html(html, u, cfg["prece"]) or (no_virsrakstiem(html, u) if cfg.get("virsraksti") else [])
            for p in atrasts:
                k = p.url if "#" in p.url else _norm(u, p.url)[0]
                if k not in preces:
                    preces[k] = p
                    jaunas += 1
            if n == 1 and cfg.get("seko"):
                for a in BeautifulSoup(html, "lxml").find_all("a", href=True):
                    k, pilns = _norm(u, a["href"])
                    if (re.search(cfg["seko"], pilns, re.I) and k not in apmekletas
                            and urlsplit(pilns).netloc == urlsplit(baze).netloc
                            and not re.search(cfg["prece"], pilns, re.I) and pilns not in rinda):
                        rinda.append(pilns)
            if not cfg.get("nakama") or not jaunas:
                break
    if cfg.get("sezona"):   # atstāj tikai jaunākās sezonas piedāvājumu
        gadi = {k: int(m.group(1)) for k in preces if (m := re.search(cfg["sezona"], k))}
        preces = {k: p for k, p in preces.items() if gadi.get(k, 0) == max(gadi.values(), default=0)}
    if cfg.get("detalas"):
        precizet(list(preces.values()), cfg, kl)
    if cfg.get("tikai_seko") and not preces and len(apmekletas) == 1:
        return [], "Peoniju sadaļas veikalā pašlaik nav"
    return list(preces.values()), "Veikalā pašlaik nav preču" if tuksa and not preces else ""
