import pandas as pd

from src.clean import clean
from src.models import build_pool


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