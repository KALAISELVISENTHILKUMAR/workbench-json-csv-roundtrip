# JSON to CSV Round-Trip Audit

**Standalone Windows, macOS, and Linux setup:** Python 3.11+. The server opens the app in your browser and runs on this computer only. Run `py -3 server.py` on Windows or `python3 server.py` on macOS/Linux. If the browser does not open, visit the localhost URL printed in the terminal. This repo includes the shared local UI, API, and opt-in history, so the combined workbench is not required.

Default address: http://127.0.0.1:8798/. Run `python verify.py` for this app and HTTP tests. This is an AI-assisted portfolio project; the linked Devpost award belongs to the original team. [Maintainer portfolio](https://github.com/KALAISELVISENTHILKUMAR).

Audit the export of real JSON records into CSV, with actionable differences by row and column.

Paste a JSON array of flat records, or upload a .json file. Optionally upload the CSV produced by the tool you are auditing.

Diffs match data rows by position, and canonical CSV cells encode scalar values as text. Null, absent fields, and empty strings become ambiguous. Reordering rows is flagged, not interpreted as a change to a particular identity. At most 1 MiB per upload, 1000 rows and 100 distinct columns.

Run tests with `python3 -m unittest discover -s projects/reverse-engineering/json-csv-roundtrip -v` from the workbench root, or use the workbench browser/API. Processing is local and read-only. Source inspiration: [Devpost](https://devpost.com/software/convertfs). Original implementation, not the winning submission.
