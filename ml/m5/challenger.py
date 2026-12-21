"""Local-only verification of the pinned development challenger. No input paths or network API."""

import hashlib
import json
import os
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from backend.app.forecast_engine import CHALLENGER, EngineFailure, ForecastEngine, Projection


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "ml/artifacts/m5-final/development-v1"
DEVELOPMENT = ROOT / "data/processed/m5-pipeline-diverse/prepared/development/sales.parquet"
MANIFEST_SHA256 = "9454342292561f929c13a7e06c239c80e5a9d237a59870c3ce5682156ca21164"


def require_research():
    if (os.environ.get("ENVIRONMENT") not in {"research", "test"}
            or os.environ.get("STOCKPILOT_M5_RESEARCH") != "1"):
        raise EngineFailure("research_disabled")


def _read(path: Path, limit: int) -> bytes:
    if path.resolve() != path:
        raise EngineFailure("artifact_alias")
    if not path.is_file():
        raise EngineFailure("artifact_missing")
    with path.open("rb") as stream:
        content = stream.read(limit + 1)
    if len(content) > limit:
        raise EngineFailure("artifact_size")
    return content


def _package_snapshot(destination: Path) -> dict:
    """Copy only pinned files into a private directory, then load the verified copy."""
    require_research()
    raw = _read(PACKAGE / "manifest.json", 512 * 1024)
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise EngineFailure("manifest_checksum")
    manifest = json.loads(raw)
    (destination / "manifest.json").write_bytes(raw)
    sidecar = _read(PACKAGE / "manifest.sha256", 128)
    if sidecar.strip() != MANIFEST_SHA256.encode():
        raise EngineFailure("manifest_checksum")
    (destination / "manifest.sha256").write_bytes(sidecar)
    for name, spec in manifest["artifacts"].items():
        content = _read(PACKAGE / name, spec["size_bytes"])
        if hashlib.sha256(content).hexdigest() != spec["sha256"]:
            raise EngineFailure("artifact_checksum")
        target = destination / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(content)
    return manifest


