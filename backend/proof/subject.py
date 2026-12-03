"""THE ADAPTER: the only subject-specific file.

Subject: "Musée du Futur 2046" (national app). Results checked: the number of fiches of each of the
six salles, as printed on its passport seal ("Sceau du Vivant · Nombre de fiches : 17" for Salle 1).
The rules are the museum's own editorial rules ("Mode de lecture" of its content document).

1. get_records(result_key, scenario): the source records as [{"id", "fields"}]
   - default: the real fiches in proof/data/musee_fiches.json. Salle 1 also has replayable scenarios
     (proof/data/salle_sante.json) that plant data problems; the other salles have their real data only;
   - live: set PROOF_SOURCE_URL to an endpoint of the national app returning the same shape.
2. RESULTS: one per salle, the number the main app shows and how it is computed.
3. RULES: the checks, worded for the visitor. Same rules for every salle.
"""
import copy
import json
import os
import re
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

from detective import Consistency, RequiredField, ResultDef, UniqueKey

HERE = Path(__file__).parent / "data"
MUSEE = json.loads((HERE / "musee_fiches.json").read_text(encoding="utf-8"))
FICHES = MUSEE["fiches"]
SALLES = MUSEE["salles"]  # museum order, with the seal and the number of fiches it declares
DATA = json.loads((HERE / "salle_sante.json").read_text(encoding="utf-8"))
SALLE = DATA["salle"]     # the salle with replayable scenarios (Salle 1)
SCENARIOS = DATA["scenarios"]
DEFAULT_SCENARIO = DATA["default_scenario"]
PLANTED = {r["id"]: r for r in DATA["planted"]}
PERIOD = (2006, 2046)  # the museum covers 2006 to 2046
LIVE = "live"          # scenario name used when records come from PROOF_SOURCE_URL
REAL = "propre"        # the scenario that changes nothing: the real fiches

# One result per salle. Salle 1 keeps its original key (API contract).
RESULT_KEY = "salle_sante_fiches"
_KEYS = {1: RESULT_KEY, 2: "salle_technologie_fiches", 3: "salle_environnement_fiches",
         4: "salle_espace_fiches", 5: "salle_societe_fiches", 6: "salle_energie_fiches"}
SALLE_OF = {_KEYS[s["numero"]]: s for s in SALLES}


def salle_records(nom):
    return [r for r in FICHES if r["fields"]["salle"] == nom]


def has_scenarios(result_key):
    return SALLE_OF[result_key]["nom"] == SALLE


def default_scenario(result_key):
    return DEFAULT_SCENARIO if has_scenarios(result_key) else REAL


def get_records(result_key=RESULT_KEY, scenario=None):
    """Return (records, scenario_name). Raises KeyError for an unknown scenario, or for a replay
    asked on a salle that has none (only Salle 1 has replayable scenarios)."""
    nom = SALLE_OF[result_key]["nom"]
    url = os.environ.get("PROOF_SOURCE_URL")
    if url and scenario in (None, LIVE):
        with urllib.request.urlopen(url, timeout=10) as res:
            records = json.load(res)
        # A record without a salle field belongs to Salle 1, as before the other salles were added.
        return [r for r in records if r["fields"].get("salle", SALLE) == nom], LIVE
    name = scenario or default_scenario(result_key)
    if name != REAL and not has_scenarios(result_key):
        raise KeyError(name)
    s = SCENARIOS[name]
    records = copy.deepcopy(salle_records(nom) + [PLANTED[i] for i in s["add"]])
    for r in records:
        r["fields"].update(copy.deepcopy(s["patch"].get(r["id"], {})))
    return records, name


def scenario_list(result_key=RESULT_KEY):
    if has_scenarios(result_key):
        out = [{"key": k, "label": s["label"], "description": s["description"], "default": k == DEFAULT_SCENARIO}
               for k, s in SCENARIOS.items()]
    else:
        s = SALLE_OF[result_key]
        out = [{"key": REAL, "label": SCENARIOS[REAL]["label"], "default": True,
                "description": f"Les {s['nombre_fiches']} fiches telles que le musée les publie. "
                               f"PROOF ne doit rien signaler."}]
    if os.environ.get("PROOF_SOURCE_URL"):
        out.insert(0, {"key": LIVE, "label": "Données de l'application", "default": True,
                       "description": "Les fiches telles que l'application nationale les affiche."})
        for s in out[1:]:
            s["default"] = False
    return out


# ---- helpers -------------------------------------------------------------------------------
STOP = {"a", "de", "du", "des", "la", "le", "les", "l", "d", "en", "et", "au", "aux", "par", "pour",
        "contre", "un", "une", "sur", "dans", "avec"}

