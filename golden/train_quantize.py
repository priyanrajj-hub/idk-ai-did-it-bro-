"""
Float MLP training and power-of-two Quantization-Aware Training (QAT) for UCI HAR (561 -> 64 -> 6).
Produces W8A8 and W4A4 quantized parameters whose forward pass uses ONLY integer arithmetic,
power-of-two arithmetic right shifts (>> shift), ReLU, saturation, and hardware ArgMax.
"""

from __future__ import annotations

import copy
from typing import Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, TensorDataset

from bitserial_ref import QuantizedMLPParams, check_acc_bounds


class FloatMLP(nn.Module):
    def __init__(self, in_dim: int = 561, hidden_dim: int = 64, out_dim: int = 6) -> None:
        super().__init__()
        self.fc1 = nn.Linear(in_dim, hidden_dim)
        self.fc2 = nn.Linear(hidden_dim, out_dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = F.relu(self.fc1(x))
        return self.fc2(h)


def set_seed(seed: int = 42) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)


def train_float_mlp(
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
    y_test: np.ndarray,
    epochs: int = 80,
    batch_size: int = 128,
) -> Tuple[FloatMLP, float]:
    set_seed(42)
    model = FloatMLP()
    ds = TensorDataset(torch.from_numpy(x_train), torch.from_numpy(y_train))
    dl = DataLoader(ds, batch_size=batch_size, shuffle=True)

    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    for _ in range(epochs):
        model.train()
        for xb, yb in dl:
            opt.zero_grad()
            logits = model(xb)
            loss = F.cross_entropy(logits, yb)
            loss.backward()
            opt.step()
        sched.step()

    model.eval()
    with torch.no_grad():
        pred = model(torch.from_numpy(x_test)).argmax(dim=1).numpy()
    acc = float((pred == y_test).mean())
    return model, acc


def _round_ste(x: torch.Tensor) -> torch.Tensor:
    return x + (torch.round(x) - x).detach()


def _floor_ste(x: torch.Tensor) -> torch.Tensor:
    return x + (torch.floor(x) - x).detach()


def _clamp_round_ste(x: torch.Tensor, qmin: int, qmax: int) -> torch.Tensor:
    xc = torch.clamp(x, float(qmin), float(qmax))
    return xc + (torch.round(xc) - xc).detach()


