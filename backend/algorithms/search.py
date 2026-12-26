"""Deterministic pair searches over eligible, in-stock supplies."""

from dataclasses import dataclass
from typing import Iterable

import numpy as np
from numba import njit
from numpy.typing import NDArray


@dataclass(frozen=True)
class Supply:
    id: str
    price: int
    quantity: int = 1
    eligible: bool = True


@dataclass(frozen=True)
class Catalogue:
    ids: tuple[str, ...]
    prices: NDArray[np.int64]


@dataclass(frozen=True)
class Result:
    pair: tuple[str, str] | None
    total: int | None
    comparisons: int

    @property
    def found(self) -> bool:
        return self.pair is not None


def _positive(value: int, field: str) -> None:
    if type(value) is not int or not 0 < value <= 2**63 - 1:
        raise ValueError(f"{field} must be a positive 64-bit integer")


def prepare(products: Iterable[Supply]) -> Catalogue:
    """Validate before filtering. Quantity never creates duplicate candidates."""
    seen = set()
    rows = []
    for item in products:
        if not isinstance(item.id, str) or not item.id.strip():
            raise ValueError("Product ID must be nonempty text")
        if item.id in seen:
            raise ValueError(f"Duplicate product ID: {item.id}")
        seen.add(item.id)
        _positive(item.price, "Price")
        if type(item.quantity) is not int or item.quantity < 0:
            raise ValueError("Quantity must be a non-negative integer")
        if type(item.eligible) is not bool:
            raise ValueError("Eligibility must be boolean")
        if item.eligible and item.quantity:
            rows.append((item.price, item.id))
    rows.sort()
    prices = np.fromiter((price for price, _ in rows), dtype=np.int64, count=len(rows))
    prices.flags.writeable = False
    return Catalogue(tuple(key for _, key in rows), prices)


# Benchmark entry points. Pass prepared prices and a validated signed int64 target.
# Comparing against the remainder avoids overflow when two prices exceed int64.
@njit(cache=True)
def naive_loop(prices, target):
    comparisons = np.int64(0)
    for left in range(len(prices) - 1):
        for right in range(len(prices) - 1, left, -1):
            comparisons += 1
            if prices[right] == target - prices[left]:
                return left, right, comparisons
    return -1, -1, comparisons


def _result(data, indices):
    left, right, count = indices
    if left < 0:
        return Result(None, None, count)
    total = int(data.prices[left]) + int(data.prices[right])
    return Result((data.ids[left], data.ids[right]), total, count)


def brute_force(data: Catalogue, target: int) -> Result:
    _positive(target, "Target")
    return _result(data, naive_loop(data.prices, target))
