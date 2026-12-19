"""
UCI HAR Dataset downloader and loader.
Downloads the standard UCI Human Activity Recognition dataset (561 features, 6 classes,
7,352 training vectors and 2,947 test vectors) and returns numpy arrays.
"""

from __future__ import annotations

import io
import os
import urllib.request
import zipfile
from pathlib import Path
from typing import Tuple

import numpy as np

UCI_HAR_URLS = [
    "https://archive.ics.uci.edu/ml/machine-learning-databases/00240/UCI%20HAR%20Dataset.zip",
    "https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip",
]

ACTIVITY_LABELS = [
    "WALKING",
    "WALKING_UPSTAIRS",
    "WALKING_DOWNSTAIRS",
    "SITTING",
    "STANDING",
    "LAYING",
]


def _extract_uci_har(data_dir: Path, zip_bytes: bytes) -> Path:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
        if any(n.endswith("UCI HAR Dataset.zip") for n in names):
            inner_name = next(n for n in names if n.endswith("UCI HAR Dataset.zip"))
            inner_bytes = zf.read(inner_name)
            with zipfile.ZipFile(io.BytesIO(inner_bytes)) as inner_zf:
                inner_zf.extractall(data_dir)
        else:
            zf.extractall(data_dir)
    dataset_root = data_dir / "UCI HAR Dataset"
    if not dataset_root.exists():
        raise RuntimeError(f"Expected 'UCI HAR Dataset' under {data_dir}, found {list(data_dir.iterdir())}")
    return dataset_root


def ensure_uci_har(data_dir: Path | str = Path("golden/data")) -> Path:
    data_dir = Path(data_dir)
    dataset_root = data_dir / "UCI HAR Dataset"
    req_files = [
        dataset_root / "train" / "X_train.txt",
        dataset_root / "train" / "y_train.txt",
        dataset_root / "test" / "X_test.txt",
        dataset_root / "test" / "y_test.txt",
    ]
    if all(p.exists() for p in req_files):
        return dataset_root

    data_dir.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for url in UCI_HAR_URLS:
        try:
            print(f"[dataset] Downloading UCI HAR from {url} ...")
            req = urllib.request.Request(url, headers={"User-Agent": "ps4-bitserial/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw = resp.read()
            return _extract_uci_har(data_dir, raw)
        except Exception as exc:  # noqa: BLE001
            print(f"[dataset] Failed {url}: {exc}")
            last_err = exc
    raise RuntimeError(f"Could not download UCI HAR dataset: {last_err}")


def load_uci_har(
    data_dir: Path | str = Path("golden/data"),
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    root = ensure_uci_har(data_dir)
    x_train = np.loadtxt(root / "train" / "X_train.txt", dtype=np.float32)
    y_train = np.loadtxt(root / "train" / "y_train.txt", dtype=np.int64) - 1
    x_test = np.loadtxt(root / "test" / "X_test.txt", dtype=np.float32)
    y_test = np.loadtxt(root / "test" / "y_test.txt", dtype=np.int64) - 1

    assert x_train.shape == (7352, 561), f"Unexpected X_train shape {x_train.shape}"
    assert x_test.shape == (2947, 561), f"Unexpected X_test shape {x_test.shape}"
    assert y_train.min() == 0 and y_train.max() == 5
    assert y_test.min() == 0 and y_test.max() == 5
    return x_train, y_train, x_test, y_test