class Pow2QATMLP(nn.Module):
    """
    Power-of-two QAT network whose integer evaluation (forward_int) matches hardware bit-for-bit.
    Weights/biases live in scaled real space (integer units during STE) so gradients flow cleanly.
    """

    def __init__(
        self,
        float_model: FloatMLP,
        mode_bits: int,
        x_shift_scale: int,
        e_w1: int,
        shift1: int,
        e_w2: int,
        shift2: int,
    ) -> None:
        super().__init__()
        self.mode_bits = mode_bits
        self.x_shift_scale = x_shift_scale
        self.e_w1 = e_w1
        self.shift1 = shift1
        self.e_w2 = e_w2
        self.shift2 = shift2

        self.w_min = -(1 << (mode_bits - 1))
        self.w_max = (1 << (mode_bits - 1)) - 1
        self.h_max = (1 << mode_bits) - 1
        self.out_min = -(1 << (mode_bits - 1))
        self.out_max = (1 << (mode_bits - 1)) - 1

        with torch.no_grad():
            w1_init = float_model.fc1.weight.detach() * float(1 << e_w1)
            b1_init = float_model.fc1.bias.detach() * float(1 << (x_shift_scale + e_w1))
            w2_init = float_model.fc2.weight.detach() * float(1 << e_w2)
            # Bias2 scale = (2^(x_shift_scale + e_w1 - shift1)) * 2^e_w2
            b2_exp = x_shift_scale + e_w1 - shift1 + e_w2
            b2_scale = float(2.0 ** b2_exp)
            b2_init = float_model.fc2.bias.detach() * b2_scale

        self.w1 = nn.Parameter(w1_init)
        self.b1 = nn.Parameter(b1_init)
        self.w2 = nn.Parameter(w2_init)
        self.b2 = nn.Parameter(b2_init)

    def forward(self, x_int_f: torch.Tensor) -> torch.Tensor:
        w1_q = _clamp_round_ste(self.w1, self.w_min, self.w_max)
        b1_q = _round_ste(self.b1)
        acc1 = F.linear(x_int_f, w1_q, b1_q)

        h_scaled = F.relu(acc1) / float(1 << self.shift1)
        h_clamped = torch.clamp(h_scaled, 0.0, float(self.h_max))
        h_q = _floor_ste(h_clamped)

        w2_q = _clamp_round_ste(self.w2, self.w_min, self.w_max)
        b2_q = _round_ste(self.b2)
        acc2 = F.linear(h_q, w2_q, b2_q)

        # Keep smooth gradients while softly respecting output dynamic range
        out_scaled = acc2 / float(1 << self.shift2)
        return out_scaled

    @torch.no_grad()
    def extract_params(self) -> QuantizedMLPParams:
        w1_i = torch.clamp(torch.round(self.w1), self.w_min, self.w_max).cpu().numpy().astype(np.int8)
        b1_i = torch.round(self.b1).cpu().numpy().astype(np.int32)
        w2_i = torch.clamp(torch.round(self.w2), self.w_min, self.w_max).cpu().numpy().astype(np.int8)
        b2_i = torch.round(self.b2).cpu().numpy().astype(np.int32)
        return QuantizedMLPParams(
            mode_bits=self.mode_bits,
            w1=w1_i,
            b1=b1_i,
            shift1=self.shift1,
            w2=w2_i,
            b2=b2_i,
            shift2=self.shift2,
            x_shift_scale=self.x_shift_scale,
        )

    @torch.no_grad()
    def forward_int(self, x_int: torch.Tensor) -> torch.Tensor:
        """Pure PyTorch integer forward pass matching RTL bit-for-bit."""
        p = self.extract_params()
        w1 = torch.from_numpy(p.w1.astype(np.int64))
        b1 = torch.from_numpy(p.b1.astype(np.int64))
        w2 = torch.from_numpy(p.w2.astype(np.int64))
        b2 = torch.from_numpy(p.b2.astype(np.int64))

        acc1 = x_int.to(torch.int64) @ w1.t() + b1
        h1 = torch.clamp(acc1, min=0) >> p.shift1
        h1 = torch.clamp(h1, 0, p.h_max)

        acc2 = h1 @ w2.t() + b2
        logits = acc2 >> p.shift2
        logits = torch.clamp(logits, p.out_min, p.out_max)
        return logits


def quantize_inputs(x_float: np.ndarray, mode_bits: int, x_shift_scale: int) -> np.ndarray:
    qmin = -(1 << (mode_bits - 1))
    qmax = (1 << (mode_bits - 1)) - 1
    scaled = np.round(x_float * float(1 << x_shift_scale))
    return np.clip(scaled, qmin, qmax).astype(np.int8)


def _calibrate_initial_shifts(
    float_model: FloatMLP,
    x_train_q: np.ndarray,
    mode_bits: int,
    x_shift_scale: int,
) -> Tuple[int, int, int, int]:
    w1_f = float_model.fc1.weight.detach().numpy()
    b1_f = float_model.fc1.bias.detach().numpy()
    w2_f = float_model.fc2.weight.detach().numpy()
    b2_f = float_model.fc2.bias.detach().numpy()

    w_max = (1 << (mode_bits - 1)) - 1
    w1_abs = max(float(np.percentile(np.abs(w1_f), 99.9)), 1e-4)
    w2_abs = max(float(np.percentile(np.abs(w2_f), 99.9)), 1e-4)

    e_w1 = max(1, int(np.floor(np.log2(w_max / w1_abs))))
    e_w2 = max(1, int(np.floor(np.log2(w_max / w2_abs))))

    w1_i = np.clip(np.round(w1_f * (1 << e_w1)), -w_max - 1, w_max).astype(np.int64)
    b1_i = np.round(b1_f * (1 << (x_shift_scale + e_w1))).astype(np.int64)
    acc1 = x_train_q.astype(np.int64) @ w1_i.T + b1_i
    h1_relu = np.maximum(acc1, 0)
    a1_p995 = max(float(np.percentile(h1_relu, 99.5)), 1.0)
    h_max = (1 << mode_bits) - 1
    shift1 = max(0, int(np.ceil(np.log2(a1_p995 / float(h_max)))))

    h1_q = np.clip(h1_relu >> shift1, 0, h_max)
    w2_i = np.clip(np.round(w2_f * (1 << e_w2)), -w_max - 1, w_max).astype(np.int64)
    b2_exp = x_shift_scale + e_w1 - shift1 + e_w2
    b2_i = np.round(b2_f * (2.0 ** b2_exp)).astype(np.int64)
    acc2 = h1_q @ w2_i.T + b2_i
    a2_p99 = max(float(np.percentile(np.abs(acc2), 99.0)), 1.0)
    out_max = w_max
    shift2 = max(0, int(np.ceil(np.log2(a2_p99 / float(out_max)))))
    return e_w1, shift1, e_w2, shift2


