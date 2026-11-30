import numpy as np
import pandas as pd

from src.clean import clean
from src.models import build_pool, predict_quantiles


def synthetic(n_weeks, jurisdiction):
    start = pd.Timestamp("2021-01-02")
    rows = []
    for i in range(n_weeks):
        rows.append({
            "weekendingdate": (start + pd.Timedelta(weeks=i)).strftime("%Y-%m-%dT00:00:00.000"),
            "jurisdiction": jurisdiction,
            "totalconfc19newadm": str(float(i + 1)),
            "totalconfflunewadm": "1",
            "totalconfrsvnewadm": "1",
            "totalconfc19newadmperchosprep": "90",
            "respseason": "x",
        })
    return clean(rows)


def test_pool_excludes_national_total():
    mi = synthetic(20, "MI")
    usa = synthetic(20, "USA")
    d = build_pool(pd.concat([mi, usa]), "covid", 1)
    assert set(d["jurisdiction"]) == {"MI"}


class Fixed:
    def __init__(self, values):
        self.values = np.asarray(values, dtype=float)

    def predict(self, X):
        return self.values


def test_quantiles_never_cross():
    # The 0.1 model predicts above the median for the second row; the output must still be ordered
    models = {0.1: Fixed([1, 5]), 0.5: Fixed([2, 3]), 0.9: Fixed([3, 4])}
    q = predict_quantiles(models, pd.DataFrame(index=[0, 1]))
    assert (np.diff(q.to_numpy(), axis=1) >= 0).all()
