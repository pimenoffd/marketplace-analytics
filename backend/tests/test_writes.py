from datetime import date

import pytest
from django.core.management import call_command

from ledger.fifo import StockShortage
from ledger.models import Allocation, Batch, Dataset, Sale
from ledger.services import add_batch, add_sale


@pytest.mark.django_db
def test_seed_preview_and_historical_shortage():
    call_command("seed_demo")
    ds = Dataset.objects.get(code="tz")
    product = ds.product_set.get(sku="A")
    before = (ds.version, Sale.objects.count(), Allocation.objects.count())
    result = add_sale(
        ds.id, product.id, date(2026, 12, 7), 1, "Ozon", 150000, preview=True
    )
    ds.refresh_from_db()
    assert (ds.version, Sale.objects.count(), Allocation.objects.count()) == before
    assert result["cogs"] == 100000
    count = Batch.objects.count()
    with pytest.raises(StockShortage):
        add_sale(ds.id, product.id, date(2026, 11, 30), 1, "Ozon", 150000)
    assert Batch.objects.count() == count
    add_batch(ds.id, product.id, date(2026, 12, 2), 2, 70000)
    first = Sale.objects.get(listing__product=product, day=date(2026, 12, 5))
    assert sum(a.qty * a.unit_cost_kop for a in first.allocation_set.all()) == 150000


@pytest.mark.django_db(transaction=True)
def test_concurrent_sales_of_last_unit():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from django.db import close_old_connections

    from ledger.models import (
        Account,
        ExpenseType,
        Listing,
        Marketplace,
        Product,
        Warehouse,
    )

    ds = Dataset.objects.create(code="concurrent", name="Concurrent")
    product = Product.objects.create(dataset=ds, sku="ONE", name="One")
    Warehouse.objects.create(dataset=ds, code="main", name="Main")
    market = Marketplace.objects.create(code="Ozon", name="Ozon")
    account = Account.objects.create(
        dataset=ds, marketplace=market, external_code="test"
    )
    Listing.objects.create(
        account=account,
        product=product,
        external_sku="ONE",
        valid_from=date(2026, 1, 1),
    )
    for code in ("commission", "logistics", "advertising"):
        ExpenseType.objects.create(code=code, name=code)
    add_batch(ds.id, product.id, date(2026, 12, 1), 1, 100)
    barrier = Barrier(2)

    def sell():
        close_old_connections()
        barrier.wait(timeout=10)
        try:
            add_sale(ds.id, product.id, date(2026, 12, 2), 1, "Ozon", 200)
            return "ok"
        except StockShortage:
            return "shortage"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: sell(), range(2))) == ["ok", "shortage"]
    assert Sale.objects.count() == 1


@pytest.mark.django_db
def test_fractional_quantity_is_rejected():
    call_command("seed_demo")
    ds = Dataset.objects.get(code="tz")
    product = ds.product_set.get(sku="A")
    with pytest.raises(ValueError):
        add_batch(ds.id, product.id, date(2026, 12, 2), 1.5, 100)
    with pytest.raises(ValueError):
        add_sale(ds.id, product.id, date(2026, 12, 7), 1.5, "Ozon", 100)
