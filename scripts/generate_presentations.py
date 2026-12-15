"""Build the requested editable Phase 1 and Phase 2 defense decks."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

OUT = Path("docs/submission")


def color(hex_value):
    return RGBColor.from_string(hex_value)


def text(slide, x, y, width, height, value, size, tint, bold=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = value
    run.font.name = "Aptos"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color(tint)
    return box


def rectangle(slide, x, y, width, height, tint):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                                   Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(tint)
    shape.line.fill.background()
    return shape


def deck(phase, slides):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    for index, (title, headline, details, seconds, notes) in enumerate(slides):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color("0B1421")
        slide.shapes.add_picture("branding/icon.png", Inches(12.0), Inches(.45), width=Inches(.62))
        rectangle(slide, .64, .77, .55, .06, "47E2BF")
        text(slide, .62, 1.05, 12, 1.4, title, 38 if index else 56, "F1F7FC", True)
        text(slide, .65, 2.48, 11.7, 1.45, headline, 27, "47E2BF", True)
        for i, detail in enumerate(details):
            y = 3.95 + i * .67
            rectangle(slide, .72, y+.15, .08, .08, "47E2BF")
            text(slide, .93, y, 6.28 if title == "Live dashboard walkthrough" else 11.62,
                 .60, detail, 16 if title == "Live dashboard walkthrough" else 18, "C8D9E8")
        screenshot = OUT / "figures/dashboard_queue.png"
        if title == "Live dashboard walkthrough" and screenshot.exists():
            slide.shapes.add_picture(str(screenshot), Inches(7.28), Inches(2.1), width=Inches(5.1))
        rectangle(slide, .73, 6.86, 11.85, .015, "304253")
        text(slide, .67, 6.97, 11.1, .34, f"CET433   /   SOC-ATP   /   PHASE {phase}", 11, "A5BED3")
        text(slide, 12.03, 6.97, .6, .34, f"{index+1:02d}", 11, "A5BED3")
        slide.notes_slide.notes_text_frame.text = f"{seconds} seconds\n\n{notes}"
    prs.save(OUT / f"Phase{phase}_Presentation.pptx")


def main():
    metrics = json.loads(Path("artifacts/metrics.json").read_text())
    eda = json.loads(Path("artifacts/eda.json").read_text())
    base = metrics["baseline_test"]["classification"]
    champion = metrics["calibrated_test"]
    phase1 = [
        ("SOC-ATP", "An analyst review queue for SOC incidents", ["Phase 1 proposal and Logistic Regression baseline", "Elsewedy University of Technology · Fall 2026"], 40, "Introduce Project 5 and the defense team. Explain that the first phase studies triage and validates a baseline."),
        ("The triage bottleneck", "Investigators have limited review capacity", ["Enterprise SOCs and managed security service providers", "A ranked review queue helps analysts decide what to investigate first"], 90, "Describe a normal shift from incoming detection to incident review. Explain the trade-off between examining low-confidence cases and missing relevant ones."),
        ("Label contract", "An incident receives one historical grade", ["True Positive · genuine security incident", "Benign Positive · valid detection of benign activity", "False Positive · incorrect detection"], 70, "Explain the difference between a real signal and malicious behavior. Use an authorized administrative action as the benign example."),
        ("Microsoft GUIDE v2", f"{eda['incident_snapshots']:,} modeled incident snapshots", [f"{eda['selected_evidence_rows']:,} selected evidence rows", "Complete-group sample using organization and incident identifiers", "Publisher release under CDLA-Permissive-2.0"], 90, "Distinguish evidence, alerts and incidents. Explain why selecting individual rows would fragment incident history."),
        ("Freeze the intake clock", "Only the first timestamp contributes features", ["Category, entity type, evidence role, counts and UTC time", "Identifiers and post-investigation fields stay outside the model", "Temporal splitting keeps tied timestamps together"], 95, "Describe the intake cutoff and why later evidence would give the model information unavailable when an analyst receives an alert."),
        ("Original baseline", f"{base['macro avg']['f1-score']:.3f} held-out macro F1", [f"{label} · precision {base[label]['precision']:.2f} · recall {base[label]['recall']:.2f} · F1 {base[label]['f1-score']:.2f}" for label in champion["confusion_labels"]], 105, "Compare the three grade results. Explain the purpose of class weights, preprocessing isolation and the held-out confusion matrix in the proposal."),
        ("Phase 2 acceptance", "Rank by risk and measure the trade-off", ["Tune three algorithms with training-only chronological folds", "Evaluate SHAP, top-K ranking and workload sensitivity", "Verify feedback-driven retraining on a separate pool"], 110, "Close with the planned demonstration and criteria. Discuss the difference between ranking metrics, classifier labels and the operational cost threshold."),
    ]
    phase2 = [
        ("SOC-ATP", "AI SOC Alert Triage and Prioritization", ["Phase 2 defense · CET433 Project 5", "Elsewedy University of Technology · Fall 2026"], 30, "Introduce the project and team. Describe the prototype as analyst decision support."),
        ("Triage under capacity limits", "Rank incidents for analyst review", ["Enterprise SOCs and managed security service providers", "Predictions, confirmed labels and investigation status remain separate"], 45, "Explain the alert review bottleneck and how an earlier review of genuine incidents creates value."),
        ("GUIDE and the intake cutoff", f"{eda['incident_snapshots']:,} incident snapshots", ["Microsoft GUIDE v2 · CDLA-Permissive-2.0", "Group by organization and incident, then freeze evidence at the first timestamp"], 55, "Explain selected columns, stable complete-group sampling and the difference between incident ground truth and representative alert references."),
        ("A temporal evaluation", "Hold out the latest 8,500 incidents", ["Three forward training folds", "Separate sigmoid calibration and policy-selection windows", "Separate analyst pool and independent promotion gate"], 55, "Explain which partitions may influence each decision. The publisher test member remains available for future external validation."),
        ("Random Forest led development CV", f"{champion['classification']['macro avg']['f1-score']:.3f} calibrated test macro F1", [f"{name} · CV macro F1 {values['cv_macro_f1']:.3f}" for name, values in metrics["comparison"].items()], 65, "State that model selection uses training cross-validation. Contrast the held-out champion with original Logistic Regression baseline macro F1 of 0.577."),
        ("Queue quality depends on capacity", "72% precision at the first 100 incidents", ["Recall@100 · 4.34%", "Risk score · calibrated True Positive probability × 100"], 50, "Explain why high precision can coexist with low recall at a small review budget. Separate the top-K queue from multiclass accuracy."),
        ("SHAP and input degradation", "0.626 → 0.508 macro F1 with missing categories", ["Explain pre-calibration TP probability with Kernel SHAP", "Reference sample drawn from the core training partition"], 55, "Show a genuine error case. Describe the 30% per-field missingness stress and the separate unseen-category experiment."),
        ("A feedback loop with a promotion gate", "15 simulated reviews produced a real candidate", ["Gate rejected underperforming candidate", "Entropy sampling showed no consistent advantage across tested budgets"], 60, "Walk through entropy ranking, approved labels, pool joins and retraining. Show the incumbent and candidate macro F1 values."),
        ("Live dashboard walkthrough", "Queue → investigation → review", ["Score an unseen incident CSV and inspect the ranked queue", "Show SHAP and save an analyst label", "Open Active learning and show candidate controls"], 100, "Run the local app. Select an incident, open its explanation, then show feedback history and the development-only review pool."),
        ("Operational cost and workload", f"{metrics['estimated_test_review_hours_saved']:.1f} estimated review hours deferred", [f"{metrics['threshold']:.0%} TP threshold · five minutes assumed per review", f"{metrics['test_tp_below_threshold']} genuine incidents fell below threshold"], 55, "Explain the 20-to-1 missed-incident versus review cost assumption. The model does not measure realized labor savings."),
        ("What the evidence supports", "Useful ranking with measurable gaps", ["Validate on an external partition before wider use", "Monitor missingness and new detector categories", "Maintain human review and protected local feedback"], 30, "Summarize the measured gain, explain the limits and invite questions."),
    ]
    deck(1, phase1)
    deck(2, phase2)


if __name__ == "__main__":
    main()
