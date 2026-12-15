---
name: soc-atp-functional-qa
description: Verify real SOC-ATP functionality through browser interactions, API responses, persistence, offline execution and regression tests. Use before marking any feature complete.
---
# Functional QA
Inspect AGENTS.md and existing architecture. Start actual local production services with the documented launcher. Use Playwright or available browser automation, real trained artifacts and permitted test records. Never substitute mocks for real inference or persistence evidence.

For every visible control and workflow, record expected behavior, steps, actual result, evidence path and PASS/FAIL/BLOCKED. Inspect browser console, network responses and relevant backend logs. Fix reproducible defects and rerun affected and regression tests. A build alone is not acceptance.

## Required workflows
- Startup, readiness, duplicate launch, safe shutdown and fresh extraction.
- Navigation, search, theme, onboarding, settings, keyboard controls.
- CSV upload including malformed, missing-column, empty and oversized inputs; real scoring, ranking, filtering, sorting, pagination and export; compare displayed values to API and local champion.
- Incident details and real SHAP contributions; error recovery.
- Authentication, unauthorized requests, feedback persistence across restarts.
- Isolated candidate training, invalid pool rejection, duplicate jobs, promotion gates, valid promotion and rollback; restore original champion and avoid held-out leakage. Never modify real user records during tests.
- Offline runtime with external network blocked; local fonts/assets; no external application hosting; localhost-only services.
- Python tests, API tests, frontend build, type checks, lint and browser tests. Preserve existing tests.

Save evidence under docs/qa/ with sanitized screenshots, commands, results and a feature matrix. Report untested or blocked features explicitly. Do not declare success without observed evidence.
