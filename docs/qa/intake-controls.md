# Intake browser verification

| Control | Expected | Observed |
|---|---|---|
| Keyboard navigation | Enter opens Alert triage | PASS |
| CSV upload errors | Reject empty, missing-column, malformed, and oversized files | PASS |
| CSV recovery | Score a valid upload after errors and clear the error state | PASS, 15 results |
| Display and API agreement | First ranked incident and rounded risk agree | PASS |
| Next and previous | Page through 10 then five incident rows | PASS |
| Grade filter | Display the same matching count as the API output | PASS |
| Minimum risk | Show empty state at 100 and restore rows at zero | PASS |
