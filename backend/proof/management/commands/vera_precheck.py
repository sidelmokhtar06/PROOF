"""Check fiches online ahead of time and save the answers (proof/data/vera_checks.json).

    python manage.py vera_precheck              # Salle 1 fiches that can be checked, demo fiches first
    python manage.py vera_precheck M-07 M-03    # only these
    python manage.py vera_precheck --limit 3    # at most 3 new checks (free quota)
    python manage.py vera_precheck --force M-07 # check again

Resumable: already saved fiches are skipped and each answer is saved as soon as it arrives, so it can
stop on the free quota and continue tomorrow. Saved checks make the page instant and are what Vera
falls back to when the AI can't be reached.
"""
import json

from django.core.management.base import BaseCommand

from proof import vera
from proof.subject import FICHES, FUTURE_LEVELS, PLANTED

DEMO_FIRST = ["M-07", "M-03", "M-18"]  # the fiches the demo shows


def checkable_salle1():
    ids = [f["id"] for f in [*FICHES, *PLANTED.values()] if f["id"].startswith("M-")
           and f["fields"].get("niveau") and f["fields"]["niveau"] not in FUTURE_LEVELS]
    return [i for i in DEMO_FIRST if i in ids] + [i for i in ids if i not in DEMO_FIRST]


def save(checks):
    data = {"_about": "Vera's online checks made ahead of time by `manage.py vera_precheck`. "
                      "Each answer is the API's VeraAnswer (docs/API_CONTRACT.md).", "checks": checks}
    tmp = vera.SAVED.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(vera.SAVED)


class Command(BaseCommand):
    help = "Check fiches online ahead of time and save the answers."

    def add_arguments(self, parser):
        parser.add_argument("fiches", nargs="*")
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--force", action="store_true")

    def handle(self, fiches, limit, force, **_):
        checks = vera.saved_checks()
        todo = [f for f in (fiches or checkable_salle1()) if force or f not in checks]
        unknown = [f for f in todo if not vera.fiche_by_id(f)]
        if unknown:
            self.stderr.write(f"Unknown fiches: {', '.join(unknown)}")
            return
        todo = todo[:limit] if limit is not None else todo
        self.stdout.write(f"{len(checks)} saved, {len(todo)} to check.")
        for fid in todo:
            try:
                a = vera.answer(vera.precheck_question(fid), fid)
            except vera.VeraUnavailable as e:
                self.stdout.write(self.style.WARNING(f"{fid}: stopped, {e} Run again later to continue."))
                break
            checks[fid] = a
            save(checks)
            dates = " ".join(f"{d['year']}:{d['status']}" + (f"({d['strength']})" if d["strength"] else "") for d in a["dates"])
            self.stdout.write(f"{fid}: {a['status']}{' · ' + a['strength'] if a['strength'] else ''} · {dates} · {len(a['steps'])} searches")
        self.stdout.write(f"{len(checks)} saved in {vera.SAVED.name}.")
