"""Small, reproducible classifier for 8 x 8 grayscale digits."""
from dataclasses import dataclass

import numpy as np
from PIL import Image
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


def prepare_drawing(alpha):
    """Center the ink and measure average coverage in each of 64 cells."""
    values = np.asarray(alpha)
    if (values.shape != (264 * 264,) or values.dtype.kind not in "ui"
            or values.min() < 0 or values.max() > 255):
        raise ValueError("Invalid canvas data")

    image = Image.fromarray(values.astype("uint8").reshape(264, 264))
    bounds = image.getbbox()
    if bounds is None:
        return np.zeros(64)

    ink = image.crop(bounds)
    # Keep narrow digits narrow and leave side margins on wide ones.
    width = min(5, max(1, round(8 * ink.width / ink.height)))
    centered = Image.new("L", (80, 80))
    centered.paste(ink.resize((width * 10, 80)), ((80 - width * 10) // 2, 0))
    small = centered.resize((8, 8), Image.Resampling.BOX)
    coverage = np.asarray(small).flatten() / 255
    return np.clip(np.rint(coverage * 16 * 1.25), 0, 16)
