"""只追加日志 + Merkle 包含证明。

依据：白皮书 V1.2 §3.6
      「证书透明的只追加设计把该基底延伸到 Adv 自身的决定：
        包含证明使事后的插入或改写可被公开检测，
        因此判定者自身的历史本身就是可验证的证据」

两个性质：
  1. 追加即不可改 —— 每条记录的哈希包含前一条的哈希（哈希链）
  2. 单条可证明 —— 给定 index 与 proof，第三方能验证该条在树中，
     而不需要拿到整棵树

这两个性质正是 §3.7(b) 用来对付"怠惰的不可定"的：判定器的历史可被审计，
所以"每个判定器实例的不可定率"是一个公开统计量。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Optional


def _h(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


@dataclass
class LogEntry:
    index: int
    payload: Any
    prev_hash: str          # 前一条的 entry_hash（创世为 "0"*64）
    entry_hash: str         # sha256(prev_hash || sha256(payload))


class AppendOnlyLog:
    """内存实现。生产环境应换成持久化 + 定期锚定。"""

    GENESIS = "0" * 64

    def __init__(self) -> None:
        self._entries: list[LogEntry] = []

    # ---- 写 ----

    def append(self, payload: Any) -> LogEntry:
        idx = len(self._entries)
        prev = self._entries[-1].entry_hash if self._entries else self.GENESIS
        payload_hash = _h(_canonical(payload)).hex()
        eh = _h((prev + payload_hash).encode()).hex()
        e = LogEntry(index=idx, payload=payload, prev_hash=prev, entry_hash=eh)
        self._entries.append(e)
        return e

    # ---- 读 ----

    def __len__(self) -> int:
        return len(self._entries)

    def __getitem__(self, i: int) -> LogEntry:
        return self._entries[i]

    @property
    def leaves(self) -> list[str]:
        return [e.entry_hash for e in self._entries]

    def payloads(self) -> list[Any]:
        return [e.payload for e in self._entries]

    # ---- 哈希链校验 ----

    def verify_chain(self) -> tuple[bool, Optional[int]]:
        """返回 (是否完好, 第一个出问题的 index)。"""
        prev = self.GENESIS
        for i, e in enumerate(self._entries):
            if e.prev_hash != prev:
                return False, i
            expect = _h((e.prev_hash + _h(_canonical(e.payload)).hex()).encode()).hex()
            if e.entry_hash != expect:
                return False, i
            prev = e.entry_hash
        return True, None

    # ---- Merkle ----

    @property
    def root(self) -> str:
        return _merkle_root(self.leaves)

    def inclusion_proof(self, index: int) -> list[tuple[str, str]]:
        return _merkle_proof(self.leaves, index)

    def verify_inclusion(self, index: int, proof: list[tuple[str, str]],
                         root: Optional[str] = None) -> bool:
        root = root if root is not None else self.root
        return _verify_proof(self._entries[index].entry_hash, proof, root)

    # ---- 序列化 ----

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "entries": [
                {"index": e.index, "payload": e.payload,
                 "prev_hash": e.prev_hash, "entry_hash": e.entry_hash}
                for e in self._entries
            ],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "AppendOnlyLog":
        log = cls()
        for rec in d.get("entries", []):
            log._entries.append(LogEntry(
                index=rec["index"], payload=rec["payload"],
                prev_hash=rec["prev_hash"], entry_hash=rec["entry_hash"],
            ))
        return log


# ---------------------------------------------------------------------------
# Merkle 原语
# ---------------------------------------------------------------------------


def _merkle_root(leaves: list[str]) -> str:
    if not leaves:
        return hashlib.sha256(b"").hexdigest()
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level = level + [level[-1]]      # 奇数：末位与自身配对
        level = [
            _h((level[i] + level[i + 1]).encode()).hex()
            for i in range(0, len(level), 2)
        ]
    return level[0]


def _merkle_proof(leaves: list[str], index: int) -> list[tuple[str, str]]:
    if not (0 <= index < len(leaves)):
        raise IndexError(f"index {index} out of range (n={len(leaves)})")
    proof: list[tuple[str, str]] = []
    level = list(leaves)
    i = index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level = level + [level[-1]]
        sib = i ^ 1
        side = "left" if sib < i else "right"
        proof.append((side, level[sib]))
        level = [
            _h((level[j] + level[j + 1]).encode()).hex()
            for j in range(0, len(level), 2)
        ]
        i //= 2
    return proof


def _verify_proof(leaf: str, proof: list[tuple[str, str]], root: str) -> bool:
    h = leaf
    for side, sib in proof:
        if side == "left":
            h = _h((sib + h).encode()).hex()
        elif side == "right":
            h = _h((h + sib).encode()).hex()
        else:
            return False
    return h == root
