from django.core.management.base import BaseCommand
from database.schema import init_catalog


class Command(BaseCommand):
    help = "Initialiser les validateurs et les index MongoDB."

    def handle(self, **options):
        init_catalog()
