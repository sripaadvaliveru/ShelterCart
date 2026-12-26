"""Deterministic pair searches over eligible, in-stock supplies."""

from dataclasses import dataclass
from typing import Iterable, Literal, Mapping, Sequence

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

    @classmethod
    def from_sorted_stock(cls, rows: Sequence[Mapping]) -> "Catalogue":
        """Use prefiltered stock in (price, ID) order, without sorting again.

        The stock query guarantees unique IDs and positive integer prices.
        Preserve row positions for the visualiser and reject ordering drift.
        """
        prices = np.empty(len(rows), dtype=np.int64)
        ids = []
        previous = None
        for index, row in enumerate(rows):
            key = (row["price"], row["id"])
            if previous is not None and key <= previous:
                raise ValueError("Expected stock ordered by price then product ID")
            previous = key
            prices[index] = row["price"]
            ids.append(row["id"])
        prices.flags.writeable = False
        return cls(tuple(ids), prices)


@dataclass(frozen=True)
class Step:
    left: int
    right: int
    total: int
    action: Literal["advance_left", "retreat_right", "return"]


@dataclass(frozen=True)
class Result:
    pair: tuple[str, str] | None
    total: int | None
    comparisons: int
    steps: tuple[Step, ...] = ()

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


@njit(cache=True)
def pointer_loop(prices, target, positions=None):
    left, right = 0, len(prices) - 1
    comparisons = np.int64(0)
    while left < right:
        if positions is not None:
            positions[comparisons, 0] = left
            positions[comparisons, 1] = right
        comparisons += 1
        remainder = target - prices[left]
        if prices[right] == remainder:
            return left, right, comparisons
        if prices[right] < remainder:
            left += 1
        else:
            right -= 1
    return -1, -1, comparisons


def _result(data, indices, steps=()):
    left, right, count = indices
    if left < 0:
        return Result(None, None, count, steps)
    total = int(data.prices[left]) + int(data.prices[right])
    return Result((data.ids[left], data.ids[right]), total, count, steps)


def brute_force(data: Catalogue, target: int) -> Result:
    _positive(target, "Target")
    return _result(data, naive_loop(data.prices, target))


def two_pointer(data: Catalogue, target: int, *, trace: bool = False) -> Result:
    """Search inward from both endpoints. Only trace requests retain the path."""
    _positive(target, "Target")
    if not trace:
        return _result(data, pointer_loop(data.prices, target))
    if len(data.ids) > 100:
        raise ValueError("Trace supports up to 100 eligible supplies. Narrow the filters.")
    positions = np.empty((len(data.ids), 2), dtype=np.int64)
    indices = pointer_loop(data.prices, target, positions)
    steps = []
    for left, right in positions[:indices[2]]:
        total = int(data.prices[left]) + int(data.prices[right])
        action = "advance_left" if total < target else "retreat_right" if total > target else "return"
        steps.append(Step(int(left), int(right), total, action))
    return _result(data, indices, tuple(steps))
