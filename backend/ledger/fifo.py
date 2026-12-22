class StockShortage(ValueError):
    def __init__(self, day, qty):
        self.day, self.qty = day, qty
        super().__init__(f"Недостаточно товара на {day}: {qty}")


def allocate(batches, sales):
    events = [(b.day, 0, b.id, b) for b in batches] + [
        (s.day, 1, s.id, s) for s in sales
    ]
    queue = []
    result = []
    for day, kind, _, row in sorted(events):
        if type(row.qty) is not int or row.qty <= 0:
            raise ValueError("Количество должно быть положительным целым")
        if kind == 0:
            queue.append([row, row.qty])
            continue
        remaining = row.qty
        for item in queue:
            used = min(remaining, item[1])
            if used:
                result.append((row.id, item[0].id, used, item[0].unit_cost_kop))
                item[1] -= used
                remaining -= used
            if not remaining:
                break
        if remaining:
            raise StockShortage(day, remaining)
    return result
