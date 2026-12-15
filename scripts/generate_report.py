"""Generate the measured Phase 2 report as PDF and editable Word."""
import csv
import json
from pathlib import Path
from statistics import mean

from docx import Document
from docx.shared import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path("docs/submission")


def artifact(name):
    return json.loads(Path(f"artifacts/{name}.json").read_text())


def report_sections():
    m, e = artifact("metrics"), artifact("eda")
    r, a = artifact("robustness"), artifact("active_learning")
    external = artifact('official_test')
    g, errors = artifact("retraining_verification"), artifact("error_analysis")
    with Path("artifacts/global_shap.csv").open() as source:
        importance = list(csv.DictReader(source))
    base = m["baseline_test"]["classification"]
    champion = m["calibrated_test"]
    return [
        ("SOC-ATP", [
            "AI SOC Alert Triage and Prioritization",
            "CET433 Project 5 | Elsewedy University of Technology | Fall 2026",
            "Phase 2 technical report",
            "This prototype ranks incoming SOC incidents by calibrated True Positive probability and presents explanations for analyst review. It uses intake evidence and historical incident grades from Microsoft GUIDE.",
            f"The benchmark produced {e['incident_snapshots']:,} incident snapshots. In the chronological holdout, the calibrated Random Forest achieved {champion['classification']['macro avg']['f1-score']:.3f} macro F1, compared with {base['macro avg']['f1-score']:.3f} for the original Logistic Regression baseline.",
            "The project includes a review queue, a development-only feedback loop and a gated model registry. Missing intake categories materially reduced measured quality.",
        ], []),
        ("Customer and analyst workflow", [
            "Enterprise SOCs and managed security service providers receive alerts from multiple detection systems. Analysts group related evidence, determine incident disposition and escalate cases needing investigation. Limited review capacity makes ranking valuable when alerts arrive faster than the team can investigate.",
            "The analyst opens the ordered queue, reviews intake evidence and a probability explanation, and records a confirmed label and investigation status. SOC-ATP stores this decision independently of the predicted class. Operational review remains a human responsibility.",
            "True Positive indicates a genuine security incident. Benign Positive indicates a valid detection of benign activity. False Positive indicates an incorrect detection. GUIDE grades apply to an incident and may appear repeatedly across its evidence records.",
            "For triage, precision measures how many prioritized incidents are genuine. Recall measures how many genuine incidents the queue surfaces under a chosen capacity or policy. Macro F1 gives the three labels equal weight and supports model comparison across imbalanced classes.",
        ], []),
        ("GUIDE provenance and exploration", [
            "Source: Microsoft Security Incident Prediction, version 2, released under CDLA-Permissive-2.0. The archive includes publisher training and test evidence and official test queue rankings. This study samples the publisher training member and uses the publisher test member only for a separate frozen-model evaluation.",
            f"The archive contains {m['archive_bytes']:,} bytes. SHA-256 is {m['archive_sha256']}. The sampling rate was {m['incident_sampling_rate']:.0%} of composite incident hashes.",
            f"The selected evidence contains {e['selected_evidence_rows']:,} rows and {e['distinct_alert_keys']:,} distinct incident-alert keys before snapshot filtering. There were {e['selected_column_duplicate_rows']:,} duplicate rows on the selected columns. This count refers to the selected projection of the source schema.",
            "Label counts below refer to eligible incident snapshots. Incidents with conflicting recognized grades or no recognized grade are excluded. Missing-value and cardinality counts are recorded in artifacts/eda.json.",
        ], [["Incident grade", "Snapshots"]] + [[k, f"{v:,}"] for k, v in e["incident_class_counts"].items()]),
        ("Intake features and leakage controls", [
            "The prediction unit is an incident, keyed by organization and incident identifiers. A representative intake alert provides a reference in the queue. Its ranking inherits the incident prediction and the evaluation uses incident-level ground truth.",
            "The observation cutoff is the earliest recorded evidence timestamp. Intake counts use only rows at that timestamp. A deterministic sort chooses the representative category, entity type and evidence role when multiple rows share the cutoff. UTC hour and weekday are derived from the cutoff.",
            "Identifiers, incident grades, action fields, analyst verdicts and later evidence are excluded from the predictor matrix. The label is attached separately after feature construction. Identifiers remain available for grouping and feedback reconciliation.",
            "The partition logic sorts by UTC timestamp, groups all timestamp ties into the same partition and keeps the final temporal test outside training, candidate promotion and threshold fitting. The original training window also contains dedicated, later development pool and promotion-gate windows.",
        ], [["Partition", "Incidents", "Start UTC", "End UTC"]] +
            [[k.replace("_", " "), str(v["size"]), v["start"][:10], v["end"][:10]] for k, v in m["partitions"].items()]),
        ("Model training and evaluation", [
            "The original class-weighted Logistic Regression provides an interpretable reference. Tuned Logistic Regression tests the effect of regularization. Random Forest captures nonlinear intake interactions. LightGBM tests sequential tree boosting with bounded leaf counts and learning rates.",
            "Each estimator shares a scikit-learn pipeline with categorical imputation and one-hot encoding, numeric imputation and scaling. Grid search uses three forward folds in the core training partition. Model selection uses cross-validated macro F1.",
            "The winning Forest used 160 trees, balanced subsample weights, 24 maximum depth and eight samples per leaf. A separate calibration window fits sigmoid calibration. The later policy window selects the threshold, leaving the final temporal holdout untouched.",
            "The measured calibrated test confusion matrix in Benign Positive, False Positive and True Positive order was " + str(champion["confusion_matrix"]) + ". Rows are actual grades and columns are predictions.",
        ], [["Classifier", "Training CV macro F1"]] +
            [[k, f"{v['cv_macro_f1']:.3f}"] for k, v in m["comparison"].items()]),
        ("Held-out quality and queue ranking", [
            f"The holdout includes {m['partitions']['test']['size']:,} incidents. Baseline macro F1 was {base['macro avg']['f1-score']:.3f}. Calibrated model macro F1 was {champion['classification']['macro avg']['f1-score']:.3f}.",
            f"True Positive Brier loss changed from {m['uncalibrated_test']['tp_brier']:.3f} to {champion['tp_brier']:.3f} after calibration. Lower Brier loss means a smaller average squared probability error for this class.",
            f"Precision@100 was {champion['ranking']['100']['precision']:.1%} and Recall@100 was {champion['ranking']['100']['recall']:.2%}. The top 100 contains 72 genuine incidents. Capacity-limited precision should be interpreted alongside recall because the holdout contains many more positives than 100.",
            f"On the separate official test sample, macro F1 was {external['classification']['macro avg']['f1-score']:.3f} across {external['scored_snapshots']:,} incidents. Precision@100 was {external['ranking']['100']['precision']:.0%}. This does not alter the frozen model, calibration or threshold.",
            "The dashboard uses the calibrated True Positive probability multiplied by 100 for risk. Multiclass labels come from the highest class probability. Threshold priority and predicted class can differ because the review policy assigns greater cost to missing a genuine incident.",
        ], [["Grade", "Precision", "Recall", "F1"]] +
            [[k] + [f"{champion['classification'][k][x]:.3f}" for x in ("precision", "recall", "f1-score")]
             for k in champion["confusion_labels"]]),
        ("SHAP and robustness", [
            "Kernel SHAP explains the uncalibrated True Positive probability. The reference consists of 32 core training snapshots. The signed contribution describes how that feature changes the explained output relative to the reference distribution. Attribution does not establish cause.",
            f"The threshold produced {errors['false_priority']['count']:,} false priorities and {errors['missed_tp']['count']:,} missed True Positives. The strongest feature for the false-priority example was {errors['false_priority']['example']['uncalibrated_shap'][0]['Feature']}. The missed-TP example and signed reasons are preserved in artifacts/error_analysis.json.",
            "Robustness experiments separately remove or replace 30% of categorical values per field, with a fixed random seed. The scenarios score the same held-out incidents. Both shifts substantially reduce macro F1 and True Positive recall.",
            f"Across a fixed random sample of 64 holdout incidents, {importance[0]['feature']} and {importance[1]['feature']} had the largest mean absolute SHAP contributions, both approximately {float(importance[0]['mean_absolute_shap']):.3f}. These values summarize the sample only.",
            "Operational use would require tracking missingness, unfamiliar categories, queue sizes and analyst-confirmed labels over time. Monitoring should use a new evaluation period if the system is tuned in response.",
        ], [["Scenario", "Macro F1", "TP recall", "Precision@100"]] +
            [[k.replace("_", " "), f"{v['macro_f1']:.3f}", f"{v['tp_recall']:.3f}", f"{v['precision_at_100']:.2f}"] for k, v in r.items()]),
        ("Active learning and model registry", [
            "The dashboard ranks unlabeled development incidents by predictive entropy. An analyst decision is stored in a separate SQLite history. Candidate training only accepts completed labels linked to canonical pool features, excluding reviews on held-out or uploaded examples.",
            "The comparative experiment applies the same model, development pool, evaluation partition and label budget to random and entropy sampling. The oracle reveals historical GUIDE labels only for simulated acquired samples. The mean macro F1 across three seeds shows no consistent advantage for entropy.",
            f"A separate review-to-retraining verification used {g['approved_labels']} simulated reviews. Candidate macro F1 was {g['candidate']['macro_f1']:.4f} against incumbent {g['incumbent']['macro_f1']:.4f}. The registry correctly rejected promotion and retained the champion.",
            "Promotion requires greater development macro F1 and permits a True Positive recall decrease of at most one percentage point. Candidate artifacts are retained and an atomic active pointer enables manual rollback. A controlled test exercises successful promotion and rollback.",
        ], [["Labels", "Entropy macro F1", "Random macro F1"]] +
            [[str(n)] + [f"{mean(t['macro_f1'] for t in a['rounds'] if t['labels']==n and t['strategy']==s):.4f}" for s in ("entropy","random")]
             for n in sorted({t["labels"] for t in a["rounds"]})]),
        ("Business impact and deployment", [
            "The threshold uses an illustrative cost of one unit per review and 20 units per missed True Positive. These values express an operational preference and are not industry cost estimates.",
            f"At a {m['threshold']:.0%} threshold, the model flags {m['test_review_count']:,} of {m['partitions']['test']['size']:,} held-out incidents and leaves {m['test_tp_below_threshold']:,} genuine incidents below threshold. At five minutes per review, the deferred workload corresponds to {m['estimated_test_review_hours_saved']:.1f} hours compared with reviewing all incidents.",
            "The hours estimate assumes deferred incidents receive no immediate review and equals deferred count multiplied by the assumed handling time. At 2 or 10 minutes each, the estimate scales to 40% or 200% of the five-minute estimate. A real deployment must account for later review of deferred cases, escalation costs and changing prevalence.",
            "The primary macOS application uses Next.js and FastAPI with a separate local training worker. Both services bind to localhost. Run Start_SOC-ATP.command to open the dashboard and Stop_SOC-ATP.command to stop it. The Streamlit backup starts from Start_SOC-ATP_Streamlit.command. SQLite reviews and versioned artifacts persist across restarts. The core application runs offline after setup. Docker was not verified.",
        ], []),
        ("Limitations, conclusion and references", [
            "The experiment uses one sampled dataset release, one intake timestamp per incident and one temporal holdout. Later context may be essential for hard cases. New organizations, detector mixes and shifted labeling policy require external validation before operational adoption.",
            "The historical benchmark lacks suitable natural-language alert descriptions in the selected schema, so the fitted models use tabular features. Review hours are scenario estimates. Historical feedback replay models label acquisition and cannot substitute for a real analyst deployment. The free hosted Colab run executed seven cells in saved-artifact mode.",
            "SOC-ATP demonstrated a measured gain over the Logistic Regression baseline while keeping a visible record of ranking errors, input degradation and promotion decisions. Next steps include validation on independent organizations and fresh analyst feedback under documented review practices.",
            "Elsewedy University of Technology. CET433 Project Ideas, Fall 2026. Pages 1, 2, 7 and 11.",
            "Microsoft. Microsoft Security Incident Prediction, version 2. Kaggle. https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction",
            "Community Data License Agreement - Permissive, Version 2.0. https://cdla.dev/permissive-2-0/",
            "Freitas et al. AI-Driven Guided Response for Security Operations Centers with Microsoft Copilot for Security. https://arxiv.org/abs/2407.09017",
        ], []),
    ]


