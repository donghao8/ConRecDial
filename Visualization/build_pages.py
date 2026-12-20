"""Build the standalone GitHub Pages site from the public replay distribution."""

import argparse
from pathlib import Path

from server import Explorer, STATIC, encode

# Copy only assets intended for the browser, never the whole checkout.
ASSETS = (
    "app.js", "art.js", "cinema.svg", "data.js", "flow.js", "icons.js", "index.html",
    "lab.css", "locale.js", "mark.svg", "memory.js", "process.css", "process.js",
    "release.css", "responsive.css", "session.js", "style.css", "views.js",
)
EXAMPLES = ("v26_04839", "v26_13536", "v26_00058")
GROUP_SIZE = 100


def table(rows):
    """Store field names once for the common index and movie cards."""
    fields = list(rows[0])
    if any(row.keys() != rows[0].keys() for row in rows):
        raise ValueError("Inconsistent table columns.")
    return {"fields": fields, "rows": [[row[field] for field in fields] for row in rows]}


def build(output):
    if output.exists() and any(output.iterdir()):
        raise ValueError("Choose a new or empty directory for the site.")
    library = Explorer()
    cases = library.list_cases()
    if [row["id"] for row in cases] != [f"v26_{n:05d}" for n in range(1, len(cases) + 1)]:
        raise ValueError("Unexpected record order.")
    data = output / "data"
    data.mkdir(parents=True)
    for name in ASSETS:
        path = STATIC / name
        if path.is_symlink():
            raise ValueError("Unexpected asset link.")
        body = path.read_bytes()
        if name == "index.html":
            tag = b'<html lang="en">'
            if body.count(tag) != 1:
                raise ValueError("Missing language marker in index.html.")
            body = body.replace(tag, b'<html lang="en" data-replay="static">')
        (output / name).write_bytes(body)
    # The paper examples can open without the shared card download.
    index = {
        "size": GROUP_SIZE,
        "cases": table(cases),
        "examples": {key: library.detail(key) for key in EXAMPLES},
    }
    (data / "library.json").write_bytes(encode(index))
    (data / "movies.json").write_bytes(encode(table(library.movie_cards())))
    for start in range(0, len(cases), GROUP_SIZE):
        group = {}
        for row in cases[start:start + GROUP_SIZE]:
            key = row["id"]
            if key not in EXAMPLES:
                group[key] = library.detail(key, compact=True)
        (data / f"cases-{start // GROUP_SIZE}.json").write_bytes(encode(group))
    print(f"Built {len(cases):,} records in {output}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New or empty destination directory")
    build(parser.parse_args().output)
