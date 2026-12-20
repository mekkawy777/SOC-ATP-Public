# Bulk intake verification

The existing 20,000-record Microsoft GUIDE stress CSV was uploaded from the
browser as a single file. Chromium and the running local FastAPI service
observed 40 successful requests with 500 records each. Every request stayed
within 1 MiB. The combined queue contained exactly the 20,000 input keys.
The exported rows and risk scores matched the independently sorted API
responses in order. Next and previous page navigation, both risk-sort
directions and the 20,000-record Overview histogram passed.

A 501-record file with the same organization–incident pair in different
requests displayed a batch error and kept the previous complete queue.
During a back-to-back run the server returned HTTP 429. The upload recovered
after retrying the affected batch and exported all records. Quoted multiline
fields, escaped quotes, CRLF, BOM, multi-byte request limits and rejection
above 20,000 rows passed the CSV splitter checks.

The original CSV error, sorting, filter and pagination browser regression
passed. The Python suite passed 14 tests. Frontend lint, type checking and
the production webpack build passed. The local build used webpack because
Turbopack's CSS worker could not bind its port under the sandbox. SHA-256
comparisons preserved the champion and benchmark artifacts.

Run the bulk test against the running app with a 20,000-record evaluation CSV.

```sh
.venv/bin/python scripts/verify_bulk_intake.py "/path/to/05_Stress_Test_20000.csv"
```
