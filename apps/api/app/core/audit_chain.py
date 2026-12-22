"""Hash-chained audit events (tamper evidence).

Purpose: each audit row stores ``prev_hash`` and ``hash = SHA256(prev_hash | canonical
event)``. Editing or deleting any past row breaks every later hash, which
``verify_chain`` detects. The database additionally forbids UPDATE/DELETE on the table.
Security: events carry metadata only (IDs, codes, counts) -- never document content.
Used by: db.session.append_audit, tenancy tests, audit export (Day 4).
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

GENESIS = "0" * 64


def canonical(event: dict[str, Any]) -> str:
    return json.dumps(event, sort_keys=True, separators=(",", ":"), default=str)


def compute_hash(prev_hash: str, event: dict[str, Any]) -> str:
    return hashlib.sha256(f"{prev_hash}|{canonical(event)}".encode()).hexdigest()


@dataclass(frozen=True)
class ChainRow:
    prev_hash: str
    hash: str
    event: dict[str, Any]


def verify_stream(rows: Iterable[tuple[int, ChainRow]]) -> int | None:
    """The ID of the first broken row, or None if the chain is intact (finding B11).

    Same check as ``verify_chain``, but it takes (id, row) pairs and keeps only one hash in
    memory, so a tenant with years of events is verified without loading them all. It
    returns the row's own ID rather than a position, because nothing here is indexable.
    """
    prev = GENESIS
    for row_id, row in rows:
        if row.prev_hash != prev or row.hash != compute_hash(prev, row.event):
            return row_id
        prev = row.hash
    return None


def verify_chain(rows: Iterable[ChainRow]) -> int | None:
    """Return None if the chain is intact, else the 0-based index of the first bad row."""
    prev = GENESIS
    for i, row in enumerate(rows):
        if row.prev_hash != prev or row.hash != compute_hash(prev, row.event):
            return i
        prev = row.hash
    return None
