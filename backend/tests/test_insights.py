from datetime import date
from types import SimpleNamespace

from analytics.insights import make_insights
from analytics.reports import empty_metrics, previous_period


def test_previous_calendar_month_and_inventory_threshold():
    assert previous_period(date(2026, 3, 1), date(2026, 3, 31)) == (
        date(2026, 2, 1),
        date(2026, 2, 28),
    )
    inv = [{"product": 1, "name": "A", "qty": 6, "value": 600, "days_left": None}]
    history = [(date(2026, 3, 28), {"product": 1, "qty": 28})]
    result = make_insights(
        empty_metrics(),
        empty_metrics(),
        [],
        inv,
        history,
        date(2026, 3, 28),
        [SimpleNamespace(product_id=1, day=date(2026, 3, 1))],
        {1: 28},
    )
    assert inv[0]["days_left"] == 6
    assert result[0]["title"] == "Риск дефицита"
    inv[0]["days_left"] = None
    assert not make_insights(
        empty_metrics(),
        empty_metrics(),
        [],
        inv,
        history,
        date(2026, 3, 28),
        [SimpleNamespace(product_id=1, day=date(2026, 3, 2))],
        {1: 28},
    )
    assert inv[0]["days_left"] is None


def test_comparisons_profit_per_unit_and_expense_share():
    previous = empty_metrics()
    previous.update(revenue=10000, expenses=1000, margin_pct=20)
    totals = empty_metrics()
    totals.update(revenue=15000, expenses=3000, margin_pct=15)
    products = [{"product": 1, "name": "A", "qty": 3, "profit": 600}]
    history = [(date(2026, 3, 5), {"id": 42, "product": 1, "qty": 3})]
    insights = make_insights(
        totals,
        previous,
        products,
        [],
        history,
        date(2026, 3, 31),
        [],
        {},
        date(2026, 3, 1),
    )
    by_title = {item["title"]: item for item in insights}
    assert by_title["Выручка к предыдущему периоду"]["detail"] == "+50.0%"
    assert by_title["Изменение маржи"]["detail"] == "-5.0 п.п."
    assert "2.00 ₽" in by_title["Прибыль на единицу"]["detail"]
    assert by_title["Прибыль на единицу"]["sale_ids"] == [42]
    assert "Доля расходов выросла" in by_title
    previous["revenue"] = 0
    previous["margin_pct"] = None
    insights = make_insights(totals, previous, [], [], [], date(2026, 3, 31), [], {})
    assert not insights
