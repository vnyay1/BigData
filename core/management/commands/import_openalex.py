from django.core.management.base import BaseCommand, CommandError

from database.connections import mongo
from database.schema import IDS, init_catalog
from services.openalex import check_bundle, collect, export_bundle, read_bundle


class Command(BaseCommand):
    help = "Collecter OpenAlex ou réimporter un répertoire de quatre fichiers JSON."

    def add_arguments(self, parser):
        parser.add_argument("--from-json")
        parser.add_argument("--output", default="/exports/openalex")
        parser.add_argument("--search", default="machine learning medical imaging")
        parser.add_argument("--limit", type=int, default=1000)
        parser.add_argument("--references", type=int, default=100)

    def handle(self, **opts):
        try:
            if opts["from_json"]:
                tables = read_bundle(opts["from_json"])
            else:
                settings = {k: opts[k] for k in ("search", "limit", "references")}
                tables = collect(settings["search"], settings["limit"], settings["references"])
                export_bundle(opts["output"], tables, settings)
            check_bundle(tables)
        except (KeyError, ValueError, OSError) as exc:
            raise CommandError(str(exc)) from exc
        init_catalog()
        for name, key in IDS.items():
            for row in tables[name]:
                mongo()[name].update_one({key: row[key]}, {"$set": row}, upsert=True)
            self.stdout.write(f"{name} : {len(tables[name])}")
