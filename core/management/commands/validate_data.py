import json
from django.core.management.base import BaseCommand, CommandError
from services.graph import validate


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--require-minimums", action="store_true")

    def handle(self, **options):
        try:
            report = validate()
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
        if options["require_minimums"]:
            for key, minimum in (("documents", 1000), ("nodes", 500), ("relations", 1500)):
                if sum(report[key].values()) < minimum:
                    raise CommandError(f"Seuil de {minimum} non atteint pour {key}.")
