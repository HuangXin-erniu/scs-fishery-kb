"""Snapshot the current corpus BM25 idf/avgdl for stable ranking under growth."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from scs_fkb.bm25 import BM25Index
from scs_fkb.index_v2 import load_chunks_v2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--out", default="v2/index/bm25_frozen.json")
    args = parser.parse_args(argv)
    root = Path(args.data_root)
    chunks = load_chunks_v2(root)
    index = BM25Index(chunks)
    idf = {
        token: math.log(1.0 + (index.doc_count - count + 0.5) / (count + 0.5))
        for token, count in index.df.items()
    }
    payload = {"doc_count": index.doc_count, "avgdl": index.avgdl, "idf": idf}
    target = root / args.out
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"frozen bm25: {len(idf)} tokens, avgdl {index.avgdl:.2f} -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
