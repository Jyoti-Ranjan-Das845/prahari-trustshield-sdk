from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

from .schema import (
    ANOMALY_BUCKETS,
    BEHAVIOR_FAMILIES,
    CONFIDENCE_BUCKETS,
    DELTA_TIME_BUCKETS,
    FLOW_FAMILIES,
    REASON_CODES,
    SEMANTIC_FAMILIES,
)
from .utils import bucket_delta_ms, classification_metrics, json_dumps, json_loads


STREAM_FIELDS = [
    "behavior_family",
    "flow_family",
    "semantic_family",
    "delta_time_bucket",
    "anomaly_score_bucket",
    "confidence_bucket",
    "reason_code",
]


FIELD_VALUES = {
    "behavior_family": BEHAVIOR_FAMILIES,
    "flow_family": FLOW_FAMILIES,
    "semantic_family": SEMANTIC_FAMILIES,
    "delta_time_bucket": DELTA_TIME_BUCKETS,
    "anomaly_score_bucket": ANOMALY_BUCKETS,
    "confidence_bucket": CONFIDENCE_BUCKETS,
    "reason_code": REASON_CODES,
}


def _index_maps() -> dict[str, dict[str, int]]:
    return {field: {value: idx for idx, value in enumerate(values)} for field, values in FIELD_VALUES.items()}


class TokenSequenceDataset(Dataset):
    def __init__(self, sequences: list[list[dict]], max_len: int, maps: dict[str, dict[str, int]]) -> None:
        self.samples = [seq[-max_len:] for seq in sequences if len(seq) >= 2]
        self.max_len = max_len
        self.maps = maps

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        seq = self.samples[idx]
        encoded = []
        for token in seq:
            encoded.append([self.maps[field].get(str(token.get(field)), 0) for field in STREAM_FIELDS])
        arr = np.asarray(encoded, dtype=np.int64)
        x = arr[:-1]
        y = arr[1:]
        length = min(len(x), self.max_len - 1)
        padded_x = np.zeros((self.max_len - 1, len(STREAM_FIELDS)), dtype=np.int64)
        padded_y = np.full((self.max_len - 1, len(STREAM_FIELDS)), -100, dtype=np.int64)
        padded_x[:length] = x[-length:]
        padded_y[:length] = y[-length:]
        mask = np.zeros((self.max_len - 1,), dtype=np.bool_)
        mask[:length] = True
        return torch.from_numpy(padded_x), torch.from_numpy(padded_y), torch.from_numpy(mask)


class CausalNextEventTransformer(nn.Module):
    def __init__(
        self,
        max_len: int = 64,
        d_model: int = 128,
        heads: int = 4,
        layers: int = 4,
        ffn_dim: int = 256,
        dropout: float = 0.10,
        field_values: dict[str, list[str]] | None = None,
    ) -> None:
        super().__init__()
        self.max_len = max_len
        self.field_values = field_values or FIELD_VALUES
        self.embeddings = nn.ModuleDict(
            {field: nn.Embedding(len(self.field_values[field]), d_model) for field in STREAM_FIELDS}
        )
        self.position = nn.Embedding(max_len, d_model)
        layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=heads,
            dim_feedforward=ffn_dim,
            dropout=dropout,
            batch_first=True,
            activation="gelu",
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers=layers)
        self.heads = nn.ModuleDict({field: nn.Linear(d_model, len(self.field_values[field])) for field in STREAM_FIELDS})

    def forward(self, x: torch.Tensor, valid_mask: torch.Tensor | None = None) -> dict[str, torch.Tensor]:
        batch, seq_len, _ = x.shape
        h = 0
        for idx, field in enumerate(STREAM_FIELDS):
            h = h + self.embeddings[field](x[:, :, idx])
        pos = torch.arange(seq_len, device=x.device).unsqueeze(0).expand(batch, -1)
        h = h + self.position(pos)
        causal_mask = torch.triu(torch.ones(seq_len, seq_len, device=x.device, dtype=torch.bool), diagonal=1)
        padding_mask = None if valid_mask is None else ~valid_mask.bool()
        h = self.encoder(h, mask=causal_mask, src_key_padding_mask=padding_mask)
        return {field: head(h) for field, head in self.heads.items()}


