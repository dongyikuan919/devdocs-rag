"""Verify the checked-in Dify snapshot offline against its sources.json manifest."""

import hashlib
import json
import sys
from pathlib import Path

SNAPSHOT = Path(__file__).resolve().parents[1] / "data/knowledge/dify-cloud-zh"


def git_blob_sha(data):
    # The upstream Git object ID includes the type and length header.
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data, usedforsecurity=False).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(root):
    manifest = json.loads((root / "sources.json").read_text(encoding="utf-8"))
    documents = manifest["documents"]
    check(documents, "sources.json has no documents")
    base = f"https://github.com/{manifest['repository']}/blob/{manifest['commit']}/"
    expected = set()

    for entry in documents:
        doc_id = entry["id"]
        check(doc_id and Path(doc_id).name == doc_id, f"Invalid id: {doc_id}")
        for kind, folder, suffix in (
            ("document", "documents", ".md"),
            ("original", "originals", ".mdx"),
        ):
            path = Path(folder) / (doc_id + suffix)
            check(entry[kind + "_path"] == path.as_posix(), f"{path}: path mismatch")
            check(path not in expected, f"{path}: duplicate entry")
            expected.add(path)
            data = (root / path).read_bytes()
            check(len(data) == entry[kind + "_bytes"], f"{path}: byte count mismatch")
            digest = hashlib.sha256(data).hexdigest()
            check(digest == entry[kind + "_sha256"], f"{path}: SHA-256 mismatch")
            if kind == "original":
                check(
                    git_blob_sha(data) == entry["git_blob_sha"],
                    f"{path}: Git blob mismatch",
                )
            else:
                url = base + entry["source_path"]
                check(
                    url == entry["source_url"] and url in data.decode("utf-8"),
                    f"{path}: source URL mismatch",
                )

    for pattern in ("documents/**/*.md", "originals/**/*.mdx"):
        for path in root.glob(pattern):
            check(path.relative_to(root) in expected, f"{path}: unlisted file")

    license_info = manifest["license"]
    license_path = root / "LICENSE-CC-BY-4.0.txt"
    check(license_info["local_path"] == license_path.name, "License path mismatch")
    check(
        git_blob_sha(license_path.read_bytes()) == license_info["git_blob_sha"],
        "License Git blob mismatch",
    )
    return len(documents), manifest["commit"]


if __name__ == "__main__":
    try:
        count, commit = verify(SNAPSHOT)
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Snapshot verification failed: {error}")
    print(
        f"OK: {count} document pairs and license verified against sources.json ({commit})"
    )
