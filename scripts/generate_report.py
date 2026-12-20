"""Build the branded proposal and final technical report from verified release evidence."""
from pathlib import Path
import json
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from xml.sax.saxutils import escape

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"docs/submission"
def read(n):return json.loads((ROOT/"artifacts"/(n+".json")).read_text())
original=read("metrics")
a=read("study/champion")
s=read("study/results")
m=read("study/merge")
search=read("study/search")
lock=read("study/lock")
learning=read("study/learning")
diag=read("study/diagnostics")
cohorts=read("study/cohorts")
life=read("study/lifecycle")
W,H=595.28,841.89
M=42
ink=colors.HexColor("#162D43")
muted=colors.HexColor("#526C7B")
teal=colors.HexColor("#087C71")
pale=colors.HexColor("#E6F2F1")
light=colors.HexColor("#EDF2F6")
white=colors.white
def f(x):return f"{x:.3f}"
def p(x):return f"{x:.1%}"
def n(x):return f"{x:,}"

class Report:
    def __init__(self,name):
        self.c=canvas.Canvas(str(OUT/name),pagesize=(W,H),pageCompression=1)
        self.c.setAuthor("SOC-ATP")
        self.c.setTitle("SOC-ATP | AI SOC Alert Triage and Prioritization")
        self.page=0
        self.y=0
    def start(self,chapter,title,subtitle=""):
        if self.page:self.end()
        self.page+=1
        c=self.c
        c.setFillColor(ink);c.rect(0,H-12,W,12,fill=1,stroke=0)
        c.drawImage(str(ROOT/"branding/icon.png"),M,H-52,width=27,height=27,mask="auto")
        c.setFillColor(ink);c.setFont("Helvetica-Bold",12);c.drawString(M+35,H-39,"SOC-ATP")
        c.setFillColor(muted);c.setFont("Helvetica",9);c.drawRightString(W-M,H-39,"v1.1.0  /  Technical research")
        self.y=H-83
        self.text(chapter,9,teal,bold=True,after=5)
        self.text(title,25,ink,bold=True,after=7,leading=29)
        if subtitle:self.text(subtitle,11,muted,after=17,leading=14)
    def end(self):
        assert self.y>=45,(self.page,self.y)
        c=self.c;c.setStrokeColor(light);c.line(M,38,W-M,38)
        c.setFillColor(muted);c.setFont("Helvetica",8);c.drawString(M,24,"SOC-ATP  •  Human-led incident triage")
        c.drawRightString(W-M,24,f"{self.page:02d}")
        c.showPage()
    def text(self,value,size=11.5,color=ink,bold=False,after=9,leading=None):
        style=ParagraphStyle("txt",fontName="Helvetica-Bold" if bold else "Helvetica",fontSize=size,
                             leading=leading or size*1.36,textColor=color)
        para=Paragraph(escape(str(value)).replace("\n","<br/>"),style)
        _,height=para.wrap(W-2*M,700)
        para.drawOn(self.c,M,self.y-height)
        self.y-=height+after
    def heading(self,value):
        self.text(value,13,teal,bold=True,after=5,leading=16)
    def table(self,cols,rows,widths=None):
        style=ParagraphStyle("cell",fontName="Helvetica",fontSize=9.2,leading=12,textColor=ink)
        head=ParagraphStyle("head",fontName="Helvetica-Bold",fontSize=9.2,leading=12,textColor=white)
        table=Table([[Paragraph(escape(str(x)),head) for x in cols]]+[[Paragraph(escape(str(x)),style) for x in row] for row in rows],
                    colWidths=widths or [(W-2*M)/len(cols)]*len(cols),hAlign="LEFT")
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),ink),("ROWBACKGROUNDS",(0,1),(-1,-1),[white,light]),
          ("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
          ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LINEBELOW",(0,-1),(-1,-1),.5,light)]))
        _,h=table.wrap(W-2*M,700);table.drawOn(self.c,M,self.y-h);self.y-=h+12
    def picture(self,relative,maxheight=305):
        path=ROOT/relative
        im=ImageReader(str(path)); iw,ih=im.getSize()
        ratio=min((W-2*M)/iw,maxheight/ih);w,h=iw*ratio,ih*ratio
        self.c.drawImage(im,M,self.y-h,width=w,height=h,mask="auto")
        self.y-=h+10
    def finish(self):self.end();self.c.save()


def proposal():
    r=Report("Phase1_Proposal.pdf")
    r.start("PROJECT PROPOSAL • ONE PAGE","AI SOC Alert Triage and Prioritization",
            "SOC-ATP | Historical baseline and prospective improvement plan")
    r.heading("Customer and operational problem")
    r.text("Enterprise security operations centers and managed security service providers face excessive alert validation workload. Historical legitimate activity and false alarms compete with genuine incidents for analyst time. A calibrated three-grade classifier ranks first-observation incidents so analysts can prioritize review and inspect SHAP evidence.")
    r.heading("Data and proposed methods")
    r.text("Microsoft GUIDE v2, CDLA-Permissive-2.0, contains anonymized historical incidents. Form one snapshot per organization and incident, keep predictors at the earliest observed timestamp, and split incident groups chronologically before fitting. The original balanced Logistic Regression supplies the baseline. Compare tuned tree models with macro F1, TP recall, Precision@100, calibration and modeled review cost.")
    r.heading("Acceptance and assumptions")
    r.text("For the new study, require a macro F1 gain over the refitted logistic specification. A production change also requires a positive lower 95% organization-bootstrap improvement bound, TP recall no more than one point lower, and no degradation in P@100, Brier or 20:1 cost. Approve only inputs with documented availability and a compatible CSV and review pool. The original results already existed when these criteria were written. Assume five minutes per review and one review cost unit.")
    r.heading("Suggested team responsibilities")
    r.table(["Role","Proposed work"],[["Data and EDA","Provenance, snapshots, split audit"],["Modeling","Baseline, tuning, calibration and evaluation"],["Application","Native local dashboard and secure feedback"],["Evaluation and delivery","Robustness, SHAP, documentation and defense"]],[125,386])
    r.text("For three members, combine evaluation and delivery with another role. Record actual contributions individually. No names or assignments have been assumed.",9,muted)
    r.heading("Risks and phase plan")
    r.text("Inspect minority-class misses, metadata timing, degraded categories and model drift. Phase 1 demonstrates the baseline and EDA. Phase 2 evaluates a locked comparison, implements analyst feedback, verifies the local prototype and documents human oversight.")
    r.finish()


def report():
    r=Report("Phase2_Final_Report.pdf")
    r.start("EXECUTIVE SUMMARY","AI SOC Alert Triage and Prioritization","A reproducible incident triage and review prototype")
    r.text("Security analysts need to validate large incident queues under limited time and with incomplete evidence. SOC-ATP estimates three historical grades, ranks by calibrated genuine-incident probability and exposes signed feature contributions. The native dashboard and protected feedback worker retain analyst control.")
    r.table(["Independent result","Measured macro F1","Interpretation"],[
      ["Original logistic / temporal","0.577","Historical reference"],
      ["Deployed forest / temporal","0.626","Released artifact"],
      ["Enriched forest / new cohort","0.728","Validation-selected research nominee"],
      ["Deployed / common comparison","0.629","9,944 new incidents"],
      ["Enriched Codex / common","0.719","Research only"],
      ["Antigravity / common","0.685","Recovered model, research only"]],[192,118,201])
    r.heading("Release decision")
    r.text("The independently validated enriched forest improves several metrics, but its input contract is incompatible with the current uploaded CSV and feedback pool. SuspicionLevel in Antigravity additionally lacks an assignment timestamp. The original forest remains the approved release. Both projects' experiments are documented, and the merged dashboard presents comparable evidence.")
    r.heading("Contents")
    r.table(["Pages","Topic"],[["2–4","Business case, schema, data and exploratory analysis"],["5–7","Baseline, tuning, independent evaluation"],["8–9","Cost and robustness"],["10–11","Explanation and active learning"],["12–14","Implementation merge, deployment, limitations and references"]],[90,421])
    r.start("01 / PROBLEM","Analyst workflow and business value","Historical research and an illustrative cost scenario")
    r.text("Alahmadi, Axon and Martinovic studied SOC practitioners through a survey of 20 and qualitative study of 21. Legitimate triggers explain much of the perceived false-alarm burden [1]. Kersten et al. evaluated a structured investigation process with ten tier-one analysts [2]. These studies support separating the genuine, benign and false-positive labels and presenting context with a review queue. We did not conduct a human-subject experiment.")
    r.table(["Workflow stage","SOC-ATP supports","Analyst responsibility"],[
      ["Intake","Validated incident snapshot","Check source and completeness"],
      ["Triage","Ranked risk and grade probabilities","Inspect impact and context"],
      ["Investigation","Signed SHAP contributions","Validate relevant evidence"],
      ["Decision","Protected review and audit history","Confirm, escalate or defer"],
      ["Improvement","Development pool and gate","Approve labels and versions"]],[100,180,231])
    r.heading("Success and economics")
    r.text("Primary research metric is macro F1. Secondary metrics include TP classification recall, top-100 precision, Brier and cost. The original 0.577 baseline and 0.626 forest predate the new protocol. The prospective research and deployment criteria are in PROTOCOL.md, frozen before new fitting.")
    r.text("An illustrative enterprise or MSSP review lasts five minutes. Review every one of 8,500 benchmark incidents requires 708.3 analyst-hours. At an assumed $60/hour, one review costs $5 and review-all costs $42,500. The 20:1 scenario assigns a $100 penalty for every deferred historical TP. This proxy excludes remediation severity, later review and business loss. Actual savings require a prospective workflow study.")
    r.start("02 / DATA","Source, semantics and intake contract","GUIDE v2 · CDLA-Permissive-2.0")
    r.text("The Microsoft GUIDE source provides public anonymized historical alert evidence and grades [3,4]. The 538,287,656-byte v2 archive is verified by SHA-256. Its license accompanies the release's incident derivatives. The source is downloadable. The separate publisher test is stratified and overlaps training dates, so it is an external historical benchmark.")
    r.table(["CSV column","Valid value / role"],[
      ["OrgId, IncidentId, AlertId","Text keys, 1–120 characters. One unique organization/incident pair."],
      ["Timestamp","First observed alert, ISO 8601 normalized to UTC."],
      ["Category, EntityType, EvidenceRole","Nominal input or missing. Verify source assignment time."],
      ["intake_evidence, intake_alerts","Positive integers, alerts ≤ evidence ≤ 100,000."],
      ["utc_hour, utc_weekday","UTC hour 0–23, weekday Monday 0–6."],
      ["IncidentGrade","Reference file only. Never accepted as a predictor."]],[170,341])
    r.heading("Three grades")
    r.text("TruePositive is a recorded genuine incident. BenignPositive is a valid alert explained by legitimate activity. FalsePositive is an incorrect alert. These are historical triage judgments. Raw identifiers, later verdicts, remediation, and queue marks are excluded from model inputs.")
    r.heading("Observation cutoff")
    r.text("Sample complete keys, parse UTC, deduplicate projected evidence, find the earliest timestamp without consulting grade, and aggregate only concurrent evidence. Recognized unambiguous grades are joined separately. IDs support joins only. Label-dependent removal before constructing intake can change the observation cutoff.")
    r.start("03 / DATA","EDA and partition integrity","Chronological, group-isolated preparation")
    r.text("The original sample retained 739,077 evidence rows, 290,162 repeated projected rows, and 4,035 missing-grade evidence rows. It yielded 56,662 eligible incident snapshots. The new study selects distinct hash bands and excludes publisher test keys. The preparation and EDA notebook reports the fitting-window distributions and fitted transformations.")
    r.table(["Stage","Original n","Independent n"],[
      ["Fit/base","25,781","87,450"],["Review pool","7,932","—"],["Development gate","5,950","—"],["Calibration","4,249","13,715"],["Threshold policy","4,250","14,703"],["Model selection","CV","28,110"],["Temporal evaluation","8,500","16,840"]],[231,140,140])
    r.table(["Fitting-window predictor","Missing","Distinct","Largest count"],[
      [k,n(search["fit_profile"][k]["missing"]),n(search["fit_profile"][k]["distinct"]),n(search["fit_profile"][k]["mode_n"])]
      for k in ["Category","intake_alerts","DetectorId","AlertTitle","MitreTechniques","OSFamily","detector_count"]],[210,95,95,111])
    r.text("The new fitting window begins November 2023 and ends June 9, 2024. Later days serve calibration, policy and selection. The independent holdout starts June 13 after the original cutoff. The independent sample totals 160,818 unique keys (zero original overlap). The common merge cohort adds 9,944 further keys. Publisher timestamps are perturbed for privacy.")
    r.start("04 / BASELINE","Logistic regression and original forest","Original 8,500-case temporal benchmark")
    b=original["baseline_test"]; c=original["calibrated_test"]
    r.table(["Grade","Logistic P","R","F1","Forest P","R","F1"],[
      [k.replace("Positive"," +"),*[f(b["classification"][k][j]) for j in ["precision","recall","f1-score"]],
      *[f(c["classification"][k][j]) for j in ["precision","recall","f1-score"]]] for k in c["confusion_labels"]],[120,65,55,55,70,55,91])
    for title,meas in [("Logistic matrix",b),("Calibrated Random Forest matrix",c)]:
        r.heading(title+" · actual rows / predicted columns")
        r.table(["Actual","Benign","False","True"],[[k,*row] for k,row in zip(c["confusion_labels"],meas["confusion_matrix"])],[180,110,110,111])
    r.text("Macro F1 gives each grade equal weight because class frequencies are imbalanced. Original fitting uses balanced Logistic Regression plus a class-weighted, tuned Random Forest and LightGBM. Chronological CV scores were 0.526, 0.547 and 0.504. The forest uses 160 trees, depth 24 and minimum leaf size 8.")
    r.text("Original calibrated F1 0.626 vs 0.614 raw; TP grade recall falls from 66.6% to 34.5%. Threshold-based priority recall measures a different decision. Publisher test macro F1 was 0.585 and P@100 61% on 24,259 incidents.")
    r.start("05 / MODEL DESIGN","Feature engineering and tuning","Three expanding folds; all transformations fit on training windows")
    r.text("The enriched pipeline adds detector/title rule codes, MITRE tags and count, concurrent user/device flags, OS family and entity aggregates. It excludes subject IDs and the undocumented SuspicionLevel. One-hot encoders group rare values and standardize numeric features. CatBoost handles nominal values natively. Class weighting is tuned without creating synthetic records.")
    r.table(["Family","Profiles","Best mean CV F1","Selection calibrated F1"],[
      [k,len(rows),f(max(x["macro_f1"] for x in rows)),f(lock["nominees"][k]["selection"]["macro_f1"])] for k,rows in search["trials"].items()],[125,75,145,166])
    r.table(["Ablation (fixed LightGBM)","Mean macro F1","Delta vs enriched"],[
      [k.replace("_"," "),f(v["macro_f1"]),f(v["macro_f1"]-search["ablations"]["enriched"]["macro_f1"])] for k,v in search["ablations"].items()],[245,135,131])
    r.text("The lowest mean rank across validation macro F1, TP recall, P@100, Brier and cost selected enriched forest before final evaluation. The alert count is one in 87,449 of 87,450 fitting cases. Rule codes dominate these ablations. Removing clock variables increases CV F1, warranting another independent, prospectively designed study.")
    r.start("06 / EVALUATION","Independent model comparison","16,840 held-out incidents; fixed calibration and policy decisions")
    r.table(["Model","Raw F1","Cal F1","TP recall","P@100","Brier","Cost"],[
      [k,f(v["raw"]["macro_f1"]),f(v["macro_f1"]),p(v["tp_recall"]),p(v["precision100"]),f(v["brier"]),n(v["cost20"])]
      for k,v in s["models"].items()],[102,62,62,71,68,67,79])
    v=s["models"]["rf"];r.heading("Nominee classification and probability quality")
    r.table(["Actual","Benign","False","True"],[[k,*row] for k,row in zip(original["calibrated_test"]["confusion_labels"],v["confusion_matrix"])],[180,110,110,111])
    r.table(["Grade","Precision","Recall","F1"],[[k,*[f(v["classification"][k][j]) for j in ["precision","recall","f1-score"]]] for k in original["calibrated_test"]["confusion_labels"]],[180,110,110,111])
    r.text("Nominee weighted F1 0.759, TP PR-AUC 0.686 and Brier 0.107. Its P@100 is 100%, but the top 100 share one organization and detector, so cross-organization yield is uncertain. The bootstrap macro F1 gain 0.0931 (95% 0.0585–0.1357) uses paired resampling of 1,482 organizations.")
    r.text("The refitted seven-field logistic baseline loses TP recall after sigmoid calibration. CatBoost achieves highest observed F1, but choosing it here would reuse the evaluation for selection. Comprehensive class matrices, weighted F1, top-K recall, PR curves and calibration are in saved results and executed notebooks.")
    r.start("07 / OPERATIONS","Cost sensitivity and prioritization","Thresholds selected on policy data; one unit per immediate review")
    r.table(["Penalty","Cutoff","Review","Defer","TP found","Missed","Cost"],[
      [str(v["ratio"])+":1",p(v["threshold"]),n(v["reviewed"]),n(v["deferred"]),n(v["surfaced"]),n(v["missed"]),n(v["cost"])] for v in a["benchmark"]["policies"]]+[["All","0%","8,500","0","1,660","0","8,500"]],[65,65,76,76,76,65,88])
    r.heading("Original operational matrix at 20:1")
    r.table(["Actual grade","Defer","Priority review"],[["Other",2595,4245],["Genuine",92,1568]],[211,150,150])
    r.text("Priority recall is 94.46% compared with grade recall 34.52%. The 20:1 policy requires 484.4 hours and defers 223.9 immediate review hours. Illustrative modeled cost at $5 per unit is $38,265 vs $42,500 review-all. Deferred workload may still require later review.")
    r.heading("Independent cohort policy check")
    r.table(["Penalty","Deployed review / missed / cost","Enriched review / missed / cost"],[
      [str(x["ratio"])+":1",f'{n(x["reviewed"])} / {x["missed"]} / {n(x["cost"])}',f'{n(y["reviewed"])} / {y["missed"]} / {n(y["cost"])}'] for x,y in zip(s["models"]["rf0"]["policies"],s["models"]["rf"]["policies"])],[80,215,216])
    r.text("Review-all costs 16,840 units on the independent cohort. At 500:1 both 16,980 deployed and 17,975 nominee exceed that alternative. Every threshold was chosen without final cohort labels.")
    r.start("08 / ROBUSTNESS","Temporal drift and degraded inputs","Frozen models, unchanged thresholds, nested corruption masks")
    def stress(k,kind):return [x for x in s["models"][k]["robustness"] if x["change"]==kind]
    r.table(["Corruption","Deployed F1","Enriched F1","Deployed missed","Enriched missed"],[
      [str(x["percent"])+"%",f(x["macro_f1"]),f(y["macro_f1"]),x["operational"]["missed"],y["operational"]["missed"]] for x,y in zip(stress("rf0","missing"),stress("rf","missing"))],[90,100,110,105,106])
    r.text("The original deployed forest treats missing and unseen categories similarly. In the new cohort, 50% missing values reduce F1 from 0.635 to 0.435 and increase immediate review from 11,507 to 15,012. The nominee's corresponding F1 falls from 0.728 to 0.585. A larger queue can surface more genuine incidents while reducing classification quality.")
    r.table(["UTC June date","n","Deployed F1","Enriched F1","Enriched missed"],[
      [x["day"][-2:],n(x["n"]),f(x["macro_f1"]),f(y["macro_f1"]),y["operational"]["missed"]] for x,y in zip(s["models"]["rf0"]["drift"]["days"],s["models"]["rf"]["drift"]["days"])],[100,96,105,105,105])
    r.table(["Detector fit support","n","Deployed F1","Enriched F1"],[
      [x["group"],n(x["n"]),f(x["macro_f1"]),f(y["macro_f1"])] for x,y in zip(s["models"]["rf0"]["drift"]["support"],s["models"]["rf"]["drift"]["support"])],[180,100,115,116])
    r.text("First and last calendar days are partial. The publisher's dates are privacy-perturbed. Unknown detectors have low performance. Monitor source coverage, label drift, review workload and probability reliability. Escalate incomplete or unfamiliar evidence for human review.")
    r.start("09 / EXPLAINABILITY","Why the model makes errors","Signed Kernel SHAP before sigmoid calibration")
    r.table(["Global feature","Mean absolute contribution"],[[v["feature"],f(v["mean_absolute_shap"])] for v in a["global_shap"]],[260,251])
    for v in a["errors"]:
        r.heading(v["kind"].replace("_"," ").title())
        r.text(f'{v["features"]["Category"]} / {v["features"]["EntityType"]}. Actual {v["actual"]}; predicted {v["predicted"]}. Calibrated risk {v["risk"]:.2%}. Contributions move raw probability from {v["expected_raw"]:.4f} to {v["raw_p"]:.4f}.')
        r.table(["Strongest signed contributions","Change in raw TP probability"],[[k,f(x)] for k,x in sorted(v["contribution"].items(),key=lambda x:-abs(x[1]))[:3]],[260,251])
    r.text("SHAP uses 64 evaluation cases and a 32-row fitting reference for global attribution. Both local cases pass additivity checks. Correlated inputs and the raw output limit interpretation. The signed values explain this fitted function; human analysts validate the evidence.")
    r.start("10 / ACTIVE LEARNING","Feedback, uncertainty and safe promotion","Twelve paired, independent starts; 100 labels per round")
    r.table(["Additional labels","Entropy F1 mean ± SD","Random F1 mean ± SD"],[
      [row["added"],f'{row["macro_f1"]["entropy"]["mean"]:.4f} ± {row["macro_f1"]["entropy"]["sd"]:.4f}',f'{row["macro_f1"]["random"]["mean"]:.4f} ± {row["macro_f1"]["random"]["sd"]:.4f}'] for row in learning["summary"]],[110,200,201])
    r.text("Each pair uses a common 4,000-case initial sample and forest seed, varied across 12 pairs; acquisitions draw from 7,932 development incidents and evaluate on 5,950 separate gate examples. The withheld oracle simulates confirmed labels. At 400 labels entropy minus random is 0.00018 macro F1 (95% interval -0.00242 to 0.00278). No clear advantage.")
    r.table(["Labels","Gate F1","Passed","Promotion HTTP","Rolled back"],[
      [x["approved_labels"],f(x["candidate"]["macro_f1"]),str(x["eligible"]),x["promotion_http"],str(x["rollback"])] for x in life["attempts"]],[100,105,95,110,101])
    r.text("Protected feedback goes to SQLite. The worker reads only approved development keys, fits the candidate on base plus confirmed pool labels, compares raw pipelines on the earlier gate, and calibrates on later reserved data. Three accepted and three denied candidates were tested with isolated state. Candidate artifacts have digests and parent IDs. Authorized promotion, rollback and restart preserved state.")
    r.start("11 / MERGE","Comparison on 9,944 new incidents","Both original forests executed; common labels and mutually excluded keys")
    r.table(["Model","Macro F1","TP recall","P@100","Brier","20:1 cost"],[
      [k.replace("_"," "),f(v["macro_f1"]),p(v["tp_recall"]),p(v["precision100"]),f(v["brier"]),n(v["cost20"])] for k,v in m["models"].items()],[152,74,76,70,66,73])
    r.table(["Model","Priority review","TP surfaced","Missed"],[[k.replace("_"," "),n(v["operating_point"]["reviewed"]),n(v["operating_point"]["surfaced"]),n(v["operating_point"]["missed"])] for k,v in m["models"].items()],[180,110,110,111])
    r.text("The models have different snapshot representations, so each retains its own transformation. Both share the same 9,944 keys and label vector (4,727 BP, 3,257 FP, 1,960 TP). The Antigravity model ran with its matching scikit-learn 1.8.0 and reproduced original F1 0.698084. The fresh cohort excludes all previous known samples and uses later dates.")
    r.text("SuspicionLevel had Missing or Suspicious values. The publisher supplies no assignment origin or time [3]. Masking it gives macro F1 0.6828 versus 0.6848 supplied. Earlier Antigravity cleaning uses grade availability before aggregating; our common evaluation uses all first-time evidence. Rule codes, technique tags and device context are research features. The existing seven-field deployment gate remains binding.")
    r.text("The original champion, runtime schema, explanation background and protected feedback are preserved. The independent enriched nominee is the strongest common eligible research model by macro F1 and modeled cost. Additional inputs and source provenance prevent production promotion in this release.")
    r.start("12 / PROTOTYPE","Local application and reproducibility","Native macOS and Windows; no paid services required")
    r.picture("docs/qa/cinematic/overview-1440-dark.png",230)
    r.text("The Next.js dashboard uses the local FastAPI service and protected worker at localhost. Upload up to 20,000 rows in one file. Requests contain at most 500 incidents and 1 MiB, and the combined result is sorted before pagination and export. Separate Streamlit backup supports 10,000 rows. Python 3.12 and Node 22 install dependencies on first setup. Restart works offline; SQLite and version pointers persist.")
    r.heading("Measured resources and test evidence")
    r.text("Original warmed 200-row scoring and ranking median 17.73 ms, p95 30.03 ms, 204.16 MiB sampled process RSS. Measurements are local and hardware-dependent. The independent reproduction rebuilt all five partitions byte-for-byte, matched all 30 reported measures and paired learning trajectories, and reproduced probabilities within 3e-16. Six notebooks were executed in clean local kernels.")
    r.text("Browser verification checks the real trained API, queue, SHAP, validation, navigation, themes and analysis controls. Protected feedback and candidate transitions run in independent disposable storage. Final release CI records Windows startup and real inference. Docker is optional and unverified.")
    r.start("13 / RESPONSIBLE USE","Limitations, next steps and references","Sources and contribution verification")
    r.text("Use scores to sequence review. Retain an escalation route below the threshold and require contextual evidence for action. Source labels can reflect case selection, analyst practice and organization-specific rules. Do not infer demographics, de-anonymize data, upload sensitive logs remotely, or automate closure or remediation. Run a prospective controlled workload study before claiming savings. Monitor label mix, missingness, calibration and missed genuine incidents with a human review process.")
    r.text("No future production claim is supported by calendar order alone. GUIDE timestamp perturbation, rule-code stability, group concentration, unknown assignment time and one historical corpus restrict generalization. Repeated development-gate experiments are not independent final evaluations. Team members must independently complete the contribution record and defend their genuine work.")
    r.heading("References")
    refs=[
      "[1] Alahmadi, B. A., Axon, L., Martinovic, I. (2022). SOC analysts' perspectives on security alarms. USENIX Security. https://www.usenix.org/conference/usenixsecurity22/presentation/alahmadi",
      "[2] Kersten, L., Mulders, T., Zambon, E., Snijders, C., Allodi, L. (2023). Structured threat analysis for tier-one investigations. SOUPS. https://www.usenix.org/conference/soups2023/presentation/kersten",
      "[3] Freitas, S., Kalajdjieski, J., Gharib, A., McCann, R. (2024). AI-Driven Guided Response for Security Operation Centers with Microsoft Copilot for Security. arXiv:2407.09017. https://arxiv.org/abs/2407.09017",
      "[4] Microsoft, GUIDE v2 dataset. https://www.kaggle.com/datasets/microsoft/microsoft-security-incident-prediction ; CDLA-Permissive-2.0. https://cdla.dev/permissive-2-0/",
      "[5] NIST SP 800-61 Revision 3 (2025). Incident response recommendations and considerations. https://doi.org/10.6028/NIST.SP.800-61r3",
      "[6] SOC-ATP public release, executable notebooks, source and measured artifacts. https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.1.0"]
    for ref in refs:r.text(ref,9.1,ink,after=9,leading=12.5)
    r.finish()

if __name__=="__main__":
    proposal()
    report()

