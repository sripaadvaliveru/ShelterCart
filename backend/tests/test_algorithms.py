from itertools import combinations, product

import pytest

from backend.algorithms import Result, Supply, brute_force, prepare


def catalogue(prices):
    return prepare(Supply(chr(65 + i), price) for i, price in enumerate(prices))


def test_t01_worked_example():
    data = prepare(Supply(f"P{i}", p) for i, p in enumerate([100, 300, 500, 700, 800, 900], 101))
    pair = ("P104", "P105")
    assert brute_force(data, 1500) == Result(pair, 1500, 14)
def test_t02_to_t05():
    search = brute_force
    assert search(catalogue([400, 200, 300, 100]), 500).pair == ("D", "A")
    assert search(catalogue([500] * 3), 1000).pair == ("A", "C")
    assert search(catalogue([]), 1000) == Result(None, None, 0)
    data = prepare([Supply("A", 500, 2), Supply("B", 500, 0), Supply("C", 500, eligible=False)])
    assert data.ids == ("A",)
    assert search(data, 1000) == Result(None, None, 0)


@pytest.mark.parametrize("target", ["", -1, 0, 2.5, "text", True, None, 2**63])
def test_t06_invalid_target(target):
    with pytest.raises(ValueError, match="Target"):
        brute_force(catalogue([1, 2]), target)


def test_t07_miss():
    data = catalogue([100, 200, 300])
    assert brute_force(data, 600) == Result(None, None, 3)
def test_ordinal_sort_and_validation():
    data = prepare([Supply(key, 10) for key in ("a", "B", "A")])
    assert data.ids == ("A", "B", "a")
    with pytest.raises(ValueError, match="Duplicate"):
        prepare([Supply("A", 10), Supply("A", 20, 0)])
    for invalid in [Supply("", 1), Supply("A", 0), Supply("A", 2.5), Supply("A", 5, -1)]:
        with pytest.raises(ValueError):
            prepare([invalid])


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
                result = brute_force(data, target)
                assert result.pair == expected
                assert result.found == bool(valid)
                assert result.total == (target if valid else None)
                if not valid:
                    assert result.comparisons == n * (n - 1) // 2