def multi_head_loss(logits: dict[str, torch.Tensor], targets: torch.Tensor) -> torch.Tensor:
    weights = {
        "behavior_family": 0.30,
        "semantic_family": 0.20,
        "delta_time_bucket": 0.15,
        "reason_code": 0.10,
        "anomaly_score_bucket": 0.15,
        "confidence_bucket": 0.10,
        "flow_family": 0.10,
    }
    loss = torch.tensor(0.0, device=targets.device)
    for idx, field in enumerate(STREAM_FIELDS):
        field_logits = logits[field].reshape(-1, logits[field].shape[-1])
        field_targets = targets[:, :, idx].reshape(-1)
        loss = loss + weights.get(field, 0.1) * nn.functional.cross_entropy(field_logits, field_targets, ignore_index=-100)
    return loss


def stream_state(token: dict[str, Any]) -> str:
    return ".".join(
        [
            str(token.get("flow_family", "unknown_flow")),
            str(token.get("semantic_family", "unknown_semantic")),
            str(token.get("behavior_family", "typing_rhythm")),
            str(token.get("anomaly_score_bucket", "b0_0_01")),
            str(token.get("delta_time_bucket", "instant_0_1s")),
        ]
    )


def token_from_evidence(row: pd.Series, prev_end_ms: float | None) -> dict:
    reasons = json_loads(row["reason_codes"])
    if not isinstance(reasons, list):
        reasons = ["OTHER"]
    reason = str(reasons[0] if reasons else "none")
    if reason not in REASON_CODES:
        reason = "OTHER"
    delta = 0.0 if prev_end_ms is None else max(float(row["segment_start_ms"]) - prev_end_ms, 0.0)
    return {
        "t_delta_ms": delta,
        "behavior_family": str(row["behavior_family"]),
        "flow_family": str(row["flow_family"]),
        "semantic_family": str(row["semantic_family"]),
        "anomaly_score": float(row["anomaly_score"]),
        "anomaly_score_bucket": str(row["anomaly_score_bucket"]),
        "confidence": float(row["confidence"]),
        "confidence_bucket": str(row["confidence_bucket"]),
        "delta_time_bucket": bucket_delta_ms(delta),
        "reason_code": reason,
        "reason_code_ids": reasons,
    }


def build_behavior_streams(evidence: pd.DataFrame) -> pd.DataFrame:
    rows = []
    group_cols = ["source_dataset", "source_user_id", "source_session_id"]
    for (dataset, user_id, session_id), group in evidence.sort_values("segment_start_ms").groupby(group_cols):
        tokens = []
        prev_end = None
        for _, row in group.iterrows():
            token = token_from_evidence(row, prev_end)
            prev_end = float(row["segment_end_ms"])
            tokens.append(token)
        label = "normal"
        if (group["label_type"] != "normal").any():
            label = str(group[group["label_type"] != "normal"]["label_type"].iloc[0])
        rows.append(
            {
                "source_dataset": dataset,
                "source_user_id": user_id,
                "source_session_id": session_id,
                "stream_id": f"{dataset}_{user_id}_{session_id}",
                "stream_start_ms": float(group["segment_start_ms"].min()),
                "stream_end_ms": float(group["segment_end_ms"].max()),
                "ordered_tokens_json": json_dumps(tokens),
                "stream_label": label,
                "scenario_type": label,
                "source_split": str(group["source_split"].iloc[0]),
            }
        )
    return pd.DataFrame(rows)


