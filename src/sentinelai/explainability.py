"""Explain the uncalibrated champion's True Positive probability."""
import pandas as pd
import shap

from .data import FEATURES, model_inputs
from .evaluation import TP


def explain_batch(bundle, instances, background):
    pipeline = bundle["pipeline"]
    tp_index = list(pipeline.classes_).index(TP)
    reference = background[FEATURES].iloc[:32].copy()

    def predict(values):
        frame = pd.DataFrame(values, columns=FEATURES)
        return pipeline.predict_proba(model_inputs(frame))[:, tp_index]

    # Kernel SHAP supports mixed categorical and numerical model inputs when
    # the prediction function reconstructs the model's input frame.
    estimator = shap.KernelExplainer(predict, reference.to_numpy(dtype=object))
    values = estimator.shap_values(instances[FEATURES].to_numpy(dtype=object), nsamples=128, silent=True)
    return pd.DataFrame(values, columns=FEATURES, index=instances.index)


def explain(bundle, row, background):
    values = explain_batch(bundle, row.to_frame().T, background).iloc[0]

    return pd.DataFrame({"Feature": FEATURES, "SHAP contribution": values.to_numpy()}).sort_values(
        "SHAP contribution", key=lambda series: series.abs(), ascending=False
    )
