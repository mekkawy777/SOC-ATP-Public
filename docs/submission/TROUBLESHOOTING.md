# Troubleshooting

- **Model missing.** Run the benchmark from the project root and check that
  `models/champion.joblib` and `artifacts/demo.csv` are present.
- **Import failure.** Activate the project environment or run its Python
  executable and set `PYTHONPATH=src` from the project root.
- **LightGBM fails to import on macOS.** Verify that the system OpenMP runtime
  is installed and accessible to the process.
- **CSV rejected.** Use `artifacts/demo.csv` as the schema reference. Check
  the composite key, UTC fields, evidence counts and file size.
- **Candidate cannot be promoted.** Review its independent gate scores and
  check that its recorded parent still matches the active model.
- **Docker command unavailable.** Start a Docker daemon with Compose support
  or use the verified local Streamlit entry point.
