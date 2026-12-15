# SOC-ATP architecture

## System and data flow

```mermaid
flowchart LR
  A[Microsoft GUIDE CSV archive] --> B[Hash sample incident groups]
  B --> C[First-timestamp intake snapshots]
  C --> D[Partition by intake time]
  D --> E[Benchmark fitting and calibration]
  E --> F[Trusted local model artifact]
  F --> G[Next.js dashboard via local FastAPI]
  H[Intake CSV] --> G
  G --> I[SQLite review history]
```

## Training and independent evaluation

```mermaid
flowchart LR
  A[Core training] --> B[Chronological folds and pipeline fits]
  B --> C[Select highest CV macro F1]
  C --> D[Calibrate on later validation window]
  D --> E[Fit cost threshold on separate validation window]
  E --> F[Evaluate once on final temporal holdout]
```

## Inference and explanation

```mermaid
flowchart LR
  A[Incident snapshot] --> B[Allowlisted features]
  B --> C[Champion pipeline]
  C --> D[Calibration]
  D --> E[Rank by TP probability]
  C --> F[SHAP for pre-calibration TP output]
  E --> G[Analyst decision]
  F --> G
```

## Feedback and promotion

```mermaid
flowchart LR
  A[Unlabeled development pool] --> B[Rank predictive entropy]
  B --> C[Analyst confirms label]
  C --> D[Development review SQLite]
  D --> E[Join approved labels to canonical pool inputs]
  E --> F[Train candidate and recalibrate]
  F --> G[Independent development gate]
  G --> H[Persist candidate and metrics]
  H --> I[Eligible candidate manually promoted]
  I --> J[Atomic version pointer]
  J --> K[Rollback to previous version]
```

## Review database

```mermaid
erDiagram
  REVIEWS {
    integer id PK
    text organization
    text incident
    text label
    text analyst
    text note
    text status
    text model_version
    text features
    text reviewed_at
  }
```

The same record schema is used in separate databases for regular reviews and
development pool reviews. Candidate training extracts inputs from the canonical
development pool and approved labels from the development review database.