def main():
    doc = Document()
    header = doc.sections[0].header.paragraphs[0]
    header.alignment = 2
    header.add_run().add_picture("branding/logo-light.png", width=Inches(1.25))
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    styles = getSampleStyleSheet()
    styles["BodyText"].fontSize = 11
    styles["BodyText"].leading = 16
    story = []
    for index, (heading, paragraphs, table) in enumerate(report_sections()):
        if index:
            doc.add_page_break()
            story.append(PageBreak())
        doc.add_heading(heading, 0 if not index else 1)
        story.append(Paragraph(heading, styles["Title" if not index else "Heading1"]))
        for paragraph in paragraphs:
            doc.add_paragraph(paragraph)
            story += [Paragraph(paragraph, styles["BodyText"]), Spacer(1, 9)]
        if table:
            native = doc.add_table(rows=0, cols=len(table[0]), style="Light Shading Accent 1")
            for row in table:
                for cell, value in zip(native.add_row().cells, row):
                    cell.text = value
            exhibit = Table(table, repeatRows=1, hAlign="LEFT")
            exhibit.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163755")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#EAF1F6"), colors.white]),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(exhibit)
    figures = OUT / "figures"
    queue = figures / "dashboard_queue.png"
    investigation = figures / "dashboard_investigation.png"
    if queue.exists() and investigation.exists():
        doc.add_page_break()
        doc.add_heading("Appendix. Prototype verification", 1)
        story.extend([PageBreak(), Paragraph("Appendix. Prototype verification", styles["Heading1"])])
        for path, caption in (
            (queue, "Held-out GUIDE queue with a calibrated risk ranking."),
            (investigation, "Investigation of a new CSV record with its SHAP explanation."),
        ):
            doc.add_paragraph(caption)
            doc.add_picture(str(path), width=Inches(4.45))
            story.extend([Paragraph(caption, styles["BodyText"]), Image(str(path), width=320, height=213),
                          Spacer(1, 15)])
    charts = (
        (figures / "probability_evaluation.png",
         "The precision–recall curves use the temporal holdout. The reliability plot compares raw and calibrated True Positive probabilities."),
        (figures / "active_learning_curves.png",
         "The label acquisition experiment reports means across three seeds. Labels come from the historical development pool."),
    )
    if all(chart.exists() for chart, _ in charts):
        heading = "Appendix. Evaluation figures"
        doc.add_page_break()
        doc.add_heading(heading, 1)
        story.extend([PageBreak(), Paragraph(heading, styles["Heading1"])])
        for chart, caption in charts:
            doc.add_paragraph(caption)
            doc.add_picture(str(chart), width=Inches(6.25))
            story.extend([Paragraph(caption, styles["BodyText"]),
                          Image(str(chart), width=444, height=161), Spacer(1, 18)])
    doc.save(OUT / "Phase2_Final_Report.docx")

    def page_number(canvas, document):
        canvas.drawImage("branding/logo-light.png", 452, 745, width=86, height=21, mask="auto")
        canvas.setFont("Helvetica", 9)
        canvas.drawCentredString(306, 30, str(document.page))

    SimpleDocTemplate(str(OUT / "Phase2_Final_Report.pdf")).build(
        story, onFirstPage=page_number, onLaterPages=page_number
    )


if __name__ == "__main__":
    main()
