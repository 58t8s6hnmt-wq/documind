"""准备评测语料：建一个独立知识库，把 corpus 下的文档全部上传并等待入库完成。

用法（在 backend 目录下）：
    python scripts/prepare_eval_corpus.py
"""

import sys
import time
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
CORPUS_DIR = BACKEND_DIR.parent / "docs" / "eval" / "corpus"
SAMPLES_DIR = BACKEND_DIR.parent / "samples"
BASE = "http://127.0.0.1:8000/api/v1"
KB_NAME = "评测语料"

FILES = [
    "net_notes.md",
    "db_textbook.pdf",
    "os_notes.md",
    "se_notes.md",
    "http_notes.md",
]


def main() -> int:
    client = httpx.Client(timeout=60)

    resp = client.post(
        f"{BASE}/auth/login", data={"username": "demo", "password": "Demo123456"}
    )
    resp.raise_for_status()
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    existing = client.get(f"{BASE}/knowledge-bases", headers=headers).json()["items"]
    kb = next((item for item in existing if item["name"] == KB_NAME), None)
    if kb is None:
        kb = client.post(
            f"{BASE}/knowledge-bases", headers=headers, json={"name": KB_NAME}
        ).json()
        print(f"新建知识库 id={kb['id']}")
    else:
        print(f"复用知识库 id={kb['id']}")
    kb_id = kb["id"]

    for name in FILES:
        # 语料优先从仓库内的 corpus 取，PDF 这类没提交的文件退回 samples
        path = CORPUS_DIR / name
        if not path.exists():
            path = SAMPLES_DIR / name
        if not path.exists():
            print(f"跳过（文件不存在）：{name}")
            continue
        with path.open("rb") as handle:
            resp = client.post(
                f"{BASE}/knowledge-bases/{kb_id}/documents",
                headers=headers,
                files={"file": (name, handle)},
            )
        if resp.status_code == 201:
            print(f"上传成功：{name}")
        else:
            print(f"上传失败：{name} -> {resp.status_code} {resp.text[:120]}")

    deadline = time.time() + 300
    while time.time() < deadline:
        docs = client.get(
            f"{BASE}/knowledge-bases/{kb_id}/documents", headers=headers
        ).json()["items"]
        statuses = {doc["status"] for doc in docs}
        print(f"状态：{statuses} 共 {len(docs)} 份")
        if statuses <= {"indexed"}:
            total = sum(doc["chunk_count"] for doc in docs)
            print(f"全部入库完成，共 {total} 块")
            print(f"EVAL_KB_ID={kb_id}")
            return 0
        if "failed" in statuses:
            for doc in docs:
                if doc["status"] == "failed":
                    print(f"失败：{doc['filename']} -> {doc['error_message']}")
            return 1
        time.sleep(3)

    print("等待超时")
    return 1


if __name__ == "__main__":
    sys.exit(main())
