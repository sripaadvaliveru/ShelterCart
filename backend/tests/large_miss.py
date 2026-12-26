"""Explicit T11 count check. Excluded from routine pytest discovery."""

from backend.algorithms import Result, Supply, brute_force, prepare, two_pointer


def test_largest_miss():
    data = prepare(Supply(str(i), 10 + 2 * (i % 4996)) for i in range(500_000))
    assert two_pointer(data, 10_001) == Result(None, None, 499_999)
    assert brute_force(data, 10_001) == Result(None, None, 124_999_750_000)
