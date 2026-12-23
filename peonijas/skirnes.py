"""No veikala preces nosaukuma iegūst šķirni, lai vienādas šķirnes sapārotu."""
import re
import unicodedata
from difflib import SequenceMatcher

# Preces peoniju sadaļās, kas nav viena konkrēta šķirne.
NAV_SKIRNE = re.compile(
    r"mēsloj|mēslo[šs]|\bbalst|trepīt|fertili|collection|kolekcij|paket|bundle|"
    r"gutschein|gift|\bmix\b|\bmiks|assort|bez nosaukuma|hepatica|dāvanu|bonza|unbenannte|seedling|sämling|sekatē|grāmat", re.I)

_PEDINAS = re.compile(r"(?:^|(?<=[\s(]))['‘’`´„“”‚\"](.{2,45}?)['‘’`´“”\"](?=$|[\s),.;:/–—-])")
_SKAITS = re.compile(r"\b(\d{1,2})\s*(?:gab|st\b|stk|pcs|pack|roots?\b|x\b)", re.I)

_FRAZES = re.compile(
    r"chinese or common garden peony|(?:garden|herbaceous|itoh|tree|chinese|common) peon(?:y|ies)|"
    r"peony hybrid|patio podu sērija|patio peony|\d\s*/\s*\d\s*pumpuru|ar \d.*pumpuriem", re.I)
_VARDI = re.compile(
    r"\b(?:izpārdot\w*|jaunum\w*|pion|peonij\w*|peoniju|paeonia|peon(?:y|ies|ia)|pivonia|pivoine|pfingstrosen?|itoh|"
    r"intersekcij\w*|intersectional|lactiflora|offici(?:on)?alis|officinalis|suffruticosa|starpsugu|"
    r"hibrīd\w*|ķīnas|dārza|pienziedu|ārstniecības|lakstaug\w*|kokveida|krūmveida|"
    r"gumsakn\w*|gum[iu]|sakn\w*|stād\w*|podā|podos|jaunums|atlaide|"
    r"\d+\s*(?:gab|st|pcs)\b\.?|[CPR]\d{1,4})(?!\w)", re.I)


def atslega(nosaukums: str) -> str:
    t = nosaukums.replace("ß", "ss").replace("&", " and ")
    t = unicodedata.normalize("NFKD", t)
    return re.sub(r"[^a-z0-9]", "", t.encode("ascii", "ignore").decode().lower())


def skaits(teksts: str) -> int:
    m = _SKAITS.search(teksts)
    return max(1, int(m.group(1))) if m else 1


def _glits(t: str) -> str:
    t = re.sub(r"\s+", " ", t).strip(" .,;:-–—'\"`´‘’“”*")
    burti = [c for c in t if c.isalpha()]
    if t.islower() or sum(c.isupper() for c in burti) > .7 * len(burti):
        t = re.sub(r"[^\W\d_]+(?:['’][^\W\d_]+)?", lambda m: m.group().capitalize(), t)
        t = re.sub(r"(?<=\s)(De|Of|The|And|Van|Du|La|Le)(?=\s)", lambda m: m.group().lower(), t)
    return t


def skirne(raw: str) -> str | None:
    """'Peonijas CORAL SUNSET R381. Peoniju gumsaknes 6gab' -> 'Coral Sunset'"""
    raw = re.sub(r"[\s\u200b\ufeff]+", " ", raw).strip()
    if not raw or NAV_SKIRNE.search(raw):
        return None
    m = _PEDINAS.search(raw)
    if m:
        return _glits(m.group(1)) or None
    # Aiz domuzīmes daži veikali raksta selekcionāru: 'PEPPERMINT- Nicholls/Wild & Son'
    t = re.sub(r"\s-(?=[A-ZĀ-Ž])|(?<=\w)-\s", " – ", raw)
    t = re.sub(r"/[^/]*(?:/|$)|\([^)]*\)|^\d+\.\s", " ", t)
    t = _FRAZES.sub(" ", t)
    # Apraksts seko aiz domuzīmes vai punkta; ņem pirmo daļu, kurā kas paliek pāri.
    for dala in re.split(r"\s[–—-]\s|(?<=\w{3})(?<!Mrs)(?<!MRS)(?<!Mme)(?<!Mlle)(?<!Mons)\.\s|,\s", t):
        dala = _glits(_VARDI.sub(" ", dala))
        if len(atslega(dala)) >= 3:
            return dala
    return None


class Sinonimi:
    def __init__(self, dati: dict | None):
        self.karte = {}
        for pareizais, varianti in (dati or {}).items():
            for v in [pareizais, *(varianti or [])]:
                self.karte[atslega(str(v))] = str(pareizais)

    def __call__(self, nosaukums: str) -> tuple[str, str]:
        n = self.karte.get(atslega(nosaukums), nosaukums)
        return atslega(n), n


def lidzigas(kanoniskas: dict[str, str], slieksnis=0.88) -> list[tuple[str, str, float]]:
    """Aizdomīgi līdzīgi nosaukumi. Tikai ieteikums: automātiski neapvieno,
    jo, piem., 'Sarah Bernhardt' un 'Red Sarah Bernhardt' ir dažādas šķirnes."""
    k = sorted(kanoniskas)
    out = []
    for i, a in enumerate(k):
        for b in k[i + 1:]:
            if min(len(a), len(b)) < 6 or abs(len(a) - len(b)) > 3:
                continue
            s = SequenceMatcher(None, a, b)
            if s.quick_ratio() >= slieksnis and (r := s.ratio()) >= slieksnis:
                out.append((kanoniskas[a], kanoniskas[b], round(r, 2)))
    return sorted(out, key=lambda x: -x[2])
