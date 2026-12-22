from datetime import date
from types import SimpleNamespace as Row

import pytest

from ledger.fifo import StockShortage, allocate


def test_fifo_and_shortage():
    batches = [
        Row(id=1, day=date(2026, 12, 1), qty=1, unit_cost_kop=80000),
        Row(id=2, day=date(2026, 12, 3), qty=2, unit_cost_kop=100000),
    ]
    sales = [Row(id=1, day=date(2026, 12, 5), qty=2)]
    assert allocate(batches, sales) == [(1, 1, 1, 80000), (1, 2, 1, 100000)]
    sales[0].day = date(2026, 12, 2)
    with pytest.raises(StockShortage):
        allocate(batches, sales)


def test_equal_dates_receipt_first_and_fractional_quantity_rejected():
    day = date(2026, 12, 1)
    batch = Row(id=3, day=day, qty=2, unit_cost_kop=70000)
    sale = Row(id=2, day=day, qty=1)
    assert allocate([batch], [sale]) == [(2, 3, 1, 70000)]
    sale.qty = 0.5
    with pytest.raises(ValueError):
        allocate([batch], [sale])
