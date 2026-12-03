"""THE ADAPTER: the only subject-specific file.

Subject: "Musée des réussites de l'Humanité" (national app). Result checked:
"Salle Santé : réussites exposées" = number of inventory records whose statut is "exposée".

1. get_records(): the source records as [{"id", "fields"}]
   - default: proof/data/salle_sante.json, with a scenario applied (to replay a data problem);
   - live: set PROOF_SOURCE_URL to an endpoint of the national app returning the same shape.
2. RESULTS: the number the main app shows, and how it is computed.
3. RULES: the checks, worded for the visitor.
"""
import copy
import json
import os
import unicodedata
import urllib.request
from pathlib import Path

from detective import Consistency, RequiredField, ResultDef, UniqueKey

DATA = json.loads((Path(__file__).parent / "data" / "salle_sante.json").read_text(encoding="utf-8"))
SCENARIOS = DATA["scenarios"]
DEFAULT_SCENARIO = DATA["default_scenario"]
PERIOD = (2006, 2046)  # the museum covers achievements from 2006 to 2046
LIVE = "live"          # scenario name used when records come from PROOF_SOURCE_URL


def get_records(scenario=None):
    """Return (records, scenario_name). Raises KeyError for an unknown scenario."""
    url = os.environ.get("PROOF_SOURCE_URL")
    if url and scenario in (None, LIVE):
        with urllib.request.urlopen(url, timeout=10) as res:
            return json.load(res), LIVE
    name = scenario or DEFAULT_SCENARIO
    patch = SCENARIOS[name]["patch"]
    records = copy.deepcopy(DATA["records"])
    for r in records:
        r["fields"].update(patch.get(r["id"], {}))
    return records, name


def scenario_list():
    out = [{"key": k, "label": s["label"], "description": s["description"], "default": k == DEFAULT_SCENARIO}
           for k, s in SCENARIOS.items()]
    if os.environ.get("PROOF_SOURCE_URL"):
        out.insert(0, {"key": LIVE, "label": "Données de l'application", "default": True,
                       "description": "Les fiches telles que l'application nationale les affiche."})
        for s in out[1:]:
            s["default"] = False
    return out


# ---- helpers -------------------------------------------------------------------------------
STOP = {"a", "de", "du", "des", "la", "le", "les", "l", "d", "en", "et", "au", "aux", "par", "pour",
        "contre", "un", "une"}


