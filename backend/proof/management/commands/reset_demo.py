from django.core.management.base import BaseCommand

from proof.models import Event, Investigation


class Command(BaseCommand):
    help = "Delete all investigations and history so the demo starts fresh."

    def handle(self, *args, **options):
        Event.objects.all().delete()
        Investigation.objects.all().delete()
        self.stdout.write(self.style.SUCCESS("Demo reset: no investigations, no history."))
