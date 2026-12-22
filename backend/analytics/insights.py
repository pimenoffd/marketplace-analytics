from datetime import timedelta


def make_insights(
    totals, previous, products, inventory, history, end, batches, velocity, start=None
):
    result = []
    if previous["revenue"]:
        change = (totals["revenue"] - previous["revenue"]) * 100 / previous["revenue"]
        result.append(
            {
                "title": "Выручка к предыдущему периоду",
                "detail": f"{change:+.1f}%",
                "tone": "info",
            }
        )
    if totals["margin_pct"] is not None and previous["margin_pct"] is not None:
        change = totals["margin_pct"] - previous["margin_pct"]
        result.append(
            {
                "title": "Изменение маржи",
                "detail": f"{change:+.1f} п.п.",
                "tone": "info",
            }
        )
    for product in products:
        sale_ids = [
            row["id"]
            for day, row in history
            if row["product"] == product["product"] and (start is None or day >= start)
        ]
        if product["qty"]:
            result.append(
                {
                    "title": "Прибыль на единицу",
                    "detail": f"{product['name']}: {product['profit'] / product['qty'] / 100:.2f} ₽",
                    "tone": "info",
                    "sale_ids": sale_ids,
                }
            )
        if product["profit"] < 0:
            result.append(
                {
                    "title": "Убыточный товар",
                    "detail": f"{product['name']}: прибыль {product['profit'] / 100:.2f} ₽",
                    "tone": "bad",
                    "sale_ids": sale_ids,
                }
            )
    if totals["revenue"] and previous["revenue"]:
        current_share = totals["expenses"] / totals["revenue"]
        previous_share = previous["expenses"] / previous["revenue"]
        if current_share > previous_share:
            result.append(
                {
                    "title": "Доля расходов выросла",
                    "detail": f"{previous_share * 100:.1f}% → {current_share * 100:.1f}%",
                    "tone": "warn",
                }
            )
    covered = {b.product_id for b in batches if b.day <= end - timedelta(days=27)}
    for item in inventory:
        qty = velocity.get(item["product"])
        if item["product"] in covered and qty:
            item["days_left"] = item["qty"] * 28 / qty
            if item["days_left"] < 7:
                result.append(
                    {
                        "title": "Риск дефицита",
                        "detail": f"{item['name']}: запас на {item['days_left']:.1f} дня",
                        "tone": "warn",
                    }
                )
    return sorted(result, key=lambda x: {"bad": 0, "warn": 1, "info": 2}[x["tone"]])
