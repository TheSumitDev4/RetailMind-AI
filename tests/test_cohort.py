from datetime import datetime

from openpyxl import Workbook

from scripts.uci_cohort import transactions


def test_cohort_keeps_customer_history_without_duplicate_december():
    book = Workbook()
    first = book.active
    book.create_sheet()

    def example(day, buyer, order):
        return [order, "900A", "Tea", 3, day, 2.25, buyer, "United Kingdom"]

    for sheet in book:
        sheet.append(["Header"])
    first.append(example(datetime(2010, 11, 30), 16, "1"))
    for sheet in book:
        sheet.append(example(datetime(2010, 12, 1), 16, "2"))
        sheet.append(example(datetime(2010, 12, 1), 16, "C3"))
        sheet.append(example(datetime(2010, 12, 1), 17, "4"))
    rows = list(transactions(book))
    assert [row[1] for row in rows] == ["1", "2"]
    assert rows[0][7] == rows[1][7] == "B0001"
    assert rows[1][-2:] == ("", "GBP")
