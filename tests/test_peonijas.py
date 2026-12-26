import json
import sqlite3

import pytest
from peonijas import db as D
from peonijas.__main__ import main
from peonijas.lasitaji import Kluda, atrast_cenu, no_html, no_shopify, no_teksta, nolasit
from peonijas.skirnes import atslega, lidzigas, skaits, skirne


@pytest.mark.parametrize("raw,sagaidits", [
    # Īsti nosaukumi no veikaliem, 2026-12-23
    ("Peonijas CORAL SUNSET R381. Peoniju gumsaknes 6gab", "Coral Sunset"),
    ("Itoh peonija BARTZELLA — koši dzeltena peonija, saknenis (1 gab.)", "Bartzella"),
    ("ITOH starpsugu hibrīdpeonija 'Canary Brilliants' – stāda saknenis ar 3–5 pumpuriem (1 gab.)", "Canary Brilliants"),
    ("Peonijas ITOH YELLOW CROWN. Peoniju stādi 1gab", "Yellow Crown"),
    ("Peonija ELIZE LUNDY. Peoniju sakne 1gab", "Elize Lundy"),
    ("Peonijas DUCHESSE DE NEMOURS. Peoniju saknes 1gab", "Duchesse de Nemours"),
    ("Peonijas hibrīdās LEMON CHIFFON. Peoniju sakne 1gab", "Lemon Chiffon"),
    ("Peonijas PEACHES AND CREAM Peoniju gumsaknes 1gab", "Peaches and Cream"),
    ("Peonija hibrīdā 'Paula Fay' – agrīna, spilgti sārtrozā (gumsakne, 1 gab.)", "Paula Fay"),
    ("Peonijas CORAL SUNSET Peoniju gumsaknes stādi 1gab", "Coral Sunset"),
    ("Peonijas DR. F.G.BRETHOUR. Peoniju sakne 1gab", "Dr. F.G.Brethour"),
    ("Paeonia (Itoh) Cora Luise", "Cora Luise"),
    ("Peony Lois' Choice (Herbaceous)", "Lois' Choice"),
    ("Peony Kelway's Supreme (Herbaceous)", "Kelway's Supreme"),
    ("Peony itoh Hillary", "Hillary"),
    ("Peony Coral Beach (King's Day)", "Coral Beach"),
    ("Peonija intersekciju Bartzella /Paeonia itoh/", "Bartzella"),
    ("Chinese or common garden peony Coral Charm /Paeonia lactiflora/", "Coral Charm"),
    ("Peony Hybrid Red Charm /Paeonia Hybrid/", "Red Charm"),
    ("Garden Treasure", "Garden Treasure"),
    ("PATIO podu sērija – Dublin", "Dublin"),
    ("1. Peonijas 'Bartzella' 3/5 pumpuru sakne", "Bartzella"),
    ("'Red Sarah Bernhardt' Peonia", "Red Sarah Bernhardt"),
    ("intersekciju grupas p.(paeonia x itoh) `Bartzella`", "Bartzella"),
    ("Peonija Coral Charm, Loukykvět", "Coral Charm"),
    ("Callie's Memory", "Callie's Memory"),
    ("Immaculée", "Immaculée"),
    ("Pion - King's Day", "King's Day"),
    ("Green November - Pionbonza", None),
    ("ALLAN ROGERS IZPĀRDOTS", "Allan Rogers"),
    ("\u200bOLD ROSE DANDY", "Old Rose Dandy"),
    ("Peonija MADAME CALOT", "Madame Calot"),
    ("A.E. KUNDRED", "A.E. Kundred"),
    ("Peony Mr. G.F. Hemerik", "Mr. G.F. Hemerik"),
    # Kļūdas, ko atklāja pirmā īstā palaišana
    ("PEPPERMINT- Nicholls/Wild & Son", "Peppermint"),
    ("BOWL OF CREAM -Klehm", "Bowl of Cream"),
    ("MRS. EDWARD HARDING", "Mrs. Edward Harding"),
    ("Peonija pienziedu Mons. Jules Elie/Paeonia lactiflora/", "Mons. Jules Elie"),
    ("P. off. ‚Rosea Plena‘", "Rosea Plena"),
    ("Chinese or common garden peony Manhattan P816 /Paeonia lactiflora/", "Manhattan"),
    ("Bu-Te", "Bu-Te"),
    ("Unbenannte Rockii-Sämlinge", None),
    ("Mēslojums šķīstošais PEONIJĀM košai ziedēšanai. 300g", None),
    ("Krūmu balsts PUSLOKS 70x40cm augu (peoniju) atbalstīšanai 1gab", None),
    ("Trepītes augu balstīšanai 60cm ZAĻAS 1gab", None),
    ("Peony Rosette Collection", None),
    ("Itoh Angebotspaket (3 St.)", None),
    ("tumši rozā,bez nosaukuma", None),
])
def test_skirne(raw, sagaidits):
    assert skirne(raw) == sagaidits


