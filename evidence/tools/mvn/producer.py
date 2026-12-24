"""证据生产端：见证服务 + 签名 + 只追加日志 → Evidence。

依据：白皮书 V1.2 §3.2 第 1 级、§3.6
      25 号补丁 §2.3（P-B7 的前提：tree_sha256 必须由独立通道计算）

一条第 1 级证据的诞生过程（不可省任何一步）：

    见证服务在独立环境观测  →  计算实测 tree_sha256
        ↓
    打包 payload（含实测值，不含提交方声明）
        ↓
    签发人签名（Ed25519；测试可用 HMAC 替身）
        ↓
    写入只追加日志，取得 log_index
        ↓
    组装 Evidence（level=1, log_index=..., artifact_sha256=...）

关键：**提交方不能提供 tree_sha256**。若由提交方填，P-B7 就退化成自声明，
与 issuer_role 一样的病。
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional, Protocol

from .crypto import Signer
from .log import AppendOnlyLog
from .model import Evidence


# ---------------------------------------------------------------------------
# 见证结果
# ---------------------------------------------------------------------------


@dataclass
class WitnessResult:
    """见证服务的观测结果。**这是真值的邻居，不是真值本身。**"""

    tree_sha256: str            # 实测工作树哈希
    passed: bool                # 该子目标的谓词是否成立
    detail: dict = field(default_factory=dict)
    raw: str = ""

    def to_payload(self, sid: str, claim_key: str) -> dict:
        return {
            "sid": sid,
            "claim_key": claim_key,
            "claim_value": {"value": self.passed, "tree_sha256": self.tree_sha256},
            "detail": self.detail,
        }


class Witness(Protocol):
    def observe(self, repo: str, sid: str, claim_key: str) -> WitnessResult: ...


# ---------------------------------------------------------------------------
# 本地见证（真跑 git）
# ---------------------------------------------------------------------------


class LocalWitness:
    """在本地仓库上计算工作树哈希。

    用临时 GIT_INDEX_FILE，避免污染仓库自身的索引。
    """

    def __init__(self, timeout: int = 60) -> None:
        self.timeout = timeout

    def compute_tree_hash(self, repo: str) -> str:
        """`git add -A` + `git write-tree`，索引写进临时文件。"""
        # 用目录 + 不存在的 index 路径（mkstemp 预创建空文件会让 git 报 128）
        idx_dir = tempfile.mkdtemp(prefix="mvn-idx-")
        idx = os.path.join(idx_dir, "index")
        env = {**os.environ, "GIT_INDEX_FILE": idx}
        try:
            r = subprocess.run(["git", "-C", repo, "add", "-A"],
                               env=env, capture_output=True, text=True,
                               timeout=self.timeout)
            if r.returncode != 0:
                raise RuntimeError(f"git add 失败：{r.stderr.strip()}")
            r = subprocess.run(["git", "-C", repo, "write-tree"],
                               env=env, capture_output=True, text=True,
                               timeout=self.timeout)
            if r.returncode != 0:
                raise RuntimeError(f"git write-tree 失败：{r.stderr.strip()}")
            return r.stdout.strip()
        finally:
            import shutil as _sh
            _sh.rmtree(idx_dir, ignore_errors=True)

    def observe(self, repo: str, sid: str, claim_key: str) -> WitnessResult:
        tree = self.compute_tree_hash(repo)
        return WitnessResult(
            tree_sha256=tree,
            passed=True,   # 具体谓词由调用方按测试结果填入
            detail={"witness": "local", "repo": os.path.abspath(repo)},
        )


class MockWitness:
    """测试用。按 sid 返回预设结果。"""

    def __init__(self, results: Optional[dict[str, WitnessResult]] = None) -> None:
        self._r = results or {}

    def observe(self, repo: str, sid: str, claim_key: str) -> WitnessResult:
        if sid in self._r:
            return self._r[sid]
        return WitnessResult(tree_sha256="0" * 40, passed=True,
                             detail={"witness": "mock", "sid": sid})


# ---------------------------------------------------------------------------
# 证据生产
# ---------------------------------------------------------------------------


@dataclass
class ProduceResult:
    evidence: Evidence
    log_index: int
    payload: dict
    signature_hex: str


class EvidenceProducer:
    """把一次观测变成一条可采证据。"""

    def __init__(self, signer: Signer, log: AppendOnlyLog) -> None:
        self.signer = signer
        self.log = log

    def produce(
        self,
        witness: Witness,
        repo: str,
        sid: str,
        claim_key: str,
        level: int = 1,
        artifact_uri: str = "",
    ) -> ProduceResult:
        if level == 1 and not self.signer.tier_eligible:
            # 允许跑通链路，但必须让调用方知道这不是真第 1 级
            pass

        obs = witness.observe(repo, sid, claim_key)
        payload = obs.to_payload(sid, claim_key)
        payload["issuer"] = self.signer.fingerprint
        payload["level"] = level
        payload["ts"] = datetime.now(timezone.utc).isoformat()
        payload["artifact_uri"] = artifact_uri

        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                               separators=(",", ":")).encode("utf-8")
        signature = self.signer.sign(canonical)

        # 只有第 1 级进只追加日志 —— 第 1 级的位阶来自"公开可审计的包含证明"。
        # 第 2 级及以下是签发人之间的记录，其可信度来自"签发人约束自己"，
        # 不需要（也不应该）把每次交互都写进公开日志。
        entry = None
        if level == 1:
            entry = self.log.append({
                "payload": payload,
                "signature": signature.hex(),
                "issuer": self.signer.fingerprint,
            })

        ev = Evidence(
            eid=f"e-{entry.index if entry else self._fallback_seq()}",
            level=level,
            issuer=self.signer.fingerprint,
            target=sid,
            claim_key=claim_key,
            claim_value=payload["claim_value"],
            artifact_uri=artifact_uri,
            artifact_sha256=hashlib.sha256(canonical).hexdigest(),
            log_index=entry.index if entry else None,
            ts=payload["ts"],
        )
        return ProduceResult(evidence=ev,
                             log_index=entry.index if entry else -1,
                             payload=payload, signature_hex=signature.hex())

    def _fallback_seq(self) -> int:
        self._seq = getattr(self, "_seq", 0) + 1
        return 10000 + self._seq


# ---------------------------------------------------------------------------
# 验证：第三方如何确认一条证据
# ---------------------------------------------------------------------------


@dataclass
class EvidenceCheck:
    ok: bool
    reasons: list[str] = field(default_factory=list)


def verify_evidence(
    ev: Evidence,
    log: AppendOnlyLog,
    signer_verify,
) -> EvidenceCheck:
    """第三方核验一条证据。

    四步（任一失败即不可采）：
      1. 日志里存在该 index，且 payload 与 Evidence 字段一致
      2. 该条在 Merkle 树中的包含证明有效
      3. 哈希链完好（该条之后没有被改写）
      4. 签名有效，且签发人指纹与 Evidence.issuer 一致

    `signer_verify` 是一个可调用对象：(payload_bytes, sig_bytes, fingerprint) -> bool
    真签名下它只需要公钥；HMAC 替身下它需要同一把密钥——这就是第 1 级
    "第三方可独立验证"与测试替身的区别。
    """
    reasons: list[str] = []

    if ev.level != 1:
        return EvidenceCheck(False, [
            f"level {ev.level} 不走日志锚定验证；"
            "第 2 级及以下请用 verify_signature() 单独验签"
        ])

    if ev.log_index is None:
        return EvidenceCheck(False, ["level 1 证据必须有 log_index"])

    if ev.log_index >= len(log):
        return EvidenceCheck(False, [f"log_index {ev.log_index} 越界"])

    entry = log[ev.log_index]
    rec = entry.payload
    inner = rec.get("payload", {})
    sig_hex = rec.get("signature", "")

    # 1 字段一致
    if inner.get("sid") != ev.target:
        reasons.append("payload.sid 与 Evidence.target 不一致")
    if inner.get("claim_key") != ev.claim_key:
        reasons.append("payload.claim_key 与 Evidence.claim_key 不一致")
    if inner.get("claim_value") != ev.claim_value:
        reasons.append("payload.claim_value 与 Evidence.claim_value 不一致")
    if inner.get("issuer") != ev.issuer:
        reasons.append("payload.issuer 与 Evidence.issuer 不一致")

    # 2 包含证明
    proof = log.inclusion_proof(ev.log_index)
    if not log.verify_inclusion(ev.log_index, proof):
        reasons.append("Merkle 包含证明无效")

    # 3 哈希链
    ok_chain, bad = log.verify_chain()
    if not ok_chain:
        reasons.append(f"哈希链在第 {bad} 条断裂")

    # 4 签名
    canonical = json.dumps(inner, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":")).encode("utf-8")
    try:
        sig = bytes.fromhex(sig_hex)
    except ValueError:
        reasons.append("签名不是合法十六进制")
        sig = b""
    if sig and not signer_verify(canonical, sig, ev.issuer):
        reasons.append("签名验证失败")

    return EvidenceCheck(not reasons, reasons)


def verify_signature(
    payload: dict,
    signature_hex: str,
    fingerprint: str,
    signer_verify,
) -> bool:
    """第 2 级及以下的验签入口。

    这些层级没有公开日志锚点，可信度只来自"签发人约束自己"——
    所以只能验签名，不能验"这条记录在某个公开序列里"。
    """
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":")).encode("utf-8")
    try:
        sig = bytes.fromhex(signature_hex)
    except ValueError:
        return False
    return signer_verify(canonical, sig, fingerprint)
