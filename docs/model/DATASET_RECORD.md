# Microsoft GUIDE dataset record

- Publisher and release: Microsoft Security Incident Prediction, version 2.
- Source: [Microsoft GUIDE on Kaggle](https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction).
- License: [Community Data License Agreement - Permissive - Version 2.0](https://cdla.dev/permissive-2-0/).
- Archive: 538,287,656 bytes. SHA-256 is
  `23ea64ee8f950c77142935064b3e515f3be1e17120bc229233d932ed4a079ed3`.
- Archive members: publisher train and test evidence tables and test queue rankings.
- Sampling: the standard experiment selected 8% of keys by stable hash. All rows
  associated with a selected organization–incident pair entered the sampling stage.
- Scale: 739,077 selected training-member evidence rows formed 56,662
  incident snapshots. The publisher test sample produced 24,259 snapshots.
- Label granularity: historical triage grades belong to incidents. Ambiguous
  or unavailable recognized grades are excluded from supervised snapshots.
- Intake construction: only rows sharing the first valid timestamp contribute
  to model features. The representative alert is selected deterministically.
- Identifiers: organization, incident and alert keys support grouping, display
  and review reconciliation. They are removed from the predictor matrix.
- Input fields: intake category, entity type, evidence role, evidence count,
  alert count, UTC hour and UTC weekday.
- Files: selected-field missingness, cardinality and duplicate counts appear in
  `artifacts/eda.json`. Partition sizes and dates appear in
  `artifacts/metrics.json` and `artifacts/official_test.json`.
- Distribution: the portable release contains derived inputs and the
  trained model. The original archive stays in local raw data storage.

These records are an anonymized historical benchmark. A deployment can have
different detector categories, base rates, business costs and analyst practices.
