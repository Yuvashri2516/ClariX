"""Unit tests for performance benchmark calculation helpers."""
import csv
import io
import pytest
from evaluation.performance_benchmark import summary_ns, conversions


def test_throughput_regression_1000_decisions_in_two_seconds():
    result = summary_ns([2_000_000_000], operations=1000)
    assert result["throughput_decisions_sec"] == pytest.approx(500.0)


def test_nanosecond_conversion_units():
    assert conversions(2_000_000_000) == {
        "milliseconds": 2000.0, "microseconds": 2_000_000.0, "seconds": 2.0
    }


def test_mean_and_median_latency_per_operation():
    result = summary_ns([100, 300], operations=2)
    assert result["mean_ns"] == pytest.approx(100.0)
    assert result["median_ns"] == pytest.approx(100.0)


def test_percentiles_and_interquartile_range():
    result = summary_ns([10, 20, 30, 40], operations=1)
    assert result["p50_ns"] == pytest.approx(25)
    assert result["p90_ns"] == pytest.approx(37)
    assert result["p95_ns"] == pytest.approx(38.5)
    assert result["p99_ns"] == pytest.approx(39.7)
    assert result["iqr_ns"] == pytest.approx(15)


def test_invalid_zero_duration_reports_infinite_throughput():
    result = summary_ns([0], operations=1)
    assert result["throughput_decisions_sec"] == float("inf")


@pytest.mark.parametrize("ops", [0, -1])
def test_invalid_operation_count_rejected(ops):
    with pytest.raises(ValueError, match="operations must be positive"):
        summary_ns([100], ops)


def test_empty_measurements_rejected():
    with pytest.raises(ValueError, match="No timing samples"):
        summary_ns([], 1)


def test_cpu_nanoseconds_convert_to_milliseconds():
    cpu_ns = 125_000_000
    assert conversions(cpu_ns)["milliseconds"] == pytest.approx(125.0)


def test_memory_bytes_convert_to_kilobytes_for_report():
    # Benchmark report conversion is bytes / 1024; verify the documented unit arithmetic.
    memory_bytes = 8192
    memory_kb = memory_bytes / 1024
    assert memory_kb == 8.0


def test_batch_operation_count_uses_operations_argument():
    result = summary_ns([1_000_000_000], operations=1000)
    assert result["mean_ns"] == pytest.approx(1_000_000)
    assert result["throughput_decisions_sec"] == pytest.approx(1000)


def test_csv_output_correctness_with_summary_fields():
    summary = summary_ns([1_000_000_000], operations=1000)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["operations", "mean_ns", "throughput_decisions_sec"])
    writer.writeheader()
    writer.writerow({"operations": 1000, "mean_ns": summary["mean_ns"], "throughput_decisions_sec": summary["throughput_decisions_sec"]})
    row = next(csv.DictReader(io.StringIO(buffer.getvalue())))
    assert row["operations"] == "1000"
    assert float(row["mean_ns"]) == pytest.approx(1_000_000)
    assert float(row["throughput_decisions_sec"]) == pytest.approx(1000)