class ResearchChallenger:
    """The only input is an identity from the verified development fixture."""
    model = CHALLENGER

    def __init__(self):
        require_research()
        from ml.m5 import final_inference as offline
        import pyarrow as pa
        import pyarrow.parquet as pq

        with TemporaryDirectory(prefix="stockpilot-research-") as directory:
            snapshot = Path(directory)
            manifest = _package_snapshot(snapshot)
            if manifest["environment"] != offline.environment():
                raise EngineFailure("runtime_incompatible")
            if manifest["feature_schema"] != offline.feature_contract():
                raise EngineFailure("feature_schema_mismatch")
            if (offline.MODEL_ID, offline.MODEL_VERSION, offline.DEFAULT_HORIZON) != (
                    self.model.identifier, self.model.version, self.model.horizon):
                raise EngineFailure("model_incompatible")
            start = perf_counter()
            try:
                self._loaded = offline.load_model(snapshot, MANIFEST_SHA256)
            except offline.DatasetError as exc:
                raise EngineFailure("model_incompatible") from exc
            self.verified_load_ms = (perf_counter() - start) * 1000
            self.reference = pq.read_table(snapshot / "verification_predictions.parquet", use_threads=False)
        spec = manifest["dataset_fingerprints"]["prepared/development/sales.parquet"]
        content = _read(DEVELOPMENT, spec["size_bytes"])
        if hashlib.sha256(content).hexdigest() != spec["sha256"]:
            raise EngineFailure("fixture_checksum")
        history = pq.read_table(pa.BufferReader(content), use_threads=False,
                                columns=[*offline.CATEGORICAL_COLUMNS, "date", "units_sold", "sell_price"])
        self._days = manifest["training"]["history_days"]
        self.series = tuple(sorted(self._loaded.identities))
        if len(history) != len(self.series) * self._days:
            raise EngineFailure("incomplete_history")
        self._history = history.sort_by([("series_id", "ascending"), ("date", "ascending")])
        self.model_bytes = manifest["artifacts"][offline.MODEL_FILE]["size_bytes"]

    def predict(self, data: str) -> Projection:
        require_research()
        from ml.m5 import final_inference as offline

        if not isinstance(data, str) or data not in self._loaded.identities:
            raise EngineFailure("unseen_series_identity")
        group = self._history.slice(self.series.index(data) * self._days, self._days)
        identity = self._loaded.identities[data]
        for name, expected in zip(offline.CATEGORICAL_COLUMNS, identity, strict=True):
            if group[name].to_pylist() != [expected] * self._days:
                raise EngineFailure("incompatible_series_metadata")
        try:
            observations = tuple(offline.Observation(day, quantity, price) for day, quantity, price in zip(
                group["date"].to_pylist(), group["units_sold"].to_pylist(), group["sell_price"].to_pylist(), strict=True))
            context = offline.ForecastContext(*identity, self._loaded.cutoff, self._days, observations)
            result = offline.forecast(context, self._loaded, strategy="direct")
        except (offline.DatasetError, ValueError, OverflowError) as exc:
            raise EngineFailure("invalid_history_or_prediction") from exc
        if result["status"] != "ok":
            # Phase 7 may return a labeled baseline fallback. Never forward its rows.
            raise EngineFailure(result["reason"] or "native_prediction_failed")
        rows = result["predictions"]
        projection = Projection(self.model, context.forecast_origin, tuple(row["predicted_units"] for row in rows))
        for row, (day, step, _) in zip(rows, projection.targets(), strict=True):
            if (row["strategy"] != "direct" or row["model_id"] != self.model.identifier
                    or row["model_version"] != self.model.version or row["series_id"] != data
                    or row["date"] != day.isoformat() or row["horizon_step"] != step
                    or row["forecast_origin"] != context.forecast_origin.isoformat()):
                raise EngineFailure("prediction_contract_mismatch")
        return projection


def verify(engine: ForecastEngine[str], series: tuple[str, ...], reference) -> list[float]:
    rows = reference.to_pylist()
    if len(rows) != len(series) * engine.model.horizon:
        raise EngineFailure("reference_length")
    expected = {(r["series_id"], r["horizon_step"]): r for r in rows}
    times = []
    for identity in series:
        start = perf_counter()
        projection = engine.predict(identity)
        times.append((perf_counter() - start) * 1000)
        for day, step, value in projection.targets():
            row = expected.get((identity, step))
            if (not row or row["forecast_origin"] != projection.origin or row["date"] != day
                    or row["prediction"] != value or row["model_version"] != projection.model.version
                    or row["model"] != projection.model.identifier):
                raise EngineFailure("reference_mismatch")
    return times


def benchmark():
    require_research()
    from ml.m5.search_trials import rss_mib

    loads, verified_loads, times = [], [], []
    for _ in range(2):
        start = perf_counter()
        engine = ResearchChallenger()
        loads.append((perf_counter() - start) * 1000)
        verified_loads.append(engine.verified_load_ms)
        times.extend(verify(engine, engine.series, engine.reference))
        count, size = len(engine.series), engine.model_bytes
        del engine
    return {"model_id": CHALLENGER.identifier, "version": CHALLENGER.version, "status": "verified",
            "series_per_run": count, "horizon": CHALLENGER.horizon, "native_bytes": size,
            "adapter_load_ms": loads, "verified_native_load_ms": verified_loads,
            "median_series_ms": median(times), "peak_rss_mib": rss_mib()}


if __name__ == "__main__":
    try:
        if len(sys.argv) != 1:
            raise EngineFailure("unsupported_arguments")
        print(json.dumps(benchmark(), allow_nan=False))
    except (EngineFailure, OSError, ImportError, ValueError) as exc:
        print(json.dumps({"status": "unavailable", "reason": exc.reason if isinstance(exc, EngineFailure)
                          else "research_runtime_unavailable"}))
        sys.exit(2)
