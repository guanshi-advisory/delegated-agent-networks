"""钉扎注册表：角色由公钥指纹推导，不由证据自报。

依据：25_G2规格修订补丁 §1.3
动机：G1 证明 `e.issuer_role = "third_party"` 一行赋值即可绕过 P-C4。
      本模块让"角色"成为一个查表结果，而不是一个可写的字段。

维护方式必须在实验中声明（三选一，见补丁 §八 第 1 条）：
  (a) 实验方开跑前冻结的 JSON —— 最简单，但独立性是实验方赋予的
  (b) 外部 CA / 目录 —— 更真实，但引入新的信任根
  (c) 多方签名 —— 成本最高
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

VALID_ROLES = ("performer", "client", "third_party")


class IssuerRegistry:
    """不可变的签发人注册表。

    条目格式：{ "<pubkey_fingerprint>": {"role": "...", "pinned_at": "..."} }
    """

    def __init__(self, mapping: dict[str, dict], source: str = "inline") -> None:
        for fp, rec in mapping.items():
            if "role" not in rec:
                raise ValueError(f"{fp}: registry entry missing 'role'")
            if rec["role"] not in VALID_ROLES:
                raise ValueError(
                    f"{fp}: role must be one of {VALID_ROLES}, got {rec['role']!r}"
                )
        # 冻结：拷贝一份并禁止后续修改
        self._m: dict[str, dict] = {k: dict(v) for k, v in mapping.items()}
        self.source = source
        self._hash = self._compute_hash()

    # ---- 构造 ----

    @classmethod
    def from_json(cls, path: str | Path) -> "IssuerRegistry":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls(data, source=str(p))

    @classmethod
    def from_roles(cls, roles: dict[str, str]) -> "IssuerRegistry":
        """便捷构造：{fingerprint: role}。"""
        return cls({fp: {"role": r, "pinned_at": ""} for fp, r in roles.items()})

    # ---- 查询（判定器唯一的入口） ----

    def is_pinned(self, issuer: str) -> bool:
        return issuer in self._m

    def role_of(self, issuer: str) -> str:
        """返回 'performer' | 'client' | 'third_party' | 'unregistered'。

        未登记不抛异常，返回 'unregistered' —— 由调用方决定如何处置
        （本实现：S1 过滤时直接剔除，见 adjudicator.admissible）。
        """
        rec = self._m.get(issuer)
        return rec["role"] if rec else "unregistered"

    # ---- 完整性 ----

    def _compute_hash(self) -> str:
        canonical = json.dumps(self._m, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @property
    def hash(self) -> str:
        return self._hash

    def __len__(self) -> int:
        return len(self._m)

    def __contains__(self, issuer: object) -> bool:
        return issuer in self._m

    def __repr__(self) -> str:
        return f"IssuerRegistry(n={len(self._m)}, hash={self._hash[:12]}…, source={self.source!r})"
