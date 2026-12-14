"""Unit tests for emotion grouping, direct group training, and held-out bundle evaluation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from src.training.cremad_pipeline import (
    VALID_EMOTIONS,
    add_emotion_group_column,
    adjust_probabilities_to_prior,
    aggregate_probabilities_by_group,
    bootstrap_actor_ci,
    evaluate_heldout_from_bundle,
    load_cremad_bundle,
    resolve_emotion_grouping,
    run_cremad_experiments,
    save_cremad_bundle,
)

AROUSAL_GROUPS = {
    "EXPRESSIVE": ["HAP"],
    "CALM_FLAT": ["NEU", "SAD", "DIS"],
    "TENSE": ["ANG", "FEA"],
}
GROUP_NAMES = sorted(AROUSAL_GROUPS)
EXPERIMENTS = (
    "exp_1a_visual_only",
    "exp_1b_audio_only",
    "exp_1c_early_fusion",
    "exp_1d_late_fusion_weighted",
    "exp_1d_late_fusion_stacking",
)


def _grouping_cfg(groups: dict[str, Any] | None = None, active: str | None = "arousal_3") -> dict:
    return {"active": active, "schemes": {"arousal_3": {"groups": groups or AROUSAL_GROUPS}}}


def _emotion_to_group() -> dict[str, str]:
    return {emo: group for group, emotions in AROUSAL_GROUPS.items() for emo in emotions}


def _synthetic_features(n_actors: int = 12) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    intensities = ["LO", "MD", "HI", "XX"]
    rows = []
    for actor_idx in range(n_actors):
        actor_id = f"10{actor_idx:02d}"
        for emo_idx, emo in enumerate(VALID_EMOTIONS):
            for rep in range(2):
                rows.append(
                    {
                        "clip_id": f"{actor_id}_IEO_{emo}_{rep}",
                        "actor_id": actor_id,
                        "statement": "IEO",
                        "emotion": emo,
                        "intensity": intensities[(emo_idx + rep) % len(intensities)],
                        "face_detected_ratio": 1.0,
                        "audio_valid": True,
                        "active_speech_ratio": 0.75,
                        "active_speech_sec": 2.2,
                        "head_jitter_rms": float(emo_idx * 0.2 + rng.normal(0, 0.05)),
                        "vis_yaw_deg_mean": float(actor_idx * 3.0),
                        "vis_bs_mouthSmile_avg_mean": float(
                            (1.0 if emo == "HAP" else 0.1) + rng.normal(0, 0.05)
                        ),
                        "vis_bs_browDown_avg_mean": float(
                            (0.9 if emo == "ANG" else 0.1) + rng.normal(0, 0.05)
                        ),
                        "egemaps_F0semitoneFrom27_5Hz_sma3nz_amean": float(
                            20.0 + emo_idx * 2.0 + rng.normal(0, 0.3)
                        ),
                        "egemaps_loudness_sma3_amean": float(
                            0.5 + emo_idx * 0.15 + rng.normal(0, 0.05)
                        ),
                    }
                )
    return pd.DataFrame(rows)


def _base_cfg() -> dict[str, Any]:
    return {
        "dataset": {
            "min_face_detected_ratio": 0.5,
            "intensity_scenarios": {"all": ["LO", "MD", "HI", "XX"]},
        },
        "cv": {
            "heldout_test_size": 0.2,
            "n_splits": 4,
            "group_col": "actor_id",
            "target_col": "emotion",
            "random_state": 42,
        },
        "calibration": {"method": "sigmoid", "inner_splits": 3},
        "models": ["logistic_regression", "random_forest"],
        "param_grids": {
            "logistic_regression": [{"clf__C": 0.5}, {"clf__C": 2.0}],
            "random_forest": [{"clf__n_estimators": 50}],
        },
        "fusion": {"late_fusion_weight_grid_step": 0.25, "stacking_c": 1.0},
    }


@pytest.fixture(scope="module")
def features_df() -> pd.DataFrame:
    return _synthetic_features()


@pytest.fixture(scope="module")
def trained(features_df: pd.DataFrame, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    cfg6 = _base_cfg()
    six = run_cremad_experiments(features_df, cfg6, scenario_name="all")

    cfg3 = _base_cfg()
    cfg3["grouping"] = _grouping_cfg()
    out3 = tmp_path_factory.mktemp("bundle_3class")
    three = run_cremad_experiments(
        features_df,
        cfg3,
        output_dir=out3,
        scenario_name="all",
        expected_heldout_actor_ids=six["metrics_summary"]["heldout_test_actor_ids"],
    )
    return {"six": six, "three": three, "cfg6": cfg6, "cfg3": cfg3, "out3": out3}


# --- grouping config -------------------------------------------------------------------------


def test_resolve_emotion_grouping_is_none_when_inactive() -> None:
    assert resolve_emotion_grouping(None) is None
    assert resolve_emotion_grouping({}) is None
    assert resolve_emotion_grouping(_grouping_cfg(active=None)) is None


def test_resolve_emotion_grouping_valid_scheme_normalizes_case() -> None:
    lowercase = {name: [e.lower() for e in emos] for name, emos in AROUSAL_GROUPS.items()}
    resolved = resolve_emotion_grouping(_grouping_cfg(lowercase))
    assert resolved == {"scheme": "arousal_3", "groups": AROUSAL_GROUPS}
    # An explicit scheme argument overrides `active`.
    assert resolve_emotion_grouping(_grouping_cfg(active=None), scheme="arousal_3") == resolved


@pytest.mark.parametrize(
    ("groups", "active", "message"),
    [
        (AROUSAL_GROUPS, "missing_scheme", "Unknown grouping scheme"),
        ({"A": ["HAP"], "B": ["NEU", "SAD", "DIS", "ANG"]}, "arousal_3", "must assign every emotion"),
        (
            {"A": ["HAP", "NEU"], "B": ["NEU", "SAD", "DIS", "ANG", "FEA"]},
            "arousal_3",
            "assigned to both",
        ),
        ({"A": ["HAP", "XXX"], "B": ["NEU", "SAD", "DIS", "ANG", "FEA"]}, "arousal_3", "Unknown emotion"),
        ({"A": list(VALID_EMOTIONS)}, "arousal_3", "at least two groups"),
        ({"A": [], "B": list(VALID_EMOTIONS)}, "arousal_3", "has no emotions"),
    ],
)
def test_resolve_emotion_grouping_rejects_invalid_schemes(
    groups: dict[str, list[str]], active: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        resolve_emotion_grouping(_grouping_cfg(groups, active=active))


def test_add_emotion_group_column_maps_every_emotion_without_mutating_input() -> None:
    grouping = resolve_emotion_grouping(_grouping_cfg())
    df = pd.DataFrame({"emotion": list(VALID_EMOTIONS)})
    out = add_emotion_group_column(df, grouping)
    assert "emotion_group" not in df.columns
    assert out["emotion_group"].tolist() == [_emotion_to_group()[e] for e in VALID_EMOTIONS]

    with pytest.raises(ValueError, match="Emotions without a group"):
        add_emotion_group_column(pd.DataFrame({"emotion": ["HAP", "XYZ"]}), grouping)
    with pytest.raises(ValueError, match="not found"):
        add_emotion_group_column(pd.DataFrame({"other": ["HAP"]}), grouping)


def test_training_config_keeps_six_class_default_and_frozen_arousal_scheme() -> None:
    yaml = pytest.importorskip("yaml")
    cfg_path = Path(__file__).resolve().parents[1] / "configs" / "training_cremad.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

    # Default must stay 6-class so existing notebooks and results are unaffected.
    assert resolve_emotion_grouping(cfg["grouping"]) is None
    # The scheme was frozen before the test set was scored; changing it needs a deliberate edit here.
    frozen = resolve_emotion_grouping(cfg["grouping"], scheme="arousal_3")
    assert frozen == {"scheme": "arousal_3", "groups": AROUSAL_GROUPS}


# --- probability helpers ---------------------------------------------------------------------


def test_aggregate_probabilities_by_group_sums_columns_in_sorted_group_order() -> None:
    grouping = resolve_emotion_grouping(_grouping_cfg())
    classes = list(VALID_EMOTIONS)
    probs = np.random.default_rng(0).dirichlet(np.ones(6), size=5)

    grouped, names = aggregate_probabilities_by_group(probs, classes, grouping)
    assert names == GROUP_NAMES
    assert grouped.shape == (5, 3)
    np.testing.assert_allclose(grouped.sum(axis=1), 1.0)
    col = {emo: i for i, emo in enumerate(classes)}
    expected_tense = probs[:, col["ANG"]] + probs[:, col["FEA"]]
    np.testing.assert_allclose(grouped[:, names.index("TENSE")], expected_tense)

    with pytest.raises(ValueError, match="disagree"):
        aggregate_probabilities_by_group(probs[:, :5], classes[:5], grouping)


def test_adjust_probabilities_to_prior() -> None:
    prior = np.array([0.5, 0.1667, 0.3333])
    prior = prior / prior.sum()

    # A model that only knows the prior becomes uniform under an equal-prior decision.
    uninformed = np.tile(prior, (4, 1))
    np.testing.assert_allclose(adjust_probabilities_to_prior(uninformed, prior), 1 / 3)

    probs = np.random.default_rng(1).dirichlet(np.ones(3), size=6)
    np.testing.assert_allclose(adjust_probabilities_to_prior(probs, prior, prior), probs)
    np.testing.assert_allclose(adjust_probabilities_to_prior(probs, prior).sum(axis=1), 1.0)

    with pytest.raises(ValueError, match="strictly positive"):
        adjust_probabilities_to_prior(probs, [0.5, 0.5, 0.0])
    with pytest.raises(ValueError, match="share the class dimension"):
        adjust_probabilities_to_prior(probs, [0.5, 0.5])


# --- direct group training -------------------------------------------------------------------


def test_group_training_keeps_split_and_records_grouping(trained: dict[str, Any]) -> None:
    six, three = trained["six"], trained["three"]
    ms6, ms3 = six["metrics_summary"], three["metrics_summary"]

    assert ms3["heldout_test_actor_ids"] == ms6["heldout_test_actor_ids"]
    for key in ("n_samples_total", "n_samples_dev", "n_samples_heldout_test", "n_actors_dev"):
        assert ms3[key] == ms6[key]

    assert six["classes"] == sorted(VALID_EMOTIONS)
    assert three["classes"] == GROUP_NAMES
    assert ms6["grouping"] is None and ms6["target"] == "emotion"
    assert ms3["grouping"] == {"scheme": "arousal_3", "groups": AROUSAL_GROUPS}
    assert ms3["target"] == "emotion_group"

    # Stacking meta-model sees the two modalities' class probabilities: 2 x n_classes inputs.
    assert six["late_fusion_meta_model"].coef_.shape == (6, 12)
    assert three["late_fusion_meta_model"].coef_.shape == (3, 6)


def test_group_training_reports_baseline_and_balanced_accuracy(trained: dict[str, Any]) -> None:
    ms3 = trained["three"]["metrics_summary"]
    counts = ms3["class_counts_heldout_test"]
    assert sum(counts.values()) == ms3["n_samples_heldout_test"]
    assert sum(ms3["class_counts_dev"].values()) == ms3["n_samples_dev"]
    assert ms3["majority_baseline_accuracy_heldout_test"] == pytest.approx(
        max(counts.values()) / ms3["n_samples_heldout_test"]
    )
    # Every actor performs all emotions, so the groups hold 1/6, 1/2 and 1/3 of the clips.
    assert counts["CALM_FLAT"] == 3 * counts["EXPRESSIVE"]
    assert ms3["majority_baseline_accuracy_heldout_test"] == pytest.approx(0.5)

    for exp in EXPERIMENTS:
        result = ms3["heldout_test_results"][exp]
        assert 0.0 <= result["balanced_accuracy"] <= 1.0
        assert len(result["confusion_matrix"]) == 3


def test_expected_heldout_actor_ids_mismatch_fails_before_training(
    trained: dict[str, Any], features_df: pd.DataFrame
) -> None:
    actual = trained["six"]["metrics_summary"]["heldout_test_actor_ids"]
    wrong = sorted(set(features_df["actor_id"]) - set(actual))[: len(actual)]
    with pytest.raises(ValueError, match="Held-out actors"):
        run_cremad_experiments(
            features_df, trained["cfg3"], scenario_name="all", expected_heldout_actor_ids=wrong
        )


def test_group_bundle_roundtrip_and_legacy_bundle_without_grouping(
    trained: dict[str, Any], tmp_path: Path
) -> None:
    reloaded = load_cremad_bundle(trained["out3"])
    assert reloaded["grouping"] == trained["three"]["grouping"]
    assert reloaded["classes"] == GROUP_NAMES

    # Bundles saved before group training existed have no `grouping` key and must still load.
    legacy_dir = save_cremad_bundle(trained["six"], tmp_path / "legacy")
    schema_path = legacy_dir / "feature_schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema.pop("grouping")
    schema_path.write_text(json.dumps(schema), encoding="utf-8")
    assert load_cremad_bundle(legacy_dir)["grouping"] is None


# --- evaluation on held-out actors -----------------------------------------------------------


def test_evaluate_heldout_reproduces_pipeline_metrics(
    trained: dict[str, Any], features_df: pd.DataFrame
) -> None:
    for key, cfg in (("six", trained["cfg6"]), ("three", trained["cfg3"])):
        bundle = trained[key]
        evaluation = evaluate_heldout_from_bundle(bundle, features_df, cfg)
        reference = bundle["metrics_summary"]["heldout_test_results"]
        assert evaluation["n_test"] == bundle["metrics_summary"]["n_samples_heldout_test"]
        assert evaluation["classes"] == bundle["classes"]
        for exp in EXPERIMENTS:
            assert evaluation["results"][exp]["confusion_matrix"] == reference[exp]["confusion_matrix"]
            assert evaluation["results"][exp]["balanced_accuracy"] == pytest.approx(
                reference[exp]["balanced_accuracy"]
            )


def test_evaluate_heldout_aggregates_six_class_probabilities_per_group(
    trained: dict[str, Any], features_df: pd.DataFrame
) -> None:
    six, cfg6 = trained["six"], trained["cfg6"]
    grouping = resolve_emotion_grouping(_grouping_cfg())
    aggregated = evaluate_heldout_from_bundle(six, features_df, cfg6, aggregate_to=grouping)
    direct = evaluate_heldout_from_bundle(trained["three"], features_df, trained["cfg3"])

    assert aggregated["classes"] == direct["classes"] == GROUP_NAMES
    np.testing.assert_array_equal(aggregated["arrays"]["y_true"], direct["arrays"]["y_true"])
    np.testing.assert_array_equal(aggregated["arrays"]["actor_ids"], direct["arrays"]["actor_ids"])
    assert aggregated["majority_baseline_accuracy"] == pytest.approx(0.5)
    assert sum(
        sum(row.values())
        for row in aggregated["emotion_to_predicted_class"]["exp_1c_early_fusion"].values()
    ) == aggregated["n_test"]

    # Independent re-computation of the early-fusion result, one clip at a time.
    to_group = _emotion_to_group()
    test_rows = features_df[
        features_df["actor_id"].isin(six["metrics_summary"]["heldout_test_actor_ids"])
    ].reset_index(drop=True)
    probs = six["early_fusion_model"].predict_proba(
        test_rows[six["feature_schema"]["early_fusion"]].to_numpy(dtype=np.float32)
    )
    manual_cm = np.zeros((3, 3), dtype=int)
    for emotion, row in zip(test_rows["emotion"], probs):
        scores = {name: 0.0 for name in GROUP_NAMES}
        for cls, p in zip(six["classes"], row):
            scores[to_group[cls]] += p
        manual_cm[GROUP_NAMES.index(to_group[emotion]), GROUP_NAMES.index(max(scores, key=scores.get))] += 1
    assert manual_cm.tolist() == aggregated["results"]["exp_1c_early_fusion"]["confusion_matrix"]


def test_balanced_prior_rule_shifts_decisions_toward_smaller_groups(
    trained: dict[str, Any], features_df: pd.DataFrame
) -> None:
    grouping = resolve_emotion_grouping(_grouping_cfg())
    kwargs = {"bundle": trained["six"], "features_df": features_df, "training_cfg": trained["cfg6"]}
    argmax_eval = evaluate_heldout_from_bundle(aggregate_to=grouping, **kwargs)
    balanced_eval = evaluate_heldout_from_bundle(
        aggregate_to=grouping, decision_rule="balanced_prior", **kwargs
    )

    assert argmax_eval["dev_class_prior"] == pytest.approx(
        {"CALM_FLAT": 0.5, "EXPRESSIVE": 1 / 6, "TENSE": 1 / 3}
    )
    expressive, calm = GROUP_NAMES.index("EXPRESSIVE"), GROUP_NAMES.index("CALM_FLAT")
    for exp in EXPERIMENTS:
        before = argmax_eval["arrays"]["y_pred"][exp]
        after = balanced_eval["arrays"]["y_pred"][exp]
        # Dividing by the prior can only add predictions for the smallest group and remove them
        # from the largest one.
        assert np.sum(after == expressive) >= np.sum(before == expressive)
        assert np.sum(after == calm) <= np.sum(before == calm)


def test_evaluate_heldout_rejects_invalid_usage(
    trained: dict[str, Any], features_df: pd.DataFrame
) -> None:
    grouping = resolve_emotion_grouping(_grouping_cfg())
    with pytest.raises(ValueError, match="decision_rule"):
        evaluate_heldout_from_bundle(
            trained["six"], features_df, trained["cfg6"], decision_rule="majority"
        )
    with pytest.raises(ValueError, match="already trained on groups"):
        evaluate_heldout_from_bundle(
            trained["three"], features_df, trained["cfg3"], aggregate_to=grouping
        )

    held_out_actor = trained["six"]["metrics_summary"]["heldout_test_actor_ids"][0]
    missing_actor_df = features_df[features_df["actor_id"] != held_out_actor]
    with pytest.raises(ValueError, match="do not reproduce"):
        evaluate_heldout_from_bundle(trained["six"], missing_actor_df, trained["cfg6"])


# --- actor bootstrap -------------------------------------------------------------------------


def test_bootstrap_actor_ci_is_exact_for_perfect_predictions() -> None:
    y_true = np.tile(np.arange(3), 8)
    actors = np.repeat(np.arange(4), 6)
    out = bootstrap_actor_ci(y_true, y_true, actors, n_classes=3, y_pred_other=y_true, n_boot=200)
    for metric in ("accuracy", "balanced_accuracy", "macro_f1"):
        assert out["point"][metric] == 1.0
        assert out["ci"][metric] == [1.0, 1.0]
        assert out["diff_point"][metric] == 0.0
        assert out["diff_ci"][metric] == [0.0, 0.0]


def test_bootstrap_actor_ci_point_matches_pipeline_metrics(
    trained: dict[str, Any], features_df: pd.DataFrame
) -> None:
    evaluation = evaluate_heldout_from_bundle(trained["three"], features_df, trained["cfg3"])
    arrays = evaluation["arrays"]
    for exp in EXPERIMENTS:
        out = bootstrap_actor_ci(
            arrays["y_true"], arrays["y_pred"][exp], arrays["actor_ids"], n_classes=3, n_boot=50
        )
        reference = evaluation["results"][exp]
        for metric in ("accuracy", "balanced_accuracy", "macro_f1"):
            assert out["point"][metric] == pytest.approx(reference[metric])


def test_bootstrap_actor_ci_is_deterministic_and_paired() -> None:
    rng = np.random.default_rng(3)
    y_true = rng.integers(0, 3, size=120)
    actors = np.repeat(np.arange(10), 12)
    pred_a = np.where(rng.random(120) < 0.8, y_true, rng.integers(0, 3, size=120))
    pred_b = np.where(rng.random(120) < 0.6, y_true, rng.integers(0, 3, size=120))

    first = bootstrap_actor_ci(y_true, pred_a, actors, 3, y_pred_other=pred_b, n_boot=300, seed=5)
    again = bootstrap_actor_ci(y_true, pred_a, actors, 3, y_pred_other=pred_b, n_boot=300, seed=5)
    assert first == again

    for metric in ("accuracy", "balanced_accuracy", "macro_f1"):
        assert first["diff_point"][metric] == pytest.approx(
            first["point"][metric] - first["point_other"][metric]
        )
        low, high = first["diff_ci"][metric]
        assert low <= high


def test_bootstrap_actor_ci_validates_inputs() -> None:
    y = np.array([0, 1, 0, 1])
    with pytest.raises(ValueError, match="at least two actors"):
        bootstrap_actor_ci(y, y, np.array(["a"] * 4), n_classes=2)
    with pytest.raises(ValueError, match="same length"):
        bootstrap_actor_ci(y, y[:3], np.array(["a", "a", "b", "b"]), n_classes=2)
    with pytest.raises(ValueError, match="same length"):
        bootstrap_actor_ci(y, y, np.array(["a", "a", "b", "b"]), n_classes=2, y_pred_other=y[:2])
