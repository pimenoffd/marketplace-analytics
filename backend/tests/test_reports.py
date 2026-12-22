from datetime import date
from pathlib import Path

import pytest
from django.db import connection

from analytics.reports import report
from ledger.models import (
    Account,
    Allocation,
    Batch,
    Dataset,
    Expense,
    ExpenseType,
    Listing,
    Marketplace,
    Product,
    Sale,
    Warehouse,
)


@pytest.mark.django_db
def test_report_costs_expenses_and_historical_stock():
    ds = Dataset.objects.create(code="test", name="Test")
    product = Product.objects.create(dataset=ds, sku="a", name="A")
    warehouse = Warehouse.objects.create(dataset=ds, code="w", name="W")
    market = Marketplace.objects.create(code="WB", name="WB")
    account = Account.objects.create(dataset=ds, marketplace=market, external_code="a")
    listing = Listing.objects.create(
        account=account, product=product, external_sku="a", valid_from=date(2026, 1, 1)
    )
    first = Batch.objects.create(
        product=product,
        warehouse=warehouse,
        day=date(2026, 12, 1),
        qty=1,
        unit_cost_kop=80000,
    )
    second = Batch.objects.create(
        product=product,
        warehouse=warehouse,
        day=date(2026, 12, 3),
        qty=3,
        unit_cost_kop=100000,
    )
    sale = Sale.objects.create(
        listing=listing,
        warehouse=warehouse,
        day=date(2026, 12, 5),
        qty=2,
        unit_price_kop=150000,
    )
    Allocation.objects.create(sale=sale, batch=first, qty=1, unit_cost_kop=80000)
    Allocation.objects.create(sale=sale, batch=second, qty=1, unit_cost_kop=100000)
    for code, amount in [
        ("commission", 30000),
        ("logistics", 15000),
        ("advertising", 10000),
    ]:
        kind = ExpenseType.objects.create(code=code, name=code)
        Expense.objects.create(sale=sale, expense_type=kind, amount_kop=amount)
    data = report(ds.id, date(2026, 12, 5), date(2026, 12, 5), marketplace="WB")
    assert data["totals"]["profit"] == 65000
    assert data["totals"]["cogs"] == 180000
    assert data["stock_value"] == 200000
    assert sum(row["profit"] for row in data["sales"]) == data["totals"]["profit"]
    earlier = report(ds.id, date(2026, 12, 1), date(2026, 12, 3))
    assert earlier["stock_value"] == 380000
    assert earlier["totals"]["margin_pct"] is None

    sql = (
        Path(__file__).resolve().parents[2] / "sql" / "financial-report.sql"
    ).read_text()
    with connection.cursor() as cursor:
        cursor.execute(
            sql,
            {"dataset": ds.id, "start": date(2026, 12, 5), "end": date(2026, 12, 5)},
        )
        rows = cursor.fetchall()
    assert len(rows) == 1
    assert tuple(rows[0][5:]) == (300000, 180000, 55000, 65000)
    assert tuple(rows[0][5:]) == tuple(
        data["totals"][k] for k in ("revenue", "cogs", "expenses", "profit")
    )
