"""签名后端。

依据：白皮书 V1.2 §3.2 第 1 级（密码学锚定的产物）
      §3.2：「任何第三方无需信任生产者即可核验」

两种实现，用途不同，**不可混用**：

  Ed25519Signer  真签名。公钥可公开，任何第三方可独立验签。
                 → 满足第 1 级的"无需信任生产者"要求。
                 → 需要 `cryptography` 包。

  HmacSigner     测试替身。对称密钥，验签方必须持有同一把密钥。
                 → **不满足第 1 级**：第三方无法独立验证，只能信任持钥方。
                 → 仅用于跑通链路与单元测试。

实验开跑前必须确认用的是哪一个。用 HmacSigner 跑出来的"第 1 级证据"
在论文里不能称为第 1 级——这一点写进 README 的已知边界。
"""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Optional, Protocol


class Signer(Protocol):
    """签名后端接口。"""

    @property
    def fingerprint(self) -> str: ...

    @property
    def tier_eligible(self) -> bool:
        """是否满足第 1 级"第三方可独立验证"。"""
        ...

    def sign(self, payload: bytes) -> bytes: ...

    def verify(self, payload: bytes, signature: bytes, fingerprint: str) -> bool: ...


def fingerprint_of(public_key: bytes) -> str:
    """公钥指纹：SHA-256 前 32 个十六进制字符。

    证据里的 `issuer` 字段用这个值。注册表也按它索引。
    """
    return hashlib.sha256(public_key).hexdigest()[:32]


# ---------------------------------------------------------------------------
# 测试替身
# ---------------------------------------------------------------------------


@dataclass
class HmacSigner:
    """对称签名。**仅用于测试**，不满足第 1 级。"""

    key: bytes

    def __post_init__(self) -> None:
        if len(self.key) < 16:
            raise ValueError("key too short")

    @classmethod
    def generate(cls) -> "HmacSigner":
        return cls(key=os.urandom(32))

    @property
    def fingerprint(self) -> str:
        # 用 key 派生一个稳定的公开标识（真签名里这是公钥指纹）
        return fingerprint_of(b"hmac:" + self.key)

    @property
    def tier_eligible(self) -> bool:
        return False

    def sign(self, payload: bytes) -> bytes:
        return hmac.new(self.key, payload, hashlib.sha256).digest()

    def verify(self, payload: bytes, signature: bytes, fingerprint: str) -> bool:
        if fingerprint != self.fingerprint:
            return False
        return hmac.compare_digest(self.sign(payload), signature)


# ---------------------------------------------------------------------------
# 真签名
# ---------------------------------------------------------------------------


class Ed25519Signer:
    """Ed25519。满足第 1 级：公钥可公开，第三方可独立验签。

    需要 `cryptography`：
        python -m pip install cryptography
    """

    def __init__(self, private_key, public_key) -> None:
        self._sk = private_key
        self._pk = public_key

    @classmethod
    def generate(cls) -> "Ed25519Signer":
        ed25519, _ = _require_crypto()
        sk = ed25519.Ed25519PrivateKey.generate()
        return cls(sk, sk.public_key())

    @classmethod
    def from_bytes(cls, raw_private: bytes) -> "Ed25519Signer":
        ed25519, _ = _require_crypto()
        sk = ed25519.Ed25519PrivateKey.from_private_bytes(raw_private)
        return cls(sk, sk.public_key())

    @property
    def public_bytes(self) -> bytes:
        from cryptography.hazmat.primitives import serialization
        return self._pk.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )

    @property
    def fingerprint(self) -> str:
        return fingerprint_of(self.public_bytes)

    @property
    def tier_eligible(self) -> bool:
        return True

    def sign(self, payload: bytes) -> bytes:
        return self._sk.sign(payload)

    def verify(self, payload: bytes, signature: bytes, fingerprint: str) -> bool:
        """注意：真签名下，验签只需要公钥，不需要本对象持有的私钥。

        这里为了接口一致保留实例方法；生产实现应改用
        `verify_with_public_key(payload, sig, public_key_bytes)`。
        """
        if fingerprint != self.fingerprint:
            return False
        try:
            self._pk.verify(signature, payload)
            return True
        except Exception:
            return False


def verify_with_public_key(payload: bytes, signature: bytes, public_key: bytes) -> bool:
    """第三方验签入口：只需要公钥。这是第 1 级"无需信任生产者"的实现。"""
    ed25519, _ = _require_crypto()
    from cryptography.exceptions import InvalidSignature
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(public_key).verify(signature, payload)
        return True
    except InvalidSignature:
        return False


def _require_crypto():
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519
        return ed25519, True
    except ImportError as e:
        raise ImportError(
            "Ed25519Signer 需要 `cryptography`。\n"
            "  安装：python -m pip install cryptography\n"
            "  或改用 HmacSigner（仅测试，不满足第 1 级）"
        ) from e


def default_signer() -> Signer:
    """优先真签名；不可用时退回测试替身，并打印明确警告。"""
    try:
        return Ed25519Signer.generate()
    except ImportError:
        import warnings
        warnings.warn(
            "cryptography 不可用，退回 HmacSigner（测试替身）。"
            "该签名不满足白皮书 §3.2 第 1 级的『第三方可独立验证』要求，"
            "不得用于正式实验。",
            RuntimeWarning,
            stacklevel=2,
        )
        return HmacSigner.generate()
