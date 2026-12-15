"""Assist analyst review without granting a language model tools or access."""
import json
import os
import re
import urllib.error
import urllib.request

ALLOWED_FEATURES = {
    "Category", "EntityType", "EvidenceRole", "intake_evidence",
    "intake_alerts", "utc_hour", "utc_weekday",
}


def summary_facts(row, attributions=None):
    reasons = []
    if attributions is not None:
        reasons = [
            {"feature": feature, "contribution": round(float(value), 4)}
            for feature, value in attributions[["Feature", "SHAP contribution"]].itertuples(
                index=False, name=None
            )
            if feature in ALLOWED_FEATURES
        ][:3]
    return {
        "assessment": str(row["prediction"]),
        "risk_score": round(float(row["risk_score"]), 1),
        "tp_probability": round(float(row["p_TruePositive"]), 4),
        "uncertainty": round(float(row["uncertainty"]), 4),
        "intake_evidence": int(row["intake_evidence"]),
        "intake_alerts": int(row["intake_alerts"]),
        "shap_reasons": reasons,
    }


def template(facts):
    reasons = ", ".join(
        f"{entry['feature']} ({entry['contribution']:+.3f})" for entry in facts["shap_reasons"]
    )
    explanation = (f"Leading pre-calibration SHAP contributions are {reasons}."
                   if reasons else "Run the explanation to include SHAP reasons.")
    return (
        f"Model assessment: {facts['assessment']}. Risk {facts['risk_score']:.1f}/100. "
        f"True Positive probability {facts['tp_probability']:.1%}. "
        f"Model uncertainty (1 minus highest class probability) {facts['uncertainty']:.1%}. "
        f"The intake snapshot contains {facts['intake_evidence']} evidence rows across "
        f"{facts['intake_alerts']} alerts. {explanation} "
        "Verify timeline and source evidence, compare against approved activity, and "
        "record the confirmed disposition. Later evidence may change the assessment."
    )


def assist(facts, use_local=False):
    model = os.environ.get("SENTINELAI_OLLAMA_MODEL", "")
    if use_local and re.fullmatch(r"[A-Za-z0-9_.:/-]{1,100}", model):
        prompt = (
            "Write a concise defensive SOC intake summary for human review from this JSON. "
            "Use supplied facts only. Mention uncertainty, evidence counts, and next review steps. "
            "The score does not confirm an attack.\n" + json.dumps(facts)
        )
        request = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=json.dumps({"model": model, "prompt": prompt, "stream": False,
                             "options": {"num_predict": 200}}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                result = json.loads(response.read(128 * 1024))["response"].strip()
                if result:
                    return "Assistive AI — Human review required", result
        except (OSError, ValueError, KeyError, AttributeError, urllib.error.URLError):
            pass
    return "Template-generated summary", template(facts)
