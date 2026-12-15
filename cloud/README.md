# SOC-ATP web and API components

This directory retains the implementation of the local Next.js dashboard
and its FastAPI service. The package paths are preserved for compatibility.

Run the project-wide SOC-ATP macOS launcher. See
[local deployment](../docs/deployment/macOS.md) for setup, runtime and backup
instructions. Local SQLite remains the primary persistence mechanism.
The API also retains the optional PostgreSQL review adapter for compatible
private setups. The default launcher does not open a public listener.

Use the OpenAPI document at http://127.0.0.1:8000/docs while running locally.
