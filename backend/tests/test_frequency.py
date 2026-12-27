from itertools import combinations_with_replacement

import pytest

from backend.algorithms import Result, Supply, brute_force, prepare, two_pointer
from backend.algorithms.frequency import FrequencyIndex


def test_frequency_against_independent_ordered_pairs():
    for n in range(8):
        for prices in combinations_with_replacement((10, 11, 14, 18), n):
            items = [Supply(f"P{i}", p) for i, p in enumerate(prices)]
            data = prepare(reversed(items))
            index = FrequencyIndex.build(data)
            for target in range(19, 38):
                expected = next(((items[i].id, items[j].id) for i in range(n)
                                 for j in range(n-1, i, -1)
                                 if prices[i] + prices[j] == target), None)
                result = index.search(target)
                assert result.pair == expected == brute_force(data, target).pair == two_pointer(data, target).pair
                assert result.total == (target if expected else None)
                assert result.comparisons <= len(set(prices))


def test_frequency_distinct_ids_and_snapshot():
    data = prepare([Supply("a", 500), Supply("A", 500, 20), Supply("B", 500),
                    Supply("C", 500, 0), Supply("D", 500, eligible=False)])
    index = FrequencyIndex.build(data)
    assert index.search(1000) == Result(("A", "a"), 1000, 1)
    assert index.search(1001) == Result(None, None, 1)
    assert not index.buckets.flags.writeable
    assert FrequencyIndex.build(prepare([Supply("A", 500, 20)])).search(1000) == Result(None, None, 0)
    assert FrequencyIndex.build(prepare([])).search(1000) == Result(None, None, 0)


def test_frequency_boundaries():
    data = prepare([Supply("A", 10), Supply("B", 10000)])
    index = FrequencyIndex.build(data)
    assert index.search(10010) == Result(("A", "B"), 10010, 1)
    assert not index.search(2**63-1).found
    for target in (0, -1, 1.1, True, 2**63):
        with pytest.raises(ValueError):
            index.search(target)
    for price in (9, 10001):
        with pytest.raises(ValueError):
            FrequencyIndex.build(prepare([Supply("X", price)]))


def test_all_integer_prices_and_worst_case():
    # Both odd and even prices, two distinct IDs per price, no valid sum.
    items = (Supply(f"{value}-{suffix}", value) for value in range(10, 10001)
             for suffix in ("B", "A"))
    data = prepare(items)
    index = FrequencyIndex.build(data)
    assert index.buckets.nbytes == 9991 * 3 * 8
    assert index.search(20001) == Result(None, None, 9991)
    assert index.search(20000).pair == ("10000-A", "10000-B")
    assert index.search(20).pair == ("10-A", "10-B")
    assert index.search(10001).pair == two_pointer(data, 10001).pair


def test_srs_example():
    data = prepare(Supply(f"P{i}", p) for i, p in enumerate([100, 300, 500, 700, 800, 900], 101))
    index = FrequencyIndex.build(data)
    assert index.search(1500) == Result(("P104", "P105"), 1500, 5)
    assert index.search(1501) == two_pointer(data, 1501)