def test_atslega_skaits():
    assert atslega("Lois' Choice") == atslega("Lois Choice")
    assert atslega("Immaculée") == atslega("Immaculee")
    assert skaits("Peoniju gumsaknes 6gab") == 6 and skaits("saknenis ar 3–5 pumpuriem (1 gab.)") == 1


@pytest.mark.parametrize("t,c", [("29,50 €", 29.5), ("€18.00", 18), ("20.00€ 15.00€", 15), ("30,25 € 26,32 € Ielikt grozā", 26.32), ("€11,97 €19,95", 11.97), ("1.234,50 €", 1234.5),
                                 ("€7,69 Vairāk no €5,39", 7.69), ("70x40cm", None), ("€\xa011,97", 11.97), ("€7 ,59", 7.59), ("€7, 59 Sākot no €5, 29 gabalā", 7.59), ("€ 7 , 59", 7.59), ("€1.234,50", 1234.5), ("€18 10 gab", 18), ("13 ,09 €", 13.09)])
def test_cena(t, c):
    assert atrast_cenu(t) == c


def test_html_kartites():
    html = """<body><nav><a href="/product/coral-charm/">Coral Charm</a></nav><ul>
    <li class="product outofstock"><a href="/product/coral-charm/"><img alt="x"></a><h5><a href="/product/coral-charm/">Coral Charm</a></h5>
      <span class="price"><del>€22.00</del> <ins>€18.00</ins></span></li>
    <li class="item"><a href="/product/bartzella/"><img alt="Peonija 'Bartzella'"></a>
      <div><span class="old-price">€49.95</span><span class="special-price">€32.47</span></div><div>Ir noliktavā</div><a href="/product/bartzella/">Quick view</a></li>
    <li><a href="/product/bez-cenas/">Bez Cenas</a></li></ul></body>"""
    p = {x.url.split("/")[-2]: x for x in no_html(html, "https://v.lv/kat/", "/product/[^/]+/?$")}
    assert set(p) == {"coral-charm", "bartzella"}
    assert (p["coral-charm"].cena, p["coral-charm"].pieejamiba, p["coral-charm"].nosaukums) == (18, "nav", "Coral Charm")
    assert (p["bartzella"].cena, p["bartzella"].pieejamiba, p["bartzella"].nosaukums) == (32.47, "ir", "Peonija 'Bartzella'")


def test_html_viss_kartite_saite():
    html = """<div><a href="/obchod/1-pivonka-x"><h3>Peonija X-Ray</h3><p>€7,69</p><p>Vairāk no €5,39</p><p>Izpārdots</p></a>
    <a href="/obchod/2-pivonka-y"><h3>Peonija Solange</h3><p>€9,39</p></a></div>"""
    p = no_html(html, "https://v.lv/obchod/pivonky", r"/obchod/\d+-[^/]+$")
    assert [(x.nosaukums, x.cena, x.pieejamiba) for x in p] == [
        ("Peonija X-Ray", 7.69, "nav"), ("Peonija Solange", 9.39, "nezināma")]


