"""Experimental index for a fixed, sorted and eligible catalogue snapshot."""
from dataclasses import dataclass

import numpy as np
from numba import njit
from numpy.typing import NDArray

from .search import Catalogue, Result, _positive, _result

MIN_PRICE = 10
MAX_PRICE = 10_000
RANGE = MAX_PRICE - MIN_PRICE + 1


@njit(cache=True)
def build_buckets(prices):
    """Return packed (price, first sorted position, frequency) triples."""
    counts = np.zeros(RANGE, dtype=np.int64)
    distinct = 0
    previous = MIN_PRICE
    for price in prices:
        if price < previous or price > MAX_PRICE:
            raise ValueError("Expected sorted prices between 10 and 10000")
        previous = price
        slot = price - MIN_PRICE
        if counts[slot] == 0:
            distinct += 1
        counts[slot] += 1
    buckets = np.empty(3 * distinct, dtype=np.int64)
    first = 0
    offset = 0
    for slot, count in enumerate(counts):
        if count:
            buckets[offset] = slot + MIN_PRICE
            buckets[offset + 1] = first
            buckets[offset + 2] = count
            first += count
            offset += 3
    return buckets


def build_index(prices):
    buckets = build_buckets(prices)
    buckets.flags.writeable = False
    return buckets


@njit(cache=True)
def frequency_loop(buckets, target):
    left, right = 0, len(buckets) - 3
    comparisons = np.int64(0)
    while left < right or (left == right and buckets[left + 2] >= 2):
        total = buckets[left] + buckets[right]
        comparisons += 1
        if total == target:
            # Match the first and last IDs still reachable by ordinary pointers.
            return buckets[left + 1], buckets[right + 1] + buckets[right + 2] - 1, comparisons
        if total < target:
            left += 3
        else:
            right -= 3
    return -1, -1, comparisons


@dataclass(frozen=True)
class FrequencyIndex:
    catalogue: Catalogue
    buckets: NDArray[np.int64]

    @classmethod
    def build(cls, catalogue: Catalogue) -> "FrequencyIndex":
        return cls(catalogue, build_index(catalogue.prices))

    def search(self, target: int) -> Result:
        _positive(target, "Target")
        return _result(self.catalogue, frequency_loop(self.buckets, target))
