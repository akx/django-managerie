import datetime
import sys

from django.core.management import BaseCommand, CommandError
from django.core.management.base import CommandParser


class Command(BaseCommand):
    managerie_download_filename = "download.txt"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--start", type=datetime.date.fromisoformat, required=True)
        parser.add_argument("--end", type=datetime.date.fromisoformat, default="2026-12-31")
        parser.add_argument("--fail", choices=["error", "exit"])

    def handle(self, start, end, fail, **options):
        self.managerie_download_filename = f"download-{start:%Y}.txt"
        self.stdout.write(f"päiviä: {(end - start).days}")
        if fail == "error":
            raise CommandError("oh no")
        if fail == "exit":
            sys.exit(1)
