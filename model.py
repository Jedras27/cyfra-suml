"""Small, reproducible classifier for 8 x 8 grayscale digits."""
from dataclasses import dataclass

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier


@dataclass
class Experiment:
    model: KNeighborsClassifier
    x_train: np.ndarray
    y_train: np.ndarray
    x_test: np.ndarray
    y_test: np.ndarray
    predictions: np.ndarray


def train():
    x, y = load_digits(return_X_y=True)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=42, stratify=y
    )
    model = KNeighborsClassifier(n_neighbors=3, algorithm="kd_tree")
    model.fit(x_train, y_train)
    return Experiment(model, x_train, y_train, x_test, y_test, model.predict(x_test))


def recognize(run, pixels):
    row = np.asarray(pixels, dtype=float)
    if row.shape != (64,) or not np.all((0 <= row) & (row <= 16)) or not row.any():
        raise ValueError("Oczekiwano 64 pikseli od 0 do 16 i co najmniej jednej kreski.")
    sample = row.reshape(1, 64)
    indices = run.model.kneighbors(sample, return_distance=False)[0]
    return int(run.model.predict(sample)[0]), indices
