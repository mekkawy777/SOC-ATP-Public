# Dataset record · Microsoft GUIDE v2

The Microsoft Security Incident Prediction dataset contains anonymized evidence, alerts and incident triage grades. The publisher provides separate stratified training and test files and a queue-ranking member. The original archive is 538,287,656 bytes. Its SHA-256 is `23ea64ee8f950c77142935064b3e515f3be1e17120bc229233d932ed4a079ed3`. The public dataset listing and a range request to the v2 archive were checked on 20 December 2026. Microsoft publishes the data under CDLA-Permissive-2.0. Its text accompanies packaged derivatives. [Dataset and license](https://www.kaggle.com/datasets/microsoft/microsoft-security-incident-prediction) · [Agreement](https://cdla.dev/permissive-2-0/).

## Unit of observation

One incident per (OrgId, IncidentId). Remove duplicate projected evidence, parse UTC timestamps, exclude ambiguous or missing grades at the target stage, and restrict predictors to the earliest event time. The initial alert representative is chosen deterministically. Aggregate concurrent evidence and derive clock inputs. Do not incorporate later context. Publisher timestamps contain privacy perturbations. The source does not provide as-of snapshots or guarantee field assignment times. Source: [GUIDE Appendix A–C](https://arxiv.org/abs/2407.09017).

| Historical label | Meaning |
|---|---|
| TruePositive | Recorded genuine security threat |
| BenignPositive | Valid detection of legitimate activity |
| FalsePositive | Incorrect alert |

Historical judgment is a proxy for truth. Never infer demographic identity or try to reverse anonymization.

## Cohorts

The original 8% complete-key sample from GUIDE_Train yielded 739,077 evidence rows and 56,662 incident snapshots. It uses chronological base (25,781), unlabeled review pool (7,932), gate (5,950), calibration (4,249), policy (4,250) and holdout (8,500). The publisher test sample comprises 24,259 incidents with a separate key audit.

The new study uses disjoint complete-key hash bands and strict chronological windows. Fit 87,450, calibrate 13,715, policy 14,703, select 28,110, independent holdout 16,840. The joint comparison adds 9,944 fresh keys, excluded from all previous evaluated partitions, the Antigravity sample and publisher test. See [analysis protocol](../research/PROTOCOL.md), [merge protocol](../research/MERGE_PROTOCOL.md), and the cohorts and results JSON in the archive.

## Intake CSV schema · intake-v1

UTF-8, header, one record per incident. Required columns are case-sensitive.

| Name | Domain | Purpose |
|---|---|---|
| OrgId | Text, 1–120 characters | Anonymized organization join key |
| IncidentId | Text, 1–120 characters | Incident key within organization |
| AlertId | Text, 1–120 characters | Representative alert |
| Timestamp | ISO 8601 timestamp | First alert creation time; normalized to UTC |
| Category | Categorical text or missing | Prediction feature |
| EntityType | Categorical text or missing | Prediction feature |
| EvidenceRole | Categorical text or missing | Prediction feature |
| intake_evidence | Integer, 1–100000 | Count of projected distinct simultaneous evidence records |
| intake_alerts | Integer, 1 through intake_evidence | Count of distinct simultaneous alerts |
| utc_hour | Integer 0–23 | UTC timestamp hour |
| utc_weekday | Integer 0–6 | Monday=0, consistent with UTC timestamp |

The six separate research feature groups are documented in [Implementation merge](../research/IMPLEMENTATION_MERGE.md). Production uses the seven listed predictor fields. Extra CSV columns are ignored, and target columns are rejected. Unknown categories use the fitted encoder and missing values use the fitting-time imputer. The prepared live pool contains no grade. An isolated oracle cache and answer files are used solely for research evaluation and simulated acquisition. Only approved in-pool analyst labels enter the candidate worker.

API requests accept a maximum of 500 records and 1 MiB. Browser intake accepts 20,000 records and 5 MiB, splitting and sorting the combined scores. Streamlit accepts 10,000 rows. 

