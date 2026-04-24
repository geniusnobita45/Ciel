"""
Ciel — Immutable Audit Chain (Phase 13)

Every record chained via SHA256. Tampering any record invalidates all future records.
No mutable audit history allowed.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

CHAIN_DIR = os.path.join(os.path.expanduser("~"), ".ciel_runtime", "audit_chain")
CHAIN_FILE = os.path.join(CHAIN_DIR, "chain.jsonl")
GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class AuditBlock:
    block_id: str
    sequence: int
    timestamp: float
    connector: str
    action: str
    target: str
    executed: bool
    success: bool
    rationale: str
    previous_hash: str
    block_hash: str


class ImmutableChain:
    """Append-only audit chain. SHA256 linked. Tamper-detectable."""

    _cache: list[AuditBlock] = []
    _loaded: bool = False

    @classmethod
    def _ensure_dir(cls):
        os.makedirs(CHAIN_DIR, exist_ok=True)

    @classmethod
    def _load(cls):
        if cls._loaded:
            return
        cls._cache.clear()
        cls._ensure_dir()
        if os.path.exists(CHAIN_FILE):
            with open(CHAIN_FILE, "r") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    data = json.loads(line)
                    cls._cache.append(AuditBlock(
                        block_id=data["block_id"],
                        sequence=data["sequence"],
                        timestamp=data["timestamp"],
                        connector=data["connector"],
                        action=data["action"],
                        target=data["target"],
                        executed=data["executed"],
                        success=data["success"],
                        rationale=data["rationale"],
                        previous_hash=data["previous_hash"],
                        block_hash=data["block_hash"],
                    ))
        cls._loaded = True

    @classmethod
    def _compute_hash(cls, sequence: int, timestamp: float, connector: str,
                       action: str, target: str, executed: bool, success: bool,
                       rationale: str, previous_hash: str) -> str:
        payload = json.dumps({
            "seq": sequence, "ts": timestamp, "connector": connector,
            "action": action, "target": target, "executed": executed,
            "success": success, "rationale": rationale,
            "prev": previous_hash,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    @classmethod
    def append(cls, connector: str, action: str, target: str,
               executed: bool, success: bool, rationale: str = "") -> AuditBlock:
        """Append a new block to the immutable chain."""
        cls._load()
        cls._ensure_dir()

        sequence = len(cls._cache)
        previous_hash = cls._cache[-1].block_hash if cls._cache else GENESIS_HASH
        ts = time.time()
        bid = f"block-{uuid.uuid4().hex[:10]}"

        block_hash = cls._compute_hash(
            sequence, ts, connector, action, target,
            executed, success, rationale, previous_hash,
        )

        block = AuditBlock(
            block_id=bid, sequence=sequence, timestamp=ts,
            connector=connector, action=action, target=target,
            executed=executed, success=success, rationale=rationale,
            previous_hash=previous_hash, block_hash=block_hash,
        )

        # Append to disk
        with open(CHAIN_FILE, "a") as f:
            f.write(json.dumps({
                "block_id": block.block_id, "sequence": block.sequence,
                "timestamp": block.timestamp, "connector": block.connector,
                "action": block.action, "target": block.target,
                "executed": block.executed, "success": block.success,
                "rationale": block.rationale, "previous_hash": block.previous_hash,
                "block_hash": block.block_hash,
            }) + "\n")

        cls._cache.append(block)
        return block

    @classmethod
    def verify_chain_integrity(cls) -> tuple[bool, str, int]:
        """Verify entire chain. Returns (valid, message, first_invalid_block).
        
        Detects: edited records, deleted records, reordered records.
        """
        cls._load()

        if not cls._cache:
            return True, "Empty chain. Valid.", -1

        for i, block in enumerate(cls._cache):
            # Verify previous hash linkage
            expected_prev = cls._cache[i - 1].block_hash if i > 0 else GENESIS_HASH
            if block.previous_hash != expected_prev:
                return False, (
                    f"TAMPERED: Block {i} previous_hash mismatch. "
                    f"Expected {expected_prev[:16]}, got {block.previous_hash[:16]}. "
                    f"Chain broken at sequence {i}."
                ), i

            # Verify block hash
            expected_hash = cls._compute_hash(
                block.sequence, block.timestamp, block.connector,
                block.action, block.target, block.executed,
                block.success, block.rationale, block.previous_hash,
            )
            if block.block_hash != expected_hash:
                return False, (
                    f"TAMPERED: Block {i} hash mismatch. "
                    f"Expected {expected_hash[:16]}, got {block.block_hash[:16]}. "
                    f"Record was edited."
                ), i

            # Verify sequence
            if block.sequence != i:
                return False, (
                    f"TAMPERED: Block {i} sequence mismatch. "
                    f"Expected {i}, got {block.sequence}. "
                    f"Records were reordered or deleted."
                ), i

        return True, f"Chain valid. {len(cls._cache)} blocks verified.", -1

    @classmethod
    def get_chain(cls) -> list[AuditBlock]:
        cls._load()
        return list(cls._cache)

    @classmethod
    def length(cls) -> int:
        cls._load()
        return len(cls._cache)

    @classmethod
    def get_block(cls, sequence: int) -> AuditBlock | None:
        cls._load()
        if 0 <= sequence < len(cls._cache):
            return cls._cache[sequence]
        return None

    @classmethod
    def clear(cls):
        """Testing only."""
        cls._cache.clear()
        cls._loaded = False
        if os.path.exists(CHAIN_FILE):
            os.remove(CHAIN_FILE)
