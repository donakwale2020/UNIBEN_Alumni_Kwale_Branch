from django.core.management.base import BaseCommand
from portal.views import _process_thrift_monthly_snapshots

class Command(BaseCommand):
    help = "Accrue thrift loan interest and save the monthly second-Sunday loan snapshots."

    def handle(self, *args, **options):
        _process_thrift_monthly_snapshots()
        self.stdout.write(self.style.SUCCESS("Thrift monthly loan interest and snapshots processed."))
