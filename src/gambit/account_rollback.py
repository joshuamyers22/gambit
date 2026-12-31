"""Internal undo records for ordered accounting ledgers; no history copies."""
from __future__ import annotations

from typing import Any

from sortedcontainers import SortedDict

_MISSING = object()


class SortedDictJournal:
    """Retain first-touch values and an append frontier for one transaction.

    Ledger values and keys are immutable scalars/tuples. Writes beyond the
    original maximum need no per-entry undo: rollback discards that suffix.
    Existing values and inserts into older gaps are recorded before mutation.
    """

    def __init__(self, mapping: SortedDict) -> None:
        self.mapping = mapping
        self.maximum = mapping.peekitem(-1)[0] if mapping else _MISSING
        self.previous: dict[Any, tuple[Any, Any]] = {}

    def record(self, key: Any) -> None:
        if self.maximum is _MISSING or key > self.maximum:
            return
        if key not in self.previous:
            index = self._key_index(key)
            self.previous[key] = self.mapping.peekitem(index) if index is not None else (_MISSING, _MISSING)

    def _key_index(self, key: Any) -> int | None:
        # datetime64 equality can disagree with hashing across units. Locate
        # the actual dict key within its ordered equal range, so removal never
        # deletes a different equal-time key from SortedDict's sorted index.
        index = self.mapping.bisect_left(key)
        key_hash = hash(key)
        while index < len(self.mapping):
            stored_key, _ = self.mapping.peekitem(index)
            if stored_key != key:
                break
            if hash(stored_key) == key_hash:
                return index
            index += 1
        return None

    def rollback(self) -> None:
        if self.maximum is _MISSING:
            self.mapping.clear()
            return
        self._repair_partial_index()
        discard_from(self.mapping, self.maximum, inclusive=False)
        for key, (original_key, value) in self.previous.items():
            index = self._key_index(key)
            if index is not None:
                self.mapping.popitem(index)
            if original_key is not _MISSING:
                self.mapping[original_key] = value

    def _repair_partial_index(self) -> None:
        # SortedDict inserts into its sorted index before the underlying dict.
        # A one-shot allocation failure can interrupt that insertion, even
        # before SortedList updates its reported size. Inspect block metadata
        # only on rollback; rebuild the index from the still-authoritative dict
        # if interrupted. Normal admission never copies or scans old keys.
        index = self.mapping._list
        size = len(self.mapping)
        if (len(index) != size or sum(len(block) for block in index._lists) != size
                or len(index._maxes) != len(index._lists)):
            index.clear()
            index.update(dict.keys(self.mapping))


def discard_from(
    mapping: SortedDict,
    timestamp: Any,
    journal: SortedDictJournal | None = None,
    *,
    inclusive: bool = True,
) -> None:
    """Remove only an ordered suffix, recording each value before deletion."""
    boundary = mapping.bisect_left(timestamp) if inclusive else mapping.bisect_right(timestamp)
    while len(mapping) > boundary:
        key, _ = mapping.peekitem(-1)
        if journal is not None:
            journal.record(key)
        mapping.popitem()