def train_qat_mode(
    float_model: FloatMLP,
    x_train: np.ndarray,
    y_train: np.ndarray,
    mode_bits: int,
    x_shift_scale: int,
    epochs: int = 80,
    lr: float = 0.08,
) -> Tuple[QuantizedMLPParams, Pow2QATMLP, float]:
    """
    Train QAT model for a given bit width (8 or 4) using a held-out 10% validation split
    from X_train (never peeking at X_test for checkpoint selection).
    """
    set_seed(100 + mode_bits)
    n_total = len(x_train)
    perm = np.random.permutation(n_total)
    n_val = max(1, int(0.1 * n_total))
    val_idx, tr_idx = perm[:n_val], perm[n_val:]

    x_train_q = quantize_inputs(x_train, mode_bits, x_shift_scale)
    e_w1, shift1, e_w2, shift2 = _calibrate_initial_shifts(
        float_model, x_train_q[tr_idx], mode_bits, x_shift_scale
    )

    best_val_acc = -1.0
    best_model: Pow2QATMLP | None = None

    # Sweep small +/-1 around calibrated shift2 for optimal saturation headroom without peeking test
    shift2_candidates = sorted(set([max(0, shift2 - 1), shift2, shift2 + 1]))

    for s2_try in shift2_candidates:
        qat = Pow2QATMLP(
            float_model,
            mode_bits=mode_bits,
            x_shift_scale=x_shift_scale,
            e_w1=e_w1,
            shift1=shift1,
            e_w2=e_w2,
            shift2=s2_try,
        )
        ds = TensorDataset(
            torch.from_numpy(x_train_q[tr_idx].astype(np.float32)),
            torch.from_numpy(y_train[tr_idx]),
        )
        dl = DataLoader(ds, batch_size=128, shuffle=True)

        # In integer space, weights span [-128,127] or [-8,7], so lr ~ 0.08 (8b) / 0.04 (4b)
        step_lr = lr if mode_bits == 8 else lr * 0.4
        opt = torch.optim.Adam(qat.parameters(), lr=step_lr)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

        x_val_i = torch.from_numpy(x_train_q[val_idx].astype(np.int64))
        y_val_np = y_train[val_idx]

        for _ in range(epochs):
            qat.train()
            for xb, yb in dl:
                opt.zero_grad()
                logits_scaled = qat(xb)
                # Penalize extreme pre-saturation outliers gently in 4-bit so argmax has fewer ties
                loss = F.cross_entropy(logits_scaled, yb)
                if mode_bits == 4:
                    overflow_pen = torch.mean(F.relu(torch.abs(logits_scaled) - 6.5) ** 2)
                    loss = loss + 0.05 * overflow_pen
                loss.backward()
                opt.step()
                with torch.no_grad():
                    qat.w1.clamp_(float(qat.w_min - 0.5), float(qat.w_max + 0.5))
                    qat.w2.clamp_(float(qat.w_min - 0.5), float(qat.w_max + 0.5))
            sched.step()

            qat.eval()
            val_logits = qat.forward_int(x_val_i).numpy()
            val_acc = float((np.argmax(val_logits, axis=1) == y_val_np).mean())
            if val_acc > best_val_acc:
                params_cand = qat.extract_params()
                try:
                    # Ensure training/val activations and biases stay safely inside 26-bit signed bounds
                    acc1_chk = x_train_q.astype(np.int64) @ params_cand.w1.astype(np.int64).T + params_cand.b1.astype(np.int64)
                    check_acc_bounds(acc1_chk, "train_acc1")
                    h1_chk = np.clip(np.maximum(acc1_chk, 0) >> params_cand.shift1, 0, params_cand.h_max)
                    acc2_chk = h1_chk @ params_cand.w2.astype(np.int64).T + params_cand.b2.astype(np.int64)
                    check_acc_bounds(acc2_chk, "train_acc2")
                    best_val_acc = val_acc
                    best_model = copy.deepcopy(qat)
                except OverflowError:
                    pass

    assert best_model is not None, f"Failed to find valid QAT checkpoint for {mode_bits}-bit"
    return best_model.extract_params(), best_model, best_val_acc
