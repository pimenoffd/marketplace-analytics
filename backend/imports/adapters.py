"""Local pages use the same normalized fields as the import service."""


def pages(records, size=100):
    for start in range(0, len(records), size):
        yield records[start : start + size]