def test_shopify_un_teksts():
    j = json.dumps({"products": [{"title": "Peony Bartzella", "handle": "peony-bartzella", "variants": [
        {"title": "6 roots", "price": "20.00", "available": False}, {"title": "1 root", "price": "24.90", "available": True}]}]})
    p = no_shopify(j, "https://d.eu/collections/peonies")[0]
    assert (p.cena, p.variants, p.pieejamiba, p.url) == (24.9, "1 root", "ir", "https://d.eu/products/peony-bartzella")
    import yaml
    rx = yaml.safe_load(open("veikali.yaml", encoding="utf-8"))["daugmale"]["rinda"]
    t = """<p>· 119 – UNIQUE – Anderson – 1999-M – 80-90 cm € <b>60,00</b> Vidēji agrīna. Border Charm ·
    140–150 cm. Callie's Memory 65 – BORDER CHARM – Hollingswort – 1984-ML – 50-60 cm € 25,00 Labākā.</p>"""
    assert [(x.nosaukums, x.cena) for x in no_teksta(t, "https://d.lv/", rx)] == [("UNIQUE", 60), ("BORDER CHARM", 25)]


class Viltus:
    def __init__(self, lapas): self.lapas, self.urls = lapas, []

    def get(self, u):
        self.urls.append(u)
        if u not in self.lapas:
            raise Kluda(f"HTTP 404: {u}")
        return self.lapas[u]


def test_lapas_un_apakskategorijas():
    k = lambda n, c: f'<li><a href="https://v.lv/peony-{n}/">Peony {n}</a> €{c}</li>'
    kl = Viltus({"https://v.lv/peonies/": f'<a href="/itoh-peonies/">Itoh</a><ul>{k("aaa", 1)}{k("bbb", 2)}</ul>',
                 "https://v.lv/peonies/?p=2": f"<ul>{k('ccc', 3)}{k('bbb', 2)}</ul>",
                 "https://v.lv/itoh-peonies/": f"<ul>{k('ddd', 4)}{k('aaa', 1)}</ul>"})
    p, _ = nolasit({"tips": "html", "lapas": ["https://v.lv/peonies/"], "seko": r"v\.lv/[a-z-]*peonies/?$",
                    "prece": r"v\.lv/peony-[^/]+/?$", "nakama": "?p={n}"}, kl)
    assert sorted(x.cena for x in p) == [1, 2, 3, 4]


def test_vesture(tmp_path):
    db = D.atvert(tmp_path / "x.db")
    def r(d, cena, st="ir", ok=True):
        D.saglabat(db, "v", d, [("k", "u", "Bartzella", "bartzella", "Bartzella", 1, cena, st)] if cena else [], "ok" if ok else "kļūda")
    rindas = lambda: [tuple(x) for x in db.execute("SELECT no,lidz,cena,pieejamiba FROM cenas ORDER BY no,id")]
    r("2026-01-05", 20); r("2026-01-12", 20)
    assert rindas() == [("2026-01-05", "2026-01-12", 20, "ir")]
    r("2026-01-19", None, ok=False)          # veikals nebija sasniedzams: vēsture nepārtrūkst
    r("2026-01-26", 20)
    assert rindas() == [("2026-01-05", "2026-01-26", 20, "ir")]
    r("2026-01-26", 15)                      # tajā pašā dienā cena mainījās
    assert rindas() == [("2026-01-05", "2026-01-12", 20, "ir"), ("2026-01-26", "2026-01-26", 15, "ir")]
    r("2026-02-02", None)                    # prece pazuda
    r("2026-02-09", 15)                      # un atgriezās: jauna rinda
    assert rindas()[1:] == [("2026-01-26", "2026-01-26", 15, "ir"), ("2026-02-09", "2026-02-09", 15, "ir")]


