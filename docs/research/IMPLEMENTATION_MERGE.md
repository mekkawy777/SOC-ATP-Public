# Implementation merge and feature audit

The production application is the existing Codex Next.js, FastAPI and Streamlit project with local SQLite, protected review, training worker, registry, promotion and rollback. Both original projects were backed up before this merge. Antigravity's original ZIP provided missing recovered source, model, partitions and documentation. Its historical saved forest was executed with scikit-learn 1.8.0, matching its recorded version. Its historical 8,514-incident macro F1 reproduced at 0.698084. Codex uses scikit-learn 1.6.1.

## Feature decisions

| Feature | Evidence at intended first-alert observation | Final decision |
|---|---|---|
| Category, EntityType | Alert category and entity type from first timestamp | Deployed |
| EvidenceRole | GUIDE describes evidence role in investigation. Timing is uncertain in live sources. | Preserve original benchmark; require source verification before real operational use |
| intake_evidence, intake_alerts | Deduplicated projected evidence rows available at first timestamp | Deployed. Count nearly constant |
| UTC hour, weekday | Derived from original event time. GUIDE perturbs timestamps. | Deployed; ablation suggests further study |
| DetectorId, AlertTitle | Detector ID and alert title are alert attributes. Codes must have a stable namespace. | Research only; useful in paired ablation |
| MitreTechniques, mitre_count, has_mitre | Technique metadata associated with alert; assignment timing depends on detector | Research only. Antigravity unions techniques at intake; Codex uses representative metadata and count |
| intake_entity_types, entity_types, role_count, ip_present | Concurrent evidence aggregates | Research only; require complete intake evidence |
| user_present, impacted_user, machine_present, impacted_machine, OSFamily | Avoid direct personal identifiers. Derive from concurrent entity metadata. | Research only; require timing and missingness checks |
| SuspicionLevel | Publisher describes level of suspicion without assignment time or origin | Excluded from production and Codex enriched fitting |
| AccountSid, AccountName, DeviceId, tenant/incident/alert keys | Identity and grouping information | Keys used for joining only; identity fields only aggregated for profiling |
| IncidentGrade, ActionGrouped, ActionGranular, LastVerdict, queue ranking | Labels or downstream disposition | Excluded from predictors |

Antigravity selects a mode per categorical column, unlike Codex's lexicographic representative alert. Its cleaning routine removes rows without valid grades **before** determining intake, and it resolves conflicting grades by mode. These choices can condition predictors on future label availability or create mismatches at inference. Its first-timestamp test does not establish source-level feature availability. The merged evaluation determines the first timestamp from all projected evidence and uses recognized, unambiguous labels only for evaluation. Both models score the identical selected incidents with their respective feature representations.

## Comparable evidence

The cross-implementation protocol was saved before scoring. The 9,944-record cohort uses previously unused keys from GUIDE_Train, excludes all Codex and Antigravity sampled keys and publisher test keys, and begins after both original policy windows. The exact Antigravity forest and its masked-SuspicionLevel diagnostic ran in an isolated matching dependency environment. The research results and scripts are documented in the [protocol](MERGE_PROTOCOL.md). Aggregate results appear in the Model performance page. Code for rebuilding the common cohort and evaluating the supplied original archive is included. The common score file contains no identifiers.

The Antigravity implementation contributed the alternative mode aggregation and distinct technique-count audit, a missing-SuspicionLevel sensitivity check, a directly comparable saved model, explicit column provenance, and the shared comparison dashboard. The merged report consolidates its operational matrix, cost, robustness, and academic topics with the more extensive Codex independent study. The original deployed seven-feature contract is versioned as intake-v1. Required CSV fields, JSON schema, explanation background, feedback pool, registry checks and worker use the same seven predictors. Existing files and candidate history retain compatibility. Research bundles use additional metadata and are isolated from the live registry. A future model promotion requires source-level intake validation and a prospectively evaluated compatible schema and review pool.

Source: [GUIDE paper, Appendix A–C and Table 4](https://arxiv.org/abs/2407.09017).
