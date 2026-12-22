"""Linux container adapter for the existing read-only FTS5 database."""

import re
import sqlite3
from contextlib import closing


def keywords(root, q, limit):
    path = (root / "关键词/textbooks.sqlite").as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(path, uri=True)) as db:
        words = []
        for w in re.findall(r"[一-龥]+|[a-z0-9]+", q.lower()):
            if w.isascii() or len(w) <= 2:
                words.append(w)
            else:
                for length in (4, 3, 2):
                    words.extend(w[i : i + length] for i in range(len(w) - length + 1))
        expr = " OR ".join('"' + w + '"' for w in list(dict.fromkeys(words))[:256])
        if not expr:
            return []
        return [
            r[0]
            for r in db.execute(
                "SELECT source_id FROM chunk_fts JOIN chunks ON chunks.id=chunk_fts.rowid WHERE chunk_fts MATCH ? ORDER BY rank LIMIT ?",
                (expr, limit),
            )
        ]
