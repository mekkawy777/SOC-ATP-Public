"""Build the one-page proposal in editable and print formats."""
import json
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

OUT = Path("docs/submission")
DATASET = "https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction"


def main():
    metrics = json.loads(Path("artifacts/metrics.json").read_text())
    eda = json.loads(Path("artifacts/eda.json").read_text())
    base = metrics["baseline_test"]
    title = "SOC-ATP phase 1 proposal"
    context = "CET433 • Elsewedy University of Technology • Fall 2026"
    sections = [
        ("Problem and customer", "Enterprise SOCs and managed security service providers must triage more alerts than analysts can review immediately. SOC-ATP prioritizes incidents for review and keeps investigation decisions with the analyst."),
        ("Analyst workflow", "A detection becomes an alert and related alerts are grouped into an incident. The analyst checks the intake evidence, reviews the proposed priority, records a disposition and escalates when required."),
        ("Dataset and schema", f"Microsoft GUIDE v2, CDLA-Permissive-2.0. The benchmark reads {eda['selected_evidence_rows']:,} sampled evidence rows and produces {eda['incident_snapshots']:,} incident snapshots. Organization and incident IDs identify records. The model uses intake category, entity type, evidence role, counts and UTC time."),
        ("Label contract", "True Positive is a genuine security incident. Benign Positive is valid detection of benign activity. False Positive is an incorrect detection. GUIDE provides an incident grade shared by its evidence rows."),
        ("Preprocessing and validation", "Hash sample complete organization–incident groups. Use only the earliest evidence timestamp in each group. Exclude IDs and post-investigation fields. Fit imputation, encoding and scaling inside a training-only pipeline. Split by time and keep timestamp ties together."),
        ("Original Logistic Regression baseline",
         f"Held-out macro F1 was {base['classification']['macro avg']['f1-score']:.3f} over 8,500 incidents. "
         + "Precision / recall / F1 by class: "
         + "; ".join(f"{label} {base['classification'][label]['precision']:.2f} / "
                     f"{base['classification'][label]['recall']:.2f} / "
                     f"{base['classification'][label]['f1-score']:.2f}"
                     for label in base["confusion_labels"])
         + f". Confusion matrix in that order: {base['confusion_matrix']}."),
        ("Phase 2 plan and limits", "Compare tuned models, calibrate probabilities, evaluate Precision@K and Recall@K, and quantify review workload under a stated cost model. Show SHAP attributions and collect feedback in an isolated development pool. Category drift and low-recall operating points require explicit review."),
    ]
    doc = Document()
    header = doc.sections[0].header.paragraphs[0]
    header.alignment = 2
    header.add_run().add_picture("branding/logo-light.png", width=Inches(1.1))
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(4)
    doc.sections[0].top_margin = Inches(0.65)
    doc.sections[0].bottom_margin = Inches(0.65)
    doc.add_heading(title, 0)
    doc.add_paragraph(context)
    for heading, body in sections:
        p = doc.add_paragraph()
        p.add_run(heading + "\n").bold = True
        p.add_run(body)
    doc.add_paragraph("Microsoft GUIDE release and license\n" + DATASET)
    doc.save(OUT / "Phase1_Proposal.docx")

    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Paragraph(context, styles["Normal"]), Spacer(1, 12)]
    for heading, body in sections:
        story += [Paragraph(heading, styles["Heading3"]), Paragraph(body, styles["BodyText"])]
    story.append(Paragraph(f'<link href="{DATASET}">Microsoft GUIDE release and license</link>', styles["BodyText"]))
    def brand(canvas, _):
        canvas.drawImage("branding/logo-light.png", 452, 762, width=86, height=21, mask="auto")

    SimpleDocTemplate(str(OUT / "Phase1_Proposal.pdf"), topMargin=46, bottomMargin=46).build(story, onFirstPage=brand)


if __name__ == "__main__":
    main()
