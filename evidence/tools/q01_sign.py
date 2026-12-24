"""Q-01 的 L2 双签（判定模型 §3.1 第 3 条的实现）。

问题：L2 的"双方签名"若只是文档里两个字符串，lint 只能查"非空"，查不了"签的是不是这份文件"。
机制：把 SOW（或 L1 报告）规范化后取 sha256，双方对该摘要做 Ed25519 签名；
验签时重算摘要并分别验证两把公钥——文档改一个字，摘要就变，签名即失效。

与代码回路的 freeze_record 同构：{doc_hash, signatures{A,B}, signing_payload}，
区别只在于对象是 SOW/报告而非测试规范。

用法：
  python q01_sign.py sign   <doc.json> <record.json>
  python q01_sign.py verify <doc.json> <record.json>
"""

from __future__ import annotations

import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mvn.crypto import Ed25519Signer, verify_with_public_key  # noqa: E402


def canon(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode()


def doc_hash(obj) -> str:
    return hashlib.sha256(canon(obj)).hexdigest()


def sign(doc: dict, record_path: str) -> dict:
    h = doc_hash(doc)
    payload = canon({"doc_hash": h, "action": "q01_l2_freeze"})
    a, b = Ed25519Signer.generate(), Ed25519Signer.generate()
    rec = {
        "record_schema": "q01-dual-sign/0.1",
        "doc_hash": h,
        "signatures": {
            "principal": {"role": "P（委托人）", "public_key": a.public_bytes.hex(),
                          "signature": a.sign(payload).hex()},
            "vendor": {"role": "实施方", "public_key": b.public_bytes.hex(),
                       "signature": b.sign(payload).hex()},
        },
        "signing_payload": {"doc_hash": h, "action": "q01_l2_freeze"},
        "note": "真实交付中两把私钥分属 P 与实施方；此处为链路演示，公钥可独立复算",
    }
    json.dump(rec, open(record_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return {"doc_hash": h, "record": record_path}


def verify(doc: dict, record_path: str) -> dict:
    rec = json.load(open(record_path, encoding="utf-8"))
    h = doc_hash(doc)
    payload = canon(rec["signing_payload"])
    out = {"doc_hash_match": rec["doc_hash"] == h, "signatures": {}}
    for who, s in rec["signatures"].items():
        ok = verify_with_public_key(payload, bytes.fromhex(s["signature"]),
                                    bytes.fromhex(s["public_key"]))
        out["signatures"][who] = ok
    out["ok"] = out["doc_hash_match"] and all(out["signatures"].values())
    if not out["doc_hash_match"]:
        out["why"] = "文档已被修改：重算摘要与签名记录不一致"
    return out


def main() -> None:
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    cmd, docp, recp = sys.argv[1], sys.argv[2], sys.argv[3]
    doc = json.load(open(docp, encoding="utf-8"))
    if cmd == "sign":
        print(json.dumps(sign(doc, recp), ensure_ascii=False, indent=1))
    elif cmd == "verify":
        print(json.dumps(verify(doc, recp), ensure_ascii=False, indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
