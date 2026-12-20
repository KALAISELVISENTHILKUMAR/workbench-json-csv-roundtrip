import argparse
import csv
import io
import json

def compare(rows: list[dict]) -> dict:
    if len(rows) > 1000:
        raise ValueError("at most 1000 rows")
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("each row must be an object")
    if any(not isinstance(key, str) or not key or not key.strip()
           for row in rows for key in row):
        raise ValueError("field names must be nonblank strings")
    columns = list(dict.fromkeys(key for row in rows for key in row))
    if len(columns) > 100:
        raise ValueError("at most 100 fields")
    if not columns and rows:
        raise ValueError("rows with no fields have no CSV representation")
    for row in rows:
        if any(type(v) not in (str, int, float, bool, type(None)) for v in row.values()):
            raise ValueError("nested JSON requires a separate encoding")
        if any(isinstance(v, str) and len(v) > 4096 for v in row.values()):
            raise ValueError("each text field must be 4096 characters or fewer")
    stream = io.StringIO(newline="")
    if columns:
        writer = csv.DictWriter(stream, columns, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)
    text = stream.getvalue()
    decoded = list(csv.DictReader(io.StringIO(text, newline="")))
    losses = []
    for index, (before, after) in enumerate(zip(rows, decoded), 1):
        for field in columns:
            if field not in before:
                losses.append(dict(row=index, field=field, original="missing", csv=after[field]))
            elif type(before[field]) is not str:
                losses.append(dict(row=index, field=field, original=type(before[field]).__name__,
                                   csv=after[field]))
            elif before[field] != after[field]:
                losses.append(dict(row=index, field=field, original="changed text", csv=after[field]))
    return dict(csv=text, readback=decoded, losses=losses)


import base64
import binascii


def file_bytes(files, index, limit):
    try:
        encoded = files[index]["base64"]
    except (KeyError, IndexError, TypeError):
        raise ValueError("A file upload with base64 content is required.") from None
    if not isinstance(encoded, str) or len(encoded) > 4 * ((limit + 2) // 3):
        raise ValueError("File exceeds the supported size or encoding.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid file encoding.") from None
    if len(data) > limit:
        raise ValueError("File exceeds the supported size.")
    return data


INFO = {
    "title": "JSON to CSV Round-Trip Audit",
    "description": "Audit the export of real JSON records into CSV, with actionable differences by row and column.",
    "input_help": "Paste a JSON array of flat records, or upload a .json file. Optionally upload the CSV produced by the tool you are auditing.",
    "source": "https://devpost.com/software/convertfs"
}

LIMIT = 1_048_576


def checked_json(raw):
    def pair_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("JSON contains a duplicate field name.")
            result[key] = value
        return result

    def reject_constant(_value):
        raise ValueError("JSON numbers must be finite.")

    try:
        rows = json.loads(raw, object_pairs_hook=pair_object, parse_constant=reject_constant)
    except (json.JSONDecodeError, UnicodeError, RecursionError):
        raise ValueError("Expected a valid UTF-8 JSON array of flat objects.") from None
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array of flat objects.")
    return rows


def run(payload):
    import math

    files, raw = payload.get("files", []), payload.get("text", "")
    if not isinstance(files, list) or len(files) > 2 or not isinstance(raw, str):
        raise ValueError("Provide JSON and optionally one CSV file.")
    if len(raw) > LIMIT:
        raise ValueError("JSON text exceeds the input limit.")
    indexed = {}
    for index, item in enumerate(files):
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise ValueError("Invalid upload metadata.")
        suffix = item["name"].rsplit(".", 1)[-1].lower()
        if suffix not in ("json", "csv") or suffix in indexed:
            raise ValueError("Upload at most one .json file and one .csv file.")
        indexed[suffix] = index
    if "json" in indexed:
        if raw.strip():
            raise ValueError("Use JSON text or a JSON file, not both.")
        raw = file_bytes(files, indexed["json"], LIMIT)
    elif not raw.strip():
        raise ValueError("Paste JSON or upload its source .json file.")
    rows = checked_json(raw)
    if any(type(v) is float and not math.isfinite(v) for row in rows if isinstance(row, dict) for v in row.values()):
        raise ValueError("JSON numbers must be finite.")
    result = compare(rows)
    losses = result["losses"]
    findings = [{"kind": "type_loss", "row": x["row"], "column": x["field"],
                 "detail": f"{x['original']} becomes text or an empty cell; preserve a schema or export JSON."}
                for x in losses]
    expected = result["readback"]
    fields = list(dict.fromkeys(key for row in rows for key in row))
    if "csv" in indexed:
        try:
            submitted = file_bytes(files, indexed["csv"], LIMIT).decode("utf-8-sig")
            reader = csv.reader(io.StringIO(submitted, newline=""), strict=True)
            header = next(reader, [])
            if len(header) > 100 or len(set(header)) != len(header) or any(not x.strip() for x in header):
                raise ValueError("CSV header must contain at most 100 distinct nonblank names.")
            actual = []
            for row_no, cells in enumerate(reader, 1):
                if row_no > 1000:
                    raise ValueError("CSV may have at most 1000 data rows.")
                if len(cells) != len(header):
                    findings.append(dict(kind="row_width", row=row_no, detail="Cell count does not match header."))
                actual.append(dict(zip(header, cells)))
        except (UnicodeError, csv.Error):
            raise ValueError("Expected a well-formed UTF-8 comma-separated file.") from None
        if len(actual) != len(expected):
            findings.append(dict(kind="row_count", detail=f"Expected {len(expected)} data rows; found {len(actual)}."))
        for key in fields:
            if key not in header:
                findings.append(dict(kind="missing_column", column=key, detail="Column exists in the JSON source."))
        for key in header:
            if key not in fields:
                findings.append(dict(kind="unexpected_column", column=key, detail="Column does not exist in the JSON source."))
        for row_no, (expected_row, actual_row) in enumerate(zip(expected, actual), 1):
            for key in fields:
                if key in header and expected_row[key] != actual_row.get(key):
                    findings.append(dict(kind="cell_mismatch", row=row_no, column=key,
                                         detail="Cell differs from the canonical export. Check for edits or altered row ordering."))
    return dict(row_count=len(rows), columns=fields, compared_uploaded_csv="csv" in indexed,
                finding_count=len(findings), findings=findings[:500],
                findings_omitted=max(0, len(findings) - 500))
