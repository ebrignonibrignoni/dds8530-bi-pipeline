"""
Predictive model: probability that a new construction award is high value (>= $1M),
from information known at award time (agency, NAICS code, subsector, region, award type,
planned duration, start month). The award amount itself is never a feature.
Three models are tuned independently on the same training split with the same 5-fold
stratified cross-validation (GridSearchCV, ROC AUC), and their tuning times are recorded.
The best model is refit, scored on a held-out test split, saved with joblib, and used to
score every award for Tableau.
"""
import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from bi.config import RESULTS, SEED, get_logger

log = get_logger("model")
CATS = ["agency", "naics_code", "naics_subsector", "census_region", "award_type"]
NUMS = ["log_duration", "start_month_num"]


def features(df):
    X = df[CATS].astype(str).copy()
    X["log_duration"] = np.log1p(df["duration_days"].clip(lower=0))
    X["start_month_num"] = pd.to_datetime(df["start_date"]).dt.month
    return X


def candidates():
    pre_lin = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=10), CATS),
                                 ("num", StandardScaler(), NUMS)])
    pre_tree = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=10), CATS),
                                  ("num", "passthrough", NUMS)], sparse_threshold=0)
    return {
        "logistic_regression": (Pipeline([("pre", pre_lin), ("clf", LogisticRegression(max_iter=3000, class_weight="balanced"))]),
                                {"clf__C": [0.1, 1.0, 10.0]}),
        "random_forest": (Pipeline([("pre", pre_tree), ("clf", RandomForestClassifier(random_state=SEED, n_jobs=-1, class_weight="balanced"))]),
                          {"clf__n_estimators": [200], "clf__max_depth": [8, 16, None], "clf__min_samples_leaf": [1, 5]}),
        "gradient_boosting": (Pipeline([("pre", pre_tree), ("clf", HistGradientBoostingClassifier(random_state=SEED))]),
                              {"clf__learning_rate": [0.05, 0.1], "clf__max_depth": [3, None], "clf__max_iter": [200]}),
    }


def train(df):
    X, y = features(df), df["high_value"].to_numpy()
    Xtr, Xte, ytr, yte, itr, ite = train_test_split(X, y, np.arange(len(df)), test_size=0.25, stratify=y, random_state=SEED)
    cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
    results, fitted = {}, {}
    base = DummyClassifier(strategy="prior").fit(Xtr, ytr)
    results["majority_baseline"] = {"cv_roc_auc": 0.5, "test_roc_auc": 0.5,
                                    "test_accuracy": round(accuracy_score(yte, base.predict(Xte)), 4)}
    for name, (pipe, grid) in candidates().items():
        t = time.perf_counter()
        gs = GridSearchCV(pipe, grid, scoring="roc_auc", cv=cv, n_jobs=-1).fit(Xtr, ytr)
        secs = time.perf_counter() - t
        p = gs.predict_proba(Xte)[:, 1]
        results[name] = {"cv_roc_auc": round(gs.best_score_, 4), "best_params": gs.best_params_,
                         "tuning_seconds": round(secs, 2), "grid_size": len(gs.cv_results_["params"]),
                         "test_roc_auc": round(roc_auc_score(yte, p), 4),
                         "test_avg_precision": round(average_precision_score(yte, p), 4)}
        fitted[name] = gs.best_estimator_
    best = max(fitted, key=lambda k: results[k]["cv_roc_auc"])
    model = fitted[best]
    # decision threshold tuned on out-of-fold training predictions (maximizes F1), never on the test split
    oof = cross_val_predict(model, Xtr, ytr, cv=cv, method="predict_proba")[:, 1]
    grid = np.round(np.arange(0.1, 0.91, 0.05), 2)
    threshold = float(max(grid, key=lambda t: f1_score(ytr, (oof >= t).astype(int))))
    model.threshold_ = threshold
    p = model.predict_proba(Xte)[:, 1]
    pred = (p >= threshold).astype(int)
    pred05 = (p >= 0.5).astype(int)
    summary = {"rows": len(df), "train_rows": len(Xtr), "test_rows": len(Xte), "positive_share": round(float(y.mean()), 4),
               "selected_model": best, "models": results, "decision_threshold": threshold,
               "test_at_default_0_5": {"accuracy": round(accuracy_score(yte, pred05), 4), "f1": round(f1_score(yte, pred05), 4)},
               "test": {"roc_auc": round(roc_auc_score(yte, p), 4), "accuracy": round(accuracy_score(yte, pred), 4),
                        "f1": round(f1_score(yte, pred), 4), "confusion_matrix": confusion_matrix(yte, pred).tolist()}}
    split = np.where(np.isin(np.arange(len(df)), ite), "test", "train")
    return model, summary, split


def score(df, model, split):
    out = df.copy()
    out["predicted_high_value_probability"] = model.predict_proba(features(df))[:, 1].round(4)
    out["predicted_high_value"] = (out["predicted_high_value_probability"] >= getattr(model, "threshold_", 0.5)).astype(int)
    out["model_split"] = split
    out["risk_band"] = pd.cut(out["predicted_high_value_probability"], [-0.01, 0.33, 0.66, 1.0],
                              labels=["Low", "Medium", "High"]).astype(str)
    return out


def run(df):
    model, summary, split = train(df)
    scored = score(df, model, split)
    joblib.dump(model, RESULTS / "high_value_model.pkl")
    (RESULTS / "model_metrics.json").write_text(json.dumps(summary, indent=2, default=str))
    log.info("Model summary: %s", json.dumps({k: summary[k] for k in ("selected_model", "test")}))
    return scored, summary
