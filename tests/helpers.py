"""Synthetic data shared by the tests: clean() rows for many states, so pooled models can be fit."""

import numpy as np
import pandas as pd

from src.clean import clean
from src.states import STATE_NAMES


def synthetic_states(n_weeks: int = 140, n_states: int = 45, start: str = "2022-01-01", seed: int = 0) -> pd.DataFrame:
    """Weekly admissions with a yearly wave for n_states states."""
    rng = np.random.default_rng(seed)
    weeks = pd.date_range(start, periods=n_weeks, freq="7D")
    rows = []
    for code in list(STATE_NAMES)[:n_states]:
        level = rng.uniform(20, 200)
        for i, w in enumerate(weeks):
            value = level * (1.5 + np.sin(2 * np.pi * i / 52)) + rng.normal(0, 3)
            rows.append({
                "weekendingdate": w.strftime("%Y-%m-%dT00:00:00.000"),
                "jurisdiction": code,
                "totalconfc19newadm": str(max(value, 0.0)),
                "totalconfflunewadm": str(max(value / 2, 0.0)),
                "totalconfrsvnewadm": str(max(value / 4, 0.0)),
                "totalconfc19newadmperchosprep": "95",
                "respseason": "x",
            })
    return clean(rows)