def test_pilna_plusma(tmp_path):
    u = "https://zalumnica.lv/produkti-kategorijas/veikals/stadis/peonijustadi/"
    kl = Viltus({u: '<ul><li><a href="/product/cl/">Peonija Cora Luise</a> €10.00</li><li><a href="/product/b/">Bartzella</a> €20.00</li></ul>'})
    assert main(["zalumnica"], kl, tmp_path, "2026-01-05") == 0
    assert main(["dutchbulbs"], kl, tmp_path, "2026-01-05") == 0   # gaida saglabātu lapu
    m = tmp_path / "manuali/dutchbulbs"; m.mkdir(parents=True)
    (m / "Peonies.html").write_text('''<ol><li><a href="https://dutch-bulbs.com/product-peony-coral-charm/">Peony Coral Charm (Herbaceous)</a>
      <span class="special-price">€12,97</span><span class="old-price">€19,95</span> In stock</li>
      <li><a href="/peony-black-star-herbaceus/">Peony Black Star (Herbaceous)</a> €41,97 Out of stock</li></ol>''', "utf-8")
    assert main(["dutchbulbs"], kl, tmp_path, "2026-01-05") == 0 and not list(m.glob("*.html"))
    (m / "slikta.html").write_text("<p>Just a moment...</p>")
    assert main(["dutchbulbs"], kl, tmp_path, "2026-01-05") == 1 and list(m.glob("*.html"))
    db = sqlite3.connect(tmp_path / "data/peonijas.db")
    assert {x[0] for x in db.execute("SELECT nosaukums FROM skirnes")} == {"Cora Louise", "Bartzella", "Coral Charm", "Black Star"}
    assert "Cora Louise" in (tmp_path / "data/cenu_vesture.csv").read_text("utf-8-sig")
    assert "/*DATI*/" not in (tmp_path / "docs/index.html").read_text("utf-8")


def test_lidzigas():
    d = {atslega(x): x for x in ["Scrumdiddlyumptious", "Scrumdidleumptious", "Coral Charm", "Coral Supreme"]}
    assert [x[:2] for x in lidzigas(d)] == [("Scrumdiddlyumptious", "Scrumdidleumptious")]


def test_bez_saitem():
    k = lambda n, c, i: f'<div class="col"><div class="card"><a href="/img/{i}.jpg"><img src="/img/{i}.jpg"></a><h1>{n}</h1><p>līdz 17 cm</p><div class="b"><span>{c} €</span><button>Ielikt grozā</button></div></div></div>'
    html = "<body><h1>Peonijas</h1><div class=row>" + k("Peonijas THE FAWN Peoniju saknes 1gab", "11,50", "fawn") + \
        k("Peonijas CORAL SUNSET R381. Peoniju gumsaknes 6gab", "57,96", "cs") + k("Peonijas CORAL SUNSET Peoniju gumsaknes stādi 1gab", "12,36", "cs") + "</div></body>"
    p = nolasit({"tips": "html", "lapas": ["https://d.lv/x"], "prece": "/lv/prece/", "virsraksti": True}, Viltus({"https://d.lv/x": html}))[0]
    assert [(x.cena, x.url) for x in p] == [(11.5, "https://d.lv/x#fawn-1"), (57.96, "https://d.lv/x#cs-6"), (12.36, "https://d.lv/x#cs-1")]


def test_varianti():
    kl = Viltus({"https://v.lv/b": '<li><a href="/item/1/">`Virgilius`</a> €8.00</li>'})
    cfg = {"tips": "html", "lapas": ["https://v.lv/a"], "varianti": ["https://v.lv/b"], "prece": "/item/"}
    assert len(nolasit(cfg, kl)[0]) == 1


