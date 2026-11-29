import pandas as pd

v = pd.read_csv("dashboard/tables/validation_predictions.csv")
v["abs_err"] = (v["actual"] - v["forecast"]).abs()
v["inside_cal"] = v["actual"].between(v["lo80"], v["hi80"])
v["inside_raw"] = v["actual"].between(v["lo80_raw"], v["hi80_raw"])

scores = (
    v.groupby(["virus", "horizon"])
    .agg(
        model_mae=("abs_err", "mean"),
        coverage_calibrated=("inside_cal", "mean"),
        coverage_raw=("inside_raw", "mean"),
        n=("actual", "size"),
    )
    .round(3)
    .reset_index()
)
scores.to_csv("dashboard/tables/backtest_scores.csv", index=False)
print(scores)