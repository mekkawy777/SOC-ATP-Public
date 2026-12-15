# Developer checks

- Frontend production build and TypeScript compilation passed.
- `npm run lint` and `npm run typecheck` passed for the primary frontend.
- `PYTHONPATH=src:. .venv/bin/python -m pytest -q tests cloud/api` passed 14 tests.
- The three repository-local skill manifests were checked byte-for-byte
  against the supplied ZIP. The current session applied their instructions
  directly. From the project root, `codex debug prompt-input` listed all
  three manifests under Available skills, verifying repository discovery.
- The private GitHub main commit containing the migration and browser
  evidence is
  [10fecf3](https://github.com/mekkawy777/SOC-ATP/commit/10fecf30e55ec1ca821c7001552111b9da890f3c).
