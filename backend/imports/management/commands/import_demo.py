from django.core.management.base import BaseCommand
from django.db import transaction

from imports.adapters import pages
from imports.models import ImportRun
from imports.services import apply_page
from ledger.models import Account, Dataset


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, *args, **options):
        dataset = Dataset.objects.select_for_update().get(code="demo")
        # Synthetic independent source pages, separate from the assignment dataset.
        for account in Account.objects.filter(dataset=dataset):
            run = ImportRun.objects.create(account=account)
            market = account.marketplace.code
            records = [
                {
                    "kind": "sale",
                    "external_id": f"{market}-sale",
                    "version": 1,
                    "sku": "BAG",
                    "day": "2026-12-07",
                    "qty": 1,
                    "unit_price_kop": 150000,
                },
                {
                    "kind": "expense",
                    "external_id": f"{market}-fee",
                    "version": 1,
                    "sale_id": f"{market}-sale",
                    "expense_type": "commission",
                    "amount_kop": 2000,
                },
            ]
            for i, page in enumerate(pages(records, 2)):
                run = apply_page(run, page, str(i) if i else "", str(i + 1))
            run.status = "partial" if run.errors else "complete"
            run.save(update_fields=["status"])
