from django.core.management.base import BaseCommand
from services.graph import sync


class Command(BaseCommand):
    def handle(self, **options):
        nodes, edges = sync()
        self.stdout.write(f"{nodes} nœuds, {edges} relations")