def test_datora_atsutits(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    m = tmp_path / "manuali/dutchbulbs"; m.mkdir(parents=True)
    l = lambda n, c: f'<!--LAPA https://dutch-bulbs.com/x/--><!DOCTYPE html><html><body><li><a href="/product-peony-{n}/">Peony {n}</a> €{c} In stock</li></body></html>\n'
    (m / "auto-20270104-100000.html").write_text(l("bartzella", "16,22") + l("sorbet", "8,42") + l("bartzella", "16,22"), "utf-8")
    kl = Viltus({})
    assert main([], kl, tmp_path, "2027-01-04") == 0 and not kl.urls
    db = sqlite3.connect(tmp_path / "data/peonijas.db")
    assert sorted(x[0] for x in db.execute("SELECT cena FROM cenas")) == [8.42, 16.22]


def test_pieejamiba_preces_lapa():
    k = lambda n: f'<div><h1>Peonijas {n}. Peoniju gumi 1gab</h1><b onclick="go(\'/lv/prece/{n.lower()}\')"></b><span>7,71 €</span><button>Ielikt grozā</button></div>'
    l = lambda v: f'<table><tr><td>Cena</td><td>7,71 €</td></tr></table><button>Ielikt grozā</button><div>Preces pieejamība</div><div>{v}</div><div>Pirkšanas noteikmi</div><h1>Saistītie</h1><p>Plānota pieejamība - 15.10.2027</p>'
    kl = Viltus({"https://d.lv/x": "<body><div>" + k("AAA") + k("BBB") + k("CCC") + k("DDD") + "</div></body>", "https://d.lv/lv/prece/aaa": l("Šobrīd nav pieejama"),
                 "https://d.lv/lv/prece/bbb": l("Pēc pasūtījuma"), "https://d.lv/lv/prece/ccc": l("Ir pieejama")})
    p = nolasit({"tips": "html", "lapas": ["https://d.lv/x"], "prece": "/lv/prece/", "virsraksti": True, "detalas": "Preces pieejamība"}, kl)[0]
    assert [x.pieejamiba for x in p] == ["nav", "pasūtāma", "ir", "nezināma"]


def test_jaunie_veikali(tmp_path):
    import yaml
    V = yaml.safe_load(open("veikali.yaml", encoding="utf-8"))
    r = lambda k, l: [(x.nosaukums, x.cena, x.pieejamiba) for x in nolasit(V[k], Viltus(l))[0]]
    b = lambda i, n, c: f'<div class="g"><a href="/lv/ProductCard/Index/{i}"><img></a><a href="/lv/ProductCard/Index/{i}">Peonija {n}</a><span>{c} €</span> <s>28.99 €</s><i>Aprīlis Atlikums: daži</i></div>'
    p4 = "https://plants4you.lv/lv/CategoryGoodsList/"
    assert r("plants4you", {p4 + "Index/92": "<body><div>" + b(1, "NEON", "10.39") + b(2, "DOOREN", "10.36") + "</div></body>",
                            p4 + "92?page=2": "<body><div>" + b(3, "Primevere", "9.59") + b(2, "DOOREN", "10.36") + "</div></body>",
                            p4 + "92?page=3": "<body><div>" + b(3, "Primevere", "9.59") + "</div></body>"}) == [
        ("Peonija NEON", 10.39, "ir"), ("Peonija DOOREN", 10.36, "ir"), ("Peonija Primevere", 9.59, "ir")]
    assert r("siguldasdarznieks", {V["siguldasdarznieks"]["lapas"][0]: '<ul><li><a href="/b/lavon">LAVON IZPĀRDOTA 25.00 EUR</a></li><li><a href="/b/top-hat"><h3>TOP HAT</h3>15.00 EUR</a></li></ul>'}) == [
        ("LAVON IZPĀRDOTA", 25, "nav"), ("TOP HAT", 15, "nezināma")]
    z = V["berzini"]["lapas"][0]
    kr = '<li><a href="/veikals/Davanu-karte-p349">Dāvanu karte</a> €10.00</li>'
    assert nolasit(V["berzini"], Viltus({z: kr})) == ([], "Peoniju sadaļas veikalā pašlaik nav")
    j = json.dumps({"products": [{"title": "Pion - Coral Charm", "handle": "cc", "variants": [{"title": "Default Title", "price": "125.00", "available": True}]}]})
    kl = Viltus({V["floreagarden"]["lapas"][0] + "/products.json?limit=250&page=1": j})
    assert main(["floreagarden"], kl, tmp_path, "2027-01-04") == 0
    db = sqlite3.connect(tmp_path / "data/peonijas.db")
    assert db.execute("SELECT cena, piezime FROM cenas, parbaudes").fetchone() == (11.11, "Cenas pārrēķinātas no SEK (1 EUR = 11.25)")


def test_peonynursery():
    import yaml
    V = yaml.safe_load(open("veikali.yaml", encoding="utf-8"))["peonynursery"]
    w = lambda s, n, c, st: f'<li class="product {st}"><a href="https://peonynursery.com/product/{s}/"><h2>{n}</h2><span class="price">{c}</span></a><a href="?add-to-cart=1">{"Add to cart" if st == "instock" else "Read more"}</a></li>'
    u = "https://peonynursery.com/"
    p = nolasit(V, Viltus({u: "<ul>" + w("albert-crousse", "Albert Crousse", "<del>€ 12.00</del> <ins>€ 8.00</ins>", "instock") + w("aura", "Aura", "€ 18.00", "outofstock") + "</ul>",
                           u + "page/2/": "<ul>" + w("sara", "Sara Bernhardt (Lemoine, 1906)", "€ 8.00", "instock") + w("rubin", "Rubin", "€ 8.00", "instock") + "</ul>"}))[0]
    assert [(x.nosaukums, x.cena, x.pieejamiba) for x in p] == [("Albert Crousse", 8, "ir"), ("Aura", 18, "nav"), ("Sara Bernhardt (Lemoine, 1906)", 8, "ir"), ("Rubin", 8, "ir")]


def test_atlikums(tmp_path):
    u = "http://www.peonijustadi.lv/"
    q = "http://peonijustadi.lv/index.php?route=product/product&product_id="
    k = lambda i, n: f'<li><a href="{q}{i}">Peonija \'{n}\'</a><p>4.00€ <span class="price-old">9.00€</span></p></li>'
    l = lambda v: f"<h1>X</h1><p>4.00€</p><ul><li>Pieejamais skaits gab.: {v}</li><li>Augstums: 100 cm</li></ul><h2>Līdzīgas</h2>Izpārdots"
    kl = Viltus({u: "<ul>" + k(90, "Coral Charm") + k(91, "Lorelei") + k(92, "Sorbet") + k(93, "Joker") + "</ul>",
                 q + "90": l("11"), q + "91": l("Izpārdots"), q + "92": l("0"), q + "93": "<h1>X</h1>"})
    assert main(["peonijustadi"], kl, tmp_path, "2027-01-04") == 0
    db = sqlite3.connect(tmp_path / "data/peonijas.db")
    assert db.execute("SELECT skirne, cena, pieejamiba, atlikums FROM cenu_vesture ORDER BY skirne").fetchall() == [
        ("Coral Charm", 4, "ir", 11), ("Joker", 4, "nezināma", None), ("Lorelei", 4, "nav", None), ("Sorbet", 4, "nav", 0)]


def test_no_parluka(tmp_path, monkeypatch):
    monkeypatch.setenv("PEONIJAS_LAPAS", json.dumps({
        "eurohosta": [["Paeonia Coral Charm", "https://www.eurohosta.com/paeonia-coral-charm", 7.49, "ir"], ["Paeonia Coral Charm", "https://www.eurohosta.com/paeonia-coral-charm", 7.49, "ir"],
                      ["Paeonia X", "https://evil.example/paeonia-x", 1, "ir"], ["Paeonia Vogue", "https://www.eurohosta.com/peony-vogue", 10.49, "<b>"], ["Slikts"]],
        "zalumnica": [["Coral Charm", "https://zalumnica.lv/product/x/", 1, "ir"]]}))
    kl = Viltus({})
    assert main([], kl, tmp_path, "2027-01-04") == 0 and not kl.urls
    db = sqlite3.connect(tmp_path / "data/peonijas.db")
    assert db.execute("SELECT veikals, skirne, cena, pieejamiba FROM cenu_vesture").fetchall() == [("eurohosta", "Coral Charm", 7.49, "ir"), ("eurohosta", "Vogue", 10.49, "nezināma")]
    monkeypatch.setenv("PEONIJAS_LAPAS", "{nav json")
    assert main([], kl, tmp_path, "2027-01-04") == 1


def test_piedavajumi_bez_cenam_tiek_izdzesti(tmp_path):
    db = D.atvert(tmp_path / "y.db")
    db.execute("INSERT INTO skirnes VALUES('a','A')")
    for i, k in enumerate("xy", 1):
        db.execute("INSERT INTO piedavajumi(id,veikals,kods,url,nosaukums_veikala,skirne) VALUES(?,'peonita',?,'u','A','a')", (i, k))
    db.execute("INSERT INTO cenas(piedavajums,cena,pieejamiba,no,lidz) VALUES(1,9,'ir','2026-12-23','2026-12-24')")
    db.execute("PRAGMA user_version = 3")
    db.commit()
    db.close()
    db = D.atvert(tmp_path / "y.db")
    assert [r[0] for r in db.execute("SELECT id FROM piedavajumi")] == [1]


def test_shopify_pilna_cena():
    j = json.dumps({"products": [{"title": "Peony X", "handle": "x", "variants": [
        {"title": "Default Title", "price": "4.51", "compare_at_price": "6.95", "available": False}]}]})
    assert no_shopify(j, "https://d.eu/collections/all")[0].pilna == 6.95


@pytest.mark.parametrize("pilna,preces", [("6.95", 1), ("4.95", 0), (None, 0)])
def test_min_cena_skatas_cenu_bez_atlaides(tmp_path, pilna, preces):
    lapa = json.dumps({"products": [{"title": "Peony Rubra Plena", "handle": "rubra", "variants": [
        {"title": "Default Title", "price": "4.51" if pilna != "4.95" else "3.21", "compare_at_price": pilna, "available": False}]}]})

    class K:
        def get(self, u): return lapa
    main(["peonita"], klients=K(), sakne=tmp_path, datums="2026-12-26")
    db = sqlite3.connect(tmp_path / "data" / "peonijas.db")
    assert db.execute("SELECT count(*) FROM cenas").fetchone()[0] == preces


def test_nepilnas_automatiskas_lapas_neaizstaj_datus(tmp_path):
    m = tmp_path / "manuali" / "eurohosta"
    m.mkdir(parents=True)
    kart = lambda n: "".join(f'<li><a href="https://www.eurohosta.com/peony-skirne{i}">Peony Skirne{chr(65+i)}x</a> €{i+5}.00 In stock</li>' for i in range(n))
    def palaist(n, datums, vards="auto-1.html"):
        (m / vards).write_text(f"<!--LAPA x--><ul>{kart(n)}</ul>", "utf-8")
        r = main(["eurohosta"], klients=type("K", (), {})(), sakne=tmp_path, datums=datums)
        db = sqlite3.connect(tmp_path / "data" / "peonijas.db")
        return r, db.execute("SELECT statuss, preces FROM parbaudes WHERE datums=?", (datums,)).fetchone(), list(m.glob("*.html"))
    assert palaist(10, "2026-12-26") == (0, ("ok", 10), [])
    assert palaist(4, "2026-12-27") == (1, ("kļūda", 0), [])
    assert palaist(9, "2026-12-28") == (0, ("ok", 9), [])
    assert palaist(4, "2026-12-29", "lapa.html") == (0, ("ok", 4), [])   # paša saglabātai lapai tic
