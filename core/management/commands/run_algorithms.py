from django.core.management.base import BaseCommand
from services.algorithms import analyze


class Command(BaseCommand):
    def handle(self, **options):
        self.stdout.write(analyze())
