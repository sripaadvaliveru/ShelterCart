from itertools import combinations, product

import pytest

from backend.algorithms import Catalogue, Result, Step, Supply, brute_force, prepare, two_pointer


def test_presorted_two_pointer_path():
    rows = [{"id": key, "price": 500} for key in ("A", "B", "a")]
    data = Catalogue.from_sorted_stock(rows)
    assert two_pointer(data, 1000) == Result(("A", "a"), 1000, 1)
    assert two_pointer(Catalogue.from_sorted_stock([]), 1) == Result(None, None, 0)
    with pytest.raises(ValueError, match="ordered"):
        Catalogue.from_sorted_stock(rows[::-1])


def catalogue(prices):
    return prepare(Supply(chr(65 + i), price) for i, price in enumerate(prices))


def test_t01_and_t10_worked_example():
    data = prepare(Supply(f"P{i}", p) for i, p in enumerate([100, 300, 500, 700, 800, 900], 101))
    pair = ("P104", "P105")
    assert brute_force(data, 1500) == Result(pair, 1500, 14)
    assert two_pointer(data, 1500) == Result(pair, 1500, 5)
    assert two_pointer(data, 1500, trace=True) == Result(pair, 1500, 5, (
        Step(0, 5, 1000, "advance_left"),
        Step(1, 5, 1200, "advance_left"),
        Step(2, 5, 1400, "advance_left"),
        Step(3, 5, 1600, "retreat_right"),
        Step(3, 4, 1500, "return"),
    ))


@pytest.mark.parametrize("search", [brute_force, two_pointer])
def test_t02_to_t05(search):
    assert search(catalogue([400, 200, 300, 100]), 500).pair == ("D", "A")
    assert search(catalogue([500] * 3), 1000).pair == ("A", "C")
    assert search(catalogue([]), 1000) == Result(None, None, 0)
    data = prepare([Supply("A", 500, 2), Supply("B", 500, 0), Supply("C", 500, eligible=False)])
    assert data.ids == ("A",)
    assert search(data, 1000) == Result(None, None, 0)


@pytest.mark.parametrize("target", ["", -1, 0, 2.5, "text", True, None, 2**63])
def test_t06_invalid_target(target):
    for search in (brute_force, two_pointer):
        with pytest.raises(ValueError, match="Target"):
            search(catalogue([1, 2]), target)


def test_t07_miss():
    data = catalogue([100, 200, 300])
    assert brute_force(data, 600) == Result(None, None, 3)
    assert two_pointer(data, 600) == Result(None, None, 2)


def test_ordinal_sort_and_validation():
    data = prepare([Supply(key, 10) for key in ("a", "B", "A")])
    assert data.ids == ("A", "B", "a")
    with pytest.raises(ValueError, match="Duplicate"):
        prepare([Supply("A", 10), Supply("A", 20, 0)])
    for invalid in [Supply("", 1), Supply("A", 0), Supply("A", 2.5), Supply("A", 5, -1)]:
        with pytest.raises(ValueError):
            prepare([invalid])


def test_trace_bounds_and_overflow():
    data = prepare(Supply(str(i), 10) for i in range(101))
    assert two_pointer(data, 21).comparisons == 100
    with pytest.raises(ValueError, match="Narrow"):
        two_pointer(data, 21, trace=True)
    limited = prepare(Supply(str(i), 10, int(i != 100)) for i in range(101))
    assert len(two_pointer(limited, 21, trace=True).steps) == 99
    largest = 2**63 - 1
    data = catalogue([1, 2, largest])
    assert two_pointer(data, 3, trace=True).steps[0].total == 2**63
    for search in (two_pointer, brute_force):
        assert search(data, 3).pair == ("A", "B")


def test_exhaustive_small_catalogues():
    # Independent oracle: rank every valid pair by left ascending, right descending.
    for n in range(6):
        for prices in product(range(1, 4), repeat=n):
            data = catalogue(prices)
            for target in range(1, 8):
                valid = [(i, -j) for i, j in combinations(range(n), 2)
                         if data.prices[i] + data.prices[j] == target]
                expected = None
                if valid:
                    left, neg_right = min(valid)
                    expected = (data.ids[left], data.ids[-neg_right])
                for search in (brute_force, two_pointer):
                    result = search(data, target)
                    assert result.pair == expected
                    assert result.found == bool(valid)
                    assert result.total == (target if valid else None)