# Certainty levels (the museum's 5 levels) allowed in each part of the timeline.
PAST_LEVELS = ("Fait historique vérifié", "Technologie existante", "Recherche en cours")
FUTURE_LEVELS = ("Projection scientifique", "Scénario imaginé pour 2046")
VERIFIED = PAST_LEVELS[0]


def norm_title(s):
    """'Thérapies géniques et première…' and 'Thérapies géniques, première…' -> same key."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c if c.isalnum() else " " for c in s if not unicodedata.combining(c))
    return " ".join(w for w in s.split() if w not in STOP)


def years(date):
    """Every year in a displayed date: '2005 · 2 décembre 2020' -> [2005, 2020]; 'Années 2010' -> [2010, 2019]."""
    ys = [int(y) for y in re.findall(r"(?<!\d)(\d{4})(?!\d)", date or "")]
    ys += [int(d) + 9 for d in re.findall(r"[Aa]nnées (\d{4})", date or "")]
    return sorted(set(ys))


def year_key(date):
    return tuple(years(date))


def rare_words(records):
    """Words that appear in at most two titles of the salle: sharing one makes two fiches look alike."""
    words = Counter(w for r in records for w in set(norm_title(r["fields"]["titre"]).split()))
    return {w for w, n in words.items() if n <= 2 and len(w) >= 4}


def look_alike_in(rare):
    return lambda a, b: bool(set(norm_title(a.get("titre")).split())
                             & set(norm_title(b.get("titre")).split()) & rare)


def in_museum_period(f):
    ys = years(f.get("date"))
    return not ys or (max(ys) <= PERIOD[1] and any(PERIOD[0] <= y <= PERIOD[1] for y in ys))


def allowed_levels(periode):
    ys = years(periode)
    return PAST_LEVELS if ys and max(ys) <= 2026 else FUTURE_LEVELS


def level_fits_period(f):
    if not f.get("niveau") or not f.get("periode"):
        return True  # missing values are CHK-FICHE-COMPLETE's job
    return f["niveau"] in allowed_levels(f["periode"])


def lacks(r):
    """'pas de date' / 'ni date ni niveau de certitude'."""
    gone = [w for k, w in (("titre", "titre"), ("date", "date"), ("niveau", "niveau de certitude"))
            if not r["fields"].get(k)]
    return f"pas de {gone[0]}" if len(gone) == 1 else "ni " + " ni ".join(gone)


def name(r):
    return f"{r['id']} « {r['fields'].get('titre') or 'sans titre'} »"


# ---- results: one per salle -----------------------------------------------------------------
RESULTS = {
    key: ResultDef(
        key=key,
        label=f"Nombre de fiches · Salle {s['numero']} — {s['nom']}",
        unit="fiches",
        source_name=f"fiches de la Salle {s['numero']} (src/data/exhibitions/)",
        counts_record=lambda r: True,
        compute=len,
        formula=lambda counted, v: f"{v} fiches comptées (corrections confirmées appliquées)",
    )
    for key, s in SALLE_OF.items()
}

COUNTING_RULE = {
    key: f"On compte les fiches publiées dans la Salle {s['numero']}. Chaque fiche porte une date, "
         "un des cinq niveaux de certitude du musée et, pour un fait historique vérifié, ses sources."
    for key, s in SALLE_OF.items()
}


# ---- rules: the same five for every salle ---------------------------------------------------
def make_rules(records):
    """The museum's rules. `records` (the salle's real fiches) only tunes the look-alike test."""
    look_alike = look_alike_in(rare_words(records))
    return [
        RequiredField(
            "titre", "date", "niveau", id="CHK-FICHE-COMPLETE",
            label="Chaque fiche a un titre, une date et un niveau de certitude",
            rule_text="fiche publiée ⇒ titre, date et niveau renseignés",
            title="Une fiche vide, publiée par erreur",
            explain=lambda r: f"{name(r)} n'a {lacks(r)}. Elle est pourtant comptée dans la salle.",
            why_it_matters="Le visiteur voit une fiche de plus qu'il n'y a d'innovations présentées, "
                           "et cette fiche ne dit ni quand ni à quel point c'est sûr.",
            suggested_action="Vérifier si c'est un brouillon : le dépublier, ou le compléter.",
            suggested_reasons={
                "confirmed": ["Brouillon vide publié par erreur : fiche retirée."],
                "rejected": ["Vraie fiche en cours de rédaction : la date et le niveau seront ajoutés."],
                "needs_info": ["Demander à l'équipe éditoriale si cette fiche est prévue."],
            },
        ),
        UniqueKey(
            "titre", "date", id="CHK-FICHE-UNIQUE",
            normalize={"titre": norm_title, "date": year_key},
            similar_if=look_alike,
            label="Chaque innovation n'a qu'une fiche",
            rule_text="titre (sans accents, ponctuation ni petits mots) + années uniques dans la salle",
            title="La même innovation, publiée deux fois",
            explain=lambda g: (
                f"{name(g[0])} et {name(g[1])} ont le même titre à la ponctuation près "
                f"et les mêmes dates ({g[0]['fields']['date']})"
                + (" et les mêmes sources." if g[0]['fields'].get('sources') == g[1]['fields'].get('sources') else ".")),
            why_it_matters="La salle annonce une fiche de plus qu'elle ne présente d'innovations.",
            suggested_action="Comparer les deux fiches, puis n'en garder qu'une.",
            suggested_reasons={
                "confirmed": ["Même innovation, mêmes dates, mêmes sources : une seule fiche saisie deux fois."],
                "rejected": ["Deux fiches distinctes sur des étapes différentes."],
                "needs_info": ["Demander à l'équipe éditoriale laquelle garder."],
            },
        ),
        Consistency(
            in_museum_period, needs=("date",), id="CHK-PERIODE",
            label=f"La fiche est datée dans la période du musée ({PERIOD[0]}–{PERIOD[1]})",
            rule_text=f"au moins une date entre {PERIOD[0]} et {PERIOD[1]}, aucune après {PERIOD[1]}",
            title="Une fiche venue d'après le musée",
            explain=lambda r: f"{name(r)} est datée de {r['fields']['date']}. Le musée s'arrête en {PERIOD[1]}.",
            why_it_matters="Soit la date est fausse, soit la fiche n'a pas sa place dans ce musée. "
                           "Dans les deux cas, le nombre affiché n'est pas fiable.",
            suggested_action="Demander la date prévue à l'équipe éditoriale.",
            suggested_reasons={
                "confirmed": ["Hors de la période du musée : fiche retirée de la salle."],
                "rejected": ["Faute de frappe sur la date : la fiche sera corrigée."],
                "needs_info": ["Demander la date prévue à l'équipe éditoriale."],
            },
        ),
        Consistency(
            level_fits_period, needs=("niveau", "periode"), adjusts_count=False, id="CHK-NIVEAU-PERIODE",
            label="Le niveau de certitude correspond à la période",
            rule_text="2006–2026 ⇒ fait vérifié, technologie existante ou recherche ; "
                      "2026–2046 ⇒ projection ou scénario",
            title="Un futur présenté comme du présent",
            explain=lambda r: f"{name(r)} est dans la partie {r['fields']['periode']} de la salle, "
                              f"mais porte le niveau « {r['fields']['niveau']} ». "
                              f"Le musée réserve cette période à « {' » ou « '.join(allowed_levels(r['fields']['periode']))} ».",
            why_it_matters="Le niveau de certitude est ce qui dit au visiteur s'il peut y croire. "
                           "Le nombre de fiches ne change pas, mais cette fiche promet plus qu'elle ne prouve.",
            suggested_action="Remettre le niveau prévu par le musée pour cette période.",
            suggested_reasons={
                "confirmed": ["Vision pour 2046 étiquetée par erreur : niveau corrigé en « Scénario imaginé pour 2046 »."],
                "rejected": ["La fiche est mal classée dans la salle, pas mal étiquetée : elle changera de période."],
                "needs_info": ["Demander à l'équipe éditoriale le niveau voulu."],
            },
        ),
        RequiredField(
            "sources", when=lambda f: f.get("niveau") == VERIFIED, adjusts_count=False,
            id="CHK-SOURCE-FAIT",
            label="Un fait historique vérifié cite ses sources",
            rule_text=f"niveau « {VERIFIED} » ⇒ au moins une source",
            title="Un fait « vérifié », sans aucune source",
            explain=lambda r: f"{name(r)} porte le niveau « {VERIFIED} », mais ne cite aucune source.",
            why_it_matters="Le musée promet qu'un fait vérifié est documenté par une source primaire ou "
                           "institutionnelle. Sans source, ce badge ne peut pas être contrôlé.",
            suggested_action="Retrouver les sources de la fiche, ou baisser son niveau de certitude.",
            suggested_reasons={
                "confirmed": ["Sources perdues lors d'un import : à rétablir avant de garder le badge."],
                "rejected": ["Les sources sont affichées dans l'application ; seul l'export les a perdues."],
                "needs_info": ["Demander les sources à l'équipe éditoriale."],
            },
        ),
    ]


RULES = {key: make_rules(salle_records(s["nom"])) for key, s in SALLE_OF.items()}
