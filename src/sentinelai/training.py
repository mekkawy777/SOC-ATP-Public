"""Fit and compare triage pipelines using chronological development folds."""
import numpy as np
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .data import CATEGORICAL, FEATURES, LABEL, NUMERICAL

SEED = 42


def pipeline(estimator):
    categorical = Pipeline([
        ("fill", SimpleImputer(strategy="constant", fill_value="Unknown")),
        ("encode", OneHotEncoder(handle_unknown="ignore", min_frequency=5)),
    ])
    numeric = Pipeline([
        ("fill", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
    ])
    preprocessor = ColumnTransformer([
        ("category", categorical, CATEGORICAL),
        ("number", numeric, NUMERICAL),
    ])
    return Pipeline([("features", preprocessor), ("classifier", estimator)])


def chronological_folds(train):
    """Yield row positions, keeping every timestamp within one fold side."""
    if not train["Timestamp"].is_monotonic_increasing:
        raise ValueError("Training rows must be sorted by timestamp.")
    timestamps = train["Timestamp"].drop_duplicates().reset_index(drop=True)
    return [
        (np.flatnonzero(train["Timestamp"] <= timestamps.iloc[left[-1]]),
         np.flatnonzero(train["Timestamp"].between(
             timestamps.iloc[right[0]], timestamps.iloc[right[-1]]
         )))
        for left, right in TimeSeriesSplit(n_splits=3).split(timestamps)
    ]


def fit_models(train):
    train = train.sort_values("Timestamp").reset_index(drop=True)
    folds = chronological_folds(train)
    inputs = train[FEATURES]
    labels = train[LABEL]
    baseline = pipeline(LogisticRegression(
        class_weight="balanced", max_iter=1000, random_state=SEED
    )).fit(inputs, labels)
    candidates = {
        "Logistic Regression": (
            LogisticRegression(class_weight="balanced", max_iter=1000, random_state=SEED),
            {"classifier__C": [0.1, 1.0, 10.0]},
        ),
        "Random Forest": (
            RandomForestClassifier(n_estimators=160, class_weight="balanced_subsample",
                                   random_state=SEED, n_jobs=2),
            {"classifier__max_depth": [12, 24], "classifier__min_samples_leaf": [2, 8]},
        ),
        "LightGBM": (
            LGBMClassifier(n_estimators=160, class_weight="balanced", random_state=SEED,
                           n_jobs=2, verbosity=-1),
            {"classifier__num_leaves": [15, 31], "classifier__learning_rate": [0.04, 0.1]},
        ),
    }
    results = {}
    for name, (estimator, grid) in candidates.items():
        search = GridSearchCV(pipeline(estimator), grid, scoring="f1_macro", cv=folds,
                              n_jobs=1, error_score="raise")
        results[name] = search.fit(inputs, labels)
    return baseline, results