@dataclass
class MarkovFallback:
    transition_counts: dict[str, Counter]
    state_counts: Counter
    train_scores: np.ndarray

    def score(self, tokens: list[dict]) -> tuple[float, list[str]]:
        if len(tokens) < 2:
            return 0.0, ["short_stream"]
        nlls = []
        reasons = []
        vocab = max(len(self.state_counts), 1)
        for a, b in zip(tokens, tokens[1:]):
            current = stream_state(a)
            nxt = stream_state(b)
            count = self.transition_counts.get(current, Counter()).get(nxt, 0)
            total = max(sum(self.transition_counts.get(current, Counter()).values()), 0)
            prob = (count + 1.0) / (total + vocab)
            nll = -math.log(prob)
            nlls.append(nll)
            if count == 0:
                reasons.append("rare_transition")
        raw = float(max(nlls) if nlls else 0.0)
        if self.train_scores.size:
            risk = float(np.searchsorted(np.sort(self.train_scores), raw, side="right") / self.train_scores.size)
        else:
            risk = min(raw / 10.0, 1.0)
        return risk, list(dict.fromkeys(reasons))[:5]


class StreamDetector:
    def __init__(self, max_context_length: int = 64, seed: int = 20260628) -> None:
        self.max_context_length = max_context_length
        self.seed = seed
        self.maps = _index_maps()
        self.model: CausalNextEventTransformer | None = None
        self.markov: MarkovFallback | None = None
        self.transformer_score_mean = 0.0
        self.transformer_score_std = 1.0
        self.training_history: list[dict[str, float]] = []

    def fit(self, streams: pd.DataFrame, epochs: int = 5, batch_size: int = 32, learning_rate: float = 1e-3) -> "StreamDetector":
        torch.manual_seed(self.seed)
        normal_train = streams[(streams["stream_label"] == "normal") & (streams["source_split"] == "train")]
        sequences = [json_loads(v) for v in normal_train["ordered_tokens_json"].tolist()]
        sequences = [seq for seq in sequences if len(seq) >= 2]
        self.markov = self._fit_markov(sequences)
        if len(sequences) < 20:
            return self
        dataset = TokenSequenceDataset(sequences, self.max_context_length, self.maps)
        loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)
        self.model = CausalNextEventTransformer(max_len=self.max_context_length)
        optim = torch.optim.AdamW(self.model.parameters(), lr=learning_rate, weight_decay=1e-4)
        self.model.train()
        for epoch in range(epochs):
            losses = []
            for x, y, mask in loader:
                optim.zero_grad(set_to_none=True)
                logits = self.model(x, mask)
                loss = multi_head_loss(logits, y)
                loss.backward()
                nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                optim.step()
                losses.append(float(loss.detach().cpu()))
            self.training_history.append({"epoch": float(epoch + 1), "loss": float(np.mean(losses) if losses else 0.0)})
        raw_scores = [self._transformer_raw_score(seq) for seq in sequences]
        self.transformer_score_mean = float(np.mean(raw_scores)) if raw_scores else 0.0
        self.transformer_score_std = float(max(np.std(raw_scores), 1e-6)) if raw_scores else 1.0
        return self

    def _fit_markov(self, sequences: list[list[dict]]) -> MarkovFallback:
        transitions: dict[str, Counter] = defaultdict(Counter)
        states = Counter()
        raw_scores = []
        for seq in sequences:
            for token in seq:
                states[stream_state(token)] += 1
            for a, b in zip(seq, seq[1:]):
                transitions[stream_state(a)][stream_state(b)] += 1
        fallback = MarkovFallback(dict(transitions), states, np.asarray([], dtype=float))
        raw_scores = []
        for seq in sequences:
            if len(seq) < 2:
                continue
            nlls = []
            vocab = max(len(states), 1)
            for a, b in zip(seq, seq[1:]):
                current = stream_state(a)
                nxt = stream_state(b)
                count = transitions.get(current, Counter()).get(nxt, 0)
                total = max(sum(transitions.get(current, Counter()).values()), 0)
                nlls.append(-math.log((count + 1.0) / (total + vocab)))
            raw_scores.append(max(nlls) if nlls else 0.0)
        fallback.train_scores = np.asarray(raw_scores, dtype=float)
        return fallback

    def _encode_sequence(self, seq: list[dict]) -> tuple[torch.Tensor, torch.Tensor]:
        encoded = []
        for token in seq[-self.max_context_length :]:
            encoded.append([self.maps[field].get(str(token.get(field)), 0) for field in STREAM_FIELDS])
        arr = np.asarray(encoded, dtype=np.int64)
        if len(arr) < 2:
            arr = np.concatenate([arr, arr], axis=0) if len(arr) else np.zeros((2, len(STREAM_FIELDS)), dtype=np.int64)
        x = torch.from_numpy(arr[:-1]).unsqueeze(0)
        y = torch.from_numpy(arr[1:]).unsqueeze(0)
        mask = torch.ones((1, x.shape[1]), dtype=torch.bool)
        return x, y, mask

    def _transformer_raw_score(self, seq: list[dict]) -> float:
        if self.model is None or len(seq) < 2:
            return 0.0
        self.model.eval()
        with torch.no_grad():
            x, y, mask = self._encode_sequence(seq)
            logits = self.model(x, mask)
            field_scores = []
            for idx, field in enumerate(STREAM_FIELDS):
                log_probs = nn.functional.log_softmax(logits[field], dim=-1)
                target = y[:, :, idx]
                gathered = -log_probs.gather(-1, target.unsqueeze(-1)).squeeze(-1)
                field_scores.append(gathered.cpu().numpy())
            nll = np.mean(np.stack(field_scores, axis=0), axis=0).reshape(-1)
            return float(np.max(nll) if nll.size else 0.0)

    def _rules_score(self, tokens: list[dict]) -> tuple[float, list[str]]:
        risk = 0.0
        reasons: list[str] = []
        for prev, current in zip(tokens, tokens[1:]):
            instant = current.get("delta_time_bucket") == "instant_0_1s"
            if prev.get("behavior_family") == "paste_autofill" and current.get("semantic_family") == "confirm_submit" and instant:
                risk = max(risk, 0.92)
                reasons.append("instant_submit_after_bulk_input")
            if prev.get("flow_family") == "payee_setup" and current.get("flow_family") == "payment_confirm" and current.get("delta_time_bucket") in {"instant_0_1s", "short_1_5s"}:
                risk = max(risk, 0.82)
                reasons.append("sensitive_fast_transition")
        high_count = sum(1 for token in tokens if str(token.get("anomaly_score_bucket")) in {"b6_60_80", "b7_80_100"})
        medium_count = sum(1 for token in tokens if str(token.get("anomaly_score_bucket")) in {"b5_40_60", "b6_60_80", "b7_80_100"})
        if high_count >= 2:
            risk = max(risk, 0.88)
            reasons.append("multiple_medium_anomalies")
        elif medium_count >= 4:
            risk = max(risk, 0.72)
            reasons.append("multiple_medium_anomalies")
        return risk, list(dict.fromkeys(reasons)) or ["none"]

    def score_tokens(self, tokens: list[dict]) -> dict[str, Any]:
        rule_risk, rule_reasons = self._rules_score(tokens)
        markov_risk, markov_reasons = (self.markov.score(tokens) if self.markov else (0.0, ["no_markov"]))
        raw = self._transformer_raw_score(tokens)
        z = (raw - self.transformer_score_mean) / max(self.transformer_score_std, 1e-6)
        learned_risk = float(1.0 / (1.0 + math.exp(-z / 2.0))) if self.model is not None else 0.0
        final = float(max(rule_risk, learned_risk, markov_risk * 0.85))
        reasons = list(dict.fromkeys(rule_reasons + markov_reasons))
        return {
            "stream_risk": final,
            "rule_risk": rule_risk,
            "markov_risk": markov_risk,
            "transformer_risk": learned_risk,
            "transformer_raw_score": raw,
            "reason_codes": reasons,
        }

    def score_streams(self, streams: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for _, row in streams.iterrows():
            tokens = json_loads(row["ordered_tokens_json"])
            score = self.score_tokens(tokens)
            rows.append({**row.to_dict(), **score, "reason_codes": json_dumps(score["reason_codes"])})
        return pd.DataFrame(rows)

    def evaluate(self, streams: pd.DataFrame) -> dict[str, Any]:
        scored = self.score_streams(streams[streams["source_split"].isin(["validation", "test"])])
        y_true = [0 if label == "normal" else 1 for label in scored["stream_label"].tolist()]
        y_score = [float(v) for v in scored["stream_risk"].tolist()]
        metrics = classification_metrics(y_true, y_score)
        if y_true:
            threshold = metrics.get("threshold_at_1pct_fpr")
            if not np.isfinite(threshold):
                threshold = 0.75
            preds = np.asarray(y_score) >= float(threshold)
            y = np.asarray(y_true)
            normal_count = max(int((y == 0).sum()), 1)
            attack_count = max(int((y == 1).sum()), 1)
            metrics["false_step_up_rate_at_threshold"] = float(((preds == 1) & (y == 0)).sum() / normal_count)
            metrics["attack_recall_at_threshold"] = float(((preds == 1) & (y == 1)).sum() / attack_count)
        return {"metrics": metrics, "scored_streams": scored}

    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        payload = {
            "max_context_length": self.max_context_length,
            "seed": self.seed,
            "maps": self.maps,
            "markov": self.markov,
            "transformer_score_mean": self.transformer_score_mean,
            "transformer_score_std": self.transformer_score_std,
            "training_history": self.training_history,
        }
        joblib.dump(payload, path / "stream_detector_meta.pkl")
        if self.model is not None:
            torch.save(self.model.state_dict(), path / "causal_transformer.pt")
        if self.markov is not None:
            serializable = {
                "state_counts": dict(self.markov.state_counts),
                "transition_counts": {k: dict(v) for k, v in self.markov.transition_counts.items()},
            }
            (path / "markov_transition_table.json").write_text(json.dumps(serializable, indent=2) + "\n")
        config = {
            "architecture": "rules_plus_causal_next_event_transformer",
            "layers": 4,
            "d_model": 128,
            "attention_heads": 4,
            "ffn_dim": 256,
            "dropout": 0.10,
            "max_context_length": self.max_context_length,
            "training_history": self.training_history,
            "transformer_score_mean": self.transformer_score_mean,
            "transformer_score_std": self.transformer_score_std,
        }
        (path / "causal_transformer_config.json").write_text(json.dumps(config, indent=2) + "\n")
        rules = {
            "templates": [
                "bulk_input -> instant_submit",
                "payee_setup -> payment_confirm with short delta",
                "multiple medium/high family anomalies",
            ]
        }
        (path / "rule_templates.json").write_text(json.dumps(rules, indent=2) + "\n")

    @staticmethod
    def load(path: Path) -> "StreamDetector":
        payload = joblib.load(path / "stream_detector_meta.pkl")
        detector = StreamDetector(max_context_length=payload["max_context_length"], seed=payload["seed"])
        detector.maps = payload["maps"]
        detector.markov = payload["markov"]
        detector.transformer_score_mean = payload["transformer_score_mean"]
        detector.transformer_score_std = payload["transformer_score_std"]
        detector.training_history = payload["training_history"]
        model_path = path / "causal_transformer.pt"
        if model_path.exists():
            saved_field_values = {
                field: [value for value, _ in sorted(detector.maps[field].items(), key=lambda item: item[1])]
                for field in STREAM_FIELDS
            }
            detector.model = CausalNextEventTransformer(max_len=detector.max_context_length, field_values=saved_field_values)
            detector.model.load_state_dict(torch.load(model_path, map_location="cpu"))
            detector.model.eval()
        return detector
