"""Show what the free API quotas have spent, without calling any API.

    python manage.py api_usage

Model calls today per provider (Gemini, OpenRouter), web searches this month (Tavily), and whether a
provider is cooling down after a refusal. Counters live in the Django cache (backend/.cache/).
"""
from django.core.management.base import BaseCommand

from proof import vera


class Command(BaseCommand):
    help = "Show today's model calls and this month's web searches against their limits."

    def handle(self, *args, **options):
        u = vera.usage_report()
        self.stdout.write(f"Usage on {u['day']} (UTC)")
        for name, m in u["models"].items():
            state = "no key" if not m["configured"] else (f"cooling down: {m['cooling_down']}" if m["cooling_down"] else "ready")
            self.stdout.write(f"  {name:<11} {m['calls_today']:>3} / {m['daily_limit']} calls today   [{state}]")
        t = u["tavily"]
        self.stdout.write(f"  {'tavily':<11} {t['searches_this_month']:>3} / {t['monthly_limit']} searches this month   "
                          f"[{'ready' if t['configured'] else 'no key'}]")
        self.stdout.write("ElevenLabs: python tools/make_voice.py --quota")