def norm_title(s):
    """'Vaccin à ARN messager' and 'Vaccin ARN messager' -> 'vaccin arn messager'."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c if c.isalnum() and not unicodedata.combining(c) else " " for c in s)
    return " ".join(w for w in s.split() if w not in STOP)


def first_word(s):
    return (norm_title(s).split() or [""])[0]


def year(f):
    try:
        return int(f.get("annee"))
    except (TypeError, ValueError):
        return None


def day(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso else ""


def is_exposed(r):
    return r["fields"].get("statut") == "exposée"


# ---- result --------------------------------------------------------------------------------
RESULT_KEY = "salle_sante_exposees"

RESULTS = {
    RESULT_KEY: ResultDef(
        key=RESULT_KEY,
        label="Réussites exposées · Salle Santé",
        unit="réussites",
        source_name="inventaire de la Salle Santé",
        counts_record=is_exposed,
        compute=len,
        formula=lambda counted, v: f"{v} fiches comptées (statut « exposée », corrections confirmées appliquées)",
    ),
}

COUNTING_RULE = {
    RESULT_KEY: "On compte les fiches d'inventaire de la salle dont le statut est « exposée ». "
                "Les fiches « en réserve » ou « retirée » ne sont pas comptées.",
}

# ---- rules ---------------------------------------------------------------------------------
RULES = {
    RESULT_KEY: [
        RequiredField(
            "annee", "source", id="CHK-FICHE-COMPLETE",
            label="Chaque réussite exposée a une année et une source",
            rule_text="statut « exposée » ⇒ annee et source renseignées",
            title="Une réussite sans date ni source",
            explain=lambda r: (
                f"{r['id']} « {r['fields'].get('titre')} » n'a "
                + {(True, True): "ni année ni source", (True, False): "pas d'année",
                   (False, True): "pas de source"}[(not r['fields'].get('annee'), not r['fields'].get('source'))]
                + (f". Elle occupe pourtant la vitrine {r['fields']['vitrine']}." if r['fields'].get('vitrine') else ".")),
            why_it_matters="Sans source, impossible de prouver que cette réussite a eu lieu. "
                           "Souvenir effacé, ou erreur de saisie ?",
            suggested_action="Demander l'année et la source au conservateur, ou retirer la fiche.",
            suggested_reasons={
                "confirmed": ["Aucune trace de cette réussite : fiche retirée."],
                "rejected": ["Réussite bien exposée, fiche incomplète : l'année et la source seront ajoutées."],
                "needs_info": ["Demander la source au conservateur."],
            },
        ),
        UniqueKey(
            "titre", "annee", id="CHK-REUSSITE-UNIQUE",
            normalize={"titre": norm_title},
            similar_if=lambda a, b: first_word(a.get("titre")) == first_word(b.get("titre")),
            label="Chaque réussite n'est comptée qu'une fois",
            rule_text="titre (sans accents ni petits mots) + annee uniques parmi les fiches exposées",
            title="La même réussite, inventoriée deux fois",
            explain=lambda g: (
                f"{g[0]['id']} « {g[0]['fields']['titre']} » et {g[1]['id']} « {g[1]['fields']['titre']} » "
                f"ont le même titre à un mot près, la même année ({g[0]['fields']['annee']})"
                + (" et la même source." if g[0]['fields'].get('source') == g[1]['fields'].get('source') else ".")),
            why_it_matters="La salle annonce une réussite de plus qu'elle n'en expose. "
                           "Un visiteur cherchera une vitrine qui n'existe pas.",
            suggested_action="Vérifier les deux vitrines, puis ne garder qu'une fiche.",
            suggested_reasons={
                "confirmed": ["Même réussite, même année, même source : une seule fiche saisie deux fois."],
                "rejected": ["Deux vitrines distinctes : la découverte et sa première campagne."],
                "needs_info": ["Passer voir les deux vitrines."],
            },
        ),
        Consistency(
            lambda f: year(f) is None or PERIOD[0] <= year(f) <= PERIOD[1], needs=("annee",),
            id="CHK-PERIODE",
            label=f"L'année est dans la période du musée ({PERIOD[0]}–{PERIOD[1]})",
            rule_text=f"statut « exposée » ⇒ {PERIOD[0]} ≤ annee ≤ {PERIOD[1]}",
            title="Une date venue d'après le musée",
            explain=lambda r: f"{r['id']} « {r['fields']['titre']} » est datée de {r['fields']['annee']}. "
                              f"Le musée s'arrête en {PERIOD[1]}.",
            why_it_matters="Soit l'année est fausse, soit la réussite n'a pas sa place ici. "
                           "Dans les deux cas, le chiffre affiché n'est pas fiable.",
            suggested_action="Demander l'année exacte au conservateur.",
            suggested_reasons={
                "confirmed": ["Date impossible et aucune source sérieuse : fiche retirée du parcours."],
                "rejected": ["Faute de frappe sur l'année : la fiche sera corrigée."],
                "needs_info": ["Demander l'année exacte au conservateur."],
            },
        ),
        Consistency(
            lambda f: not (f.get("statut") == "en réserve" and f.get("vitrine")), scope="not_counted",
            needs=("statut", "vitrine"), id="CHK-RESERVE-VITRINE",
            label="Une fiche « en réserve » n'occupe pas de vitrine",
            rule_text="statut « en réserve » ⇒ vitrine vide",
            title="En réserve, mais dans une vitrine",
            explain=lambda r: f"{r['id']} « {r['fields']['titre']} » a le statut « en réserve », mais elle occupe "
                              f"la vitrine {r['fields']['vitrine']}"
                              + (f" depuis le {day(r['fields'].get('depuis'))}." if r['fields'].get('depuis') else "."),
            why_it_matters="Si elle est bien en salle, l'application cache aux visiteurs une réussite qu'ils peuvent voir.",
            suggested_action="Passer voir la vitrine : si la réussite y est, corriger le statut en « exposée ».",
            suggested_reasons={
                "confirmed": ["Vitrine occupée, cartel en place : la réussite est exposée."],
                "rejected": ["Vitrine préparée mais vide : l'installation est prévue plus tard."],
                "needs_info": ["Passer voir la vitrine."],
            },
        ),
    ],
}
