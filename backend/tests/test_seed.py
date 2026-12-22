from datetime import date

import pytest
from django.core.management import call_command

from analytics.reports import report
from ledger.management.commands.seed_demo import reset_dataset
from ledger.models import Dataset, Product


@pytest.mark.django_db
def test_demo_isolated():
    call_command("seed_demo")
    ds = Dataset.objects.get(code="demo")
    assert Product.objects.filter(dataset=ds).count() >= 5

    def read():
        return report(ds.pk, date(2026, 12, 1), date(2026, 12, 7))

    data = read()
    assert any(p["profit"] < 0 for p in data["by_product"])
    assert data["totals"]["profit"] > 0
    reset_dataset(Dataset.objects.get(code="tz").pk)
    call_command("seed_demo")
    assert read() == data


@pytest.mark.django_db
def test_stock_forecast_shared_by_marketplaces():
    call_command("seed_demo")
    ds = Dataset.objects.get(code="demo")
    args = (ds.pk, date(2026, 12, 1), date(2026, 12, 7))
    data = report(*args)
    assert report(*args, marketplace="WB")["inventory"] == data["inventory"]
    assert data["sales"][0]["unit_price_kop"] > 0


@pytest.mark.django_db
def test_reset_listing():
    from ledger.models import Listing

    call_command("seed_demo")
    ds = Dataset.objects.get(code="tz")
    listings = Listing.objects.filter(account__dataset=ds)
    listings.update(valid_to=date(2026, 12, 8))
    reset_dataset(ds.pk)
    assert listings.filter(valid_to__isnull=True).count() == 4


@pytest.mark.django_db
def test_assignment_totals_and_backdated_receipt(client):
    call_command("seed_demo")
    ds = Dataset.objects.get(code="tz")
    query = {"dataset": ds.pk, "start": "2026-12-01", "end": "2026-12-07"}

    def summary(**filters):
        return client.get("/api/reports/summary", {**query, **filters}).json()

    data = summary()
    assert data["stock_value"] == 280000
    totals = data["totals"]
    assert round(totals["margin_pct"], 2) == 23.33
    for key, amount in {
        "revenue": 690000,
        "cogs": 400000,
        "expenses": 129000,
        "profit": 161000,
    }.items():
        assert totals[key] == sum(s[key] for s in data["sales"]) == amount
    assert summary(end="2026-12-04")["totals"]["margin_pct"] is None
    assert summary(end="2026-12-05")["stock_value"] == 500000
    result = client.post(
        "/api/batches",
        {
            "dataset": ds.pk,
            "product": ds.product_set.get(sku="A").pk,
            "day": "2026-12-02",
            "qty": 2,
            "unit_cost_kop": 70000,
        },
        content_type="application/json",
    )
    assert result.status_code == 200
    assert [s["cogs"] for s in summary()["sales"]] == [150000, 70000, 120000]
