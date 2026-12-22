from datetime import date

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from ledger.models import Account, Batch, Dataset, Listing, Warehouse


@pytest.mark.django_db
def test_listing_intervals_and_dataset_constraints():
    call_command("seed_demo")
    ds = Dataset.objects.get(code="tz")
    account = Account.objects.get(dataset=ds, marketplace__code="Ozon")
    listing = Listing.objects.get(account=account, external_sku="A")
    other = Dataset.objects.get(code="demo")
    with pytest.raises(IntegrityError), transaction.atomic():
        Listing.objects.create(
            account=account,
            external_sku="A",
            product=listing.product,
            valid_from=date(2026, 12, 1),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        Listing.objects.create(
            account=account,
            external_sku="foreign",
            product=other.product_set.first(),
            valid_from=date(2026, 1, 1),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        Batch.objects.create(
            product=listing.product,
            warehouse=Warehouse.objects.get(dataset=other, code="main"),
            day=date(2026, 1, 1),
            qty=1,
            unit_cost_kop=1,
        )
