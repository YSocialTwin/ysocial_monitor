"""The data behind a report (built with ``full=True``) as one CSV text per chart or table."""
import csv
import io
import re
import unicodedata


def cell(value):
    """A spreadsheet must not take a name for a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t")):
        return "'" + value
    return "" if value is None else value


def table(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerows([[cell(v) for v in row] for row in rows])
    return out.getvalue()


def slug(text):
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", plain).strip("-").lower()[:50] or "data"


def chart(block):
    names, values = block.get("x_categories"), block.get("y_categories")
    spread = any("lo" in s for s in block["series"])
    head = ["series", block["x_label"] or "x", block["y_label"] or "value"]
    rows = [head + (["low", "high"] if spread else [])]

    def named(found, value):
        if found and value is not None and 0 <= int(value) < len(found):
            return found[int(value)]
        return value
    for series in block["series"]:
        for i, (x, y) in enumerate(zip(series["x"], series["y"])):
            row = [series["name"], named(names, x), named(values, y)]
            if spread:
                row += [series["lo"][i], series["hi"][i]] if "lo" in series else [None, None]
            rows.append(row)
    return rows


def rows_of(block):
    kind = block["type"]
    if kind == "chart":
        return chart(block)
    if kind == "bars":
        return [["label", "share_percent", "count"]] + [
            [i["label"], i["value"], i.get("count")] for i in block["items"]]
    if kind == "figures":
        return [["label", "value", "low", "high"]] + [
            [i["label"], *((i["raw"] + [None, None])[:3] if "raw" in i else [i["value"], None, None])]
            for i in block["items"]]
    if kind == "table":
        return [block["columns"], *block["rows"]]
    if kind == "matrix":
        return [["before"] + [f"after_{n}" for n in range(1, len(block["rows"][0]) + 1)]] + [
            [n, *row] for n, row in enumerate(block["rows"], 1)]
    return None


def files(report):
    """``name`` is a path inside the archive; ``section``, ``group`` and ``title`` say what it belongs to."""
    out = []
    for section in report["sections"]:
        for group in section["groups"]:
            heading, number = section["title"], 0
            for block in group["blocks"]:
                if block["type"] == "heading":
                    heading = block["title"]
                    continue
                rows = rows_of(block)
                if not rows:
                    continue
                number += 1
                title = block.get("title") or heading
                folder = section["key"] if group["key"] == "all" else f"{section['key']}/{slug(group['key'])}"
                out.append(dict(name=f"{folder}/{number:02d}-{slug(title)}.csv", section=section["key"],
                                group=group["key"], title=title, text=table(rows)))
    return out
