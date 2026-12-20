"""Estimate service duration from completed visits only. Timestamps use local PK time."""

from statistics import median
from math import sin, cos, pi
import numpy as np


def features(dt):
    phase = (dt.hour + dt.minute / 60) * pi / 12
    return [1, sin(phase), cos(phase), float(dt.weekday() >= 5)]


def fit(rows):
    x = np.array([features(dt) for dt, _ in rows])
    y = np.array([v for _, v in rows])
    weights = np.linalg.solve(x.T @ x + np.diag([0.0, 2.0, 2.0, 2.0]), x.T @ y)
    return lambda at: float(np.clip(np.dot(features(at), weights), 1, 120))


def predict(rows, at, default):
    data = sorted((dt, v) for dt, v in rows if dt <= at and 1 <= v <= 120)[-200:]
    n = len(data)
    base = median([v for _, v in data[-20:]]) if n >= 5 else default
    result = dict(
        method="median" if n >= 5 else "default",
        minutes=base,
        n=n,
        mae=None,
        baseline=None,
    )
    if n < 30:
        return result
    cut = int(n * 0.8)
    train, test = data[:cut], data[cut:]
    fixed = median([v for _, v in train[-20:]])
    model = fit(train)
    errors = [abs(model(dt) - v) for dt, v in test]
    mae = sum(errors) / len(test)
    baseline = sum(abs(fixed - v) for _, v in test) / len(test)
    result.update(mae=mae, baseline=baseline)
    if mae < baseline:
        result.update(method="regression", minutes=fit(data)(at))
    return result
