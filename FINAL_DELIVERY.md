# SOC-ATP delivery

**AI SOC Alert Triage and Prioritization** is CET433 Project 5.

The primary native application runs Next.js, FastAPI and a protected
candidate-training worker on localhost. Start with `Start_SOC-ATP.command`
and stop with `Stop_SOC-ATP.command`. First use installs Python and Node
dependencies from the existing Python 3.12 and Node runtimes when needed.
`Start_SOC-ATP_Streamlit.command` opens the offline backup.

The migrated project preserved the trained champion, datasets, feedback
stores and previous measurements. Browser QA scored the fictional intake
with the actual model, opened and explained an incident, and tested theme,
navigation, search, sorting and export. The browser ran with non-local
requests blocked. Screenshots and evidence are in `docs/qa/`.

| Preserved benchmark | Result |
|---|---:|
| Held-out incidents | 8,500 |
| Calibrated Random Forest macro F1 | 0.626 |
| Original Logistic Regression macro F1 | 0.577 |
| Precision@100 | 72% |
| Recall@100 | 4.34% |

Phase 1 and Phase 2 materials, contribution templates and rubric notes are
in `docs/submission/`. The [Colab notebook](https://colab.research.google.com/drive/1O0ZHZtPnovqPBPlbjvTTr6G4xvXBt4Mv)
ran all seven code cells on a free CPU runtime in saved-artifact mode. The
[private GitHub repository](https://github.com/mekkawy777/SOC-ATP) was
renamed in place without replacing its history. The migrated
intake and analyst controls passed their browser audits. No external application hosting is required.

Fresh extraction passed dependency installation, production build, primary
readiness, duplicate start, and shutdown. The Streamlit backup also passed
its startup health and stop checks. The original project is running locally.

The intake control audit passed keyboard navigation, empty and malformed
CSV rejection, missing-column and oversized-file rejection, valid-upload
recovery, rank and risk agreement with the API, both pagination directions,
and grade and minimum-risk filtering.

The isolated analyst browser audit passed authentication, protected review,
active learning, worker completion, promotion, rollback and persistence
after a full launcher restart. The original instance's review records and
champion were outside the test. The original instance was restored on
localhost after verification.

The branded proposal and report remain one and twelve pages. Both editable
documents and both slide decks rendered successfully. The decks retained
speaker notes. Fourteen tests passed. The partition audit covered 56,662
incident keys, six cohorts and three chronological folds. The installed
notebooks ran nineteen code cells locally in artifact-reuse mode.

The private GitHub repository contains the migration and local-browser QA
evidence. Frontend lint and type checks passed. The three installed skill
manifests match the supplied archive.

Repository skill discovery was verified with `codex debug prompt-input`
from the project root. It listed all three SOC-ATP skills in its available
skills catalog. GitHub Actions passed for the migration commit. The newer
SOC-ATP workflow adds frontend lint and type checking.

The updated [SOC-ATP GitHub Actions run](https://github.com/mekkawy777/SOC-ATP/actions/runs/49476548034)
completed successfully with the frontend lint and type checks enabled.
The live Safari dashboard was left open and showed API readiness.
Colab confirmed all seven execution counters and saved the outputs. The hosted runtime used Python 3.13.18 for artifact evaluation. Full training reproduction uses Python 3.12.

## Cinematic browser release

The new Overview displays actual session classifications and risk, ranked activity, active registry model and frozen historical benchmarks. All five pages share the updated SOC-ATP identity and both themes. The command palette supports Cmd/Ctrl+K and keyboard navigation. The layout was exercised across widths 390, 768, 1024, 1280 and 1440 in both themes. See [browser QA](docs/qa/cinematic/review.md).

Docker is an optional future deployment method. Docker was not verified for this release.

## Large CSV intake

The local browser dashboard accepts a single CSV with up to 20,000 incidents
and 5 MiB. It scores the upload through the current API in requests of at most
500 incidents and 1 MiB and produces one globally ranked queue. Pagination,
filters, charts and export use the combined results. See
[bulk intake verification](docs/qa/bulk-intake.md).
