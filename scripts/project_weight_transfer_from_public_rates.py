import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODEL_RESULTS = ROOT / "tflm_project/results_v1/matched_w4_w6_w8/matched_w4_w6_w8_results.json"
TASK_QAT_RESULTS = ROOT / "tflm_project/results_v1/task_qat_w4_w6_w8/task_qat_w4_w6_w8_results.json"
BRIDGE_RESULTS = ROOT / "results/cross_board_transfer_measurements.json"
OUTPUT = ROOT / "results/cross_board_weight_transfer_projection.json"


def main():
    models = [
        {
            "model_variant": "Archived MobileNetV1 1,000-class checkpoint",
            "path": MODEL_RESULTS,
            "results": json.loads(MODEL_RESULTS.read_text())["results"],
            "weight_key": "packed_payload_bytes",
        },
        {
            "model_variant": "Task-specific MobileNetV1 ten-class QAT model",
            "path": TASK_QAT_RESULTS,
            "results": json.loads(TASK_QAT_RESULTS.read_text())["results"],
            "weight_key": "packed_weight_bytes",
        },
    ]
    bridges = json.loads(BRIDGE_RESULTS.read_text())
    rows = []
    for board in bridges["boards"]:
        rate = board["cpu_to_fpga"]["throughput_mb_s"]
        for model in models:
            for item in model["results"]:
                payload = item[model["weight_key"]]
                seconds = payload / (rate * 1_000_000)
                rows.append({
                    "model_variant": model["model_variant"],
                    "model_results": str(model["path"].relative_to(ROOT)),
                    "board": board["board"],
                    "bridge": board["bridge"],
                    "format": f"W{item['weight_bits']}A8",
                    "weight_payload_bytes": payload,
                    "measured_cpu_to_fpga_mb_s": rate,
                    "one_way_weight_transfer_seconds_estimate": seconds,
                    "one_way_weight_transfer_milliseconds_estimate": seconds * 1000,
                    "exceeds_measured_2mib_payload": payload > bridges["payload_bytes"],
                })
    result = {
        "label": "Projection using published empirical large-payload throughput; not a new board measurement",
        "model_results": str(MODEL_RESULTS.relative_to(ROOT)),
        "task_qat_model_results": str(TASK_QAT_RESULTS.relative_to(ROOT)),
        "bridge_measurements": str(BRIDGE_RESULTS.relative_to(ROOT)),
        "conversion": "time = packed weight payload bytes / (measured MB/s * 1,000,000)",
        "assumptions": [
            "Transfer is one-way CPU-to-FPGA and moves only packed convolution and classifier weights.",
            "The entire payload is transferred once; setup, per-layer register writes, compute, cache maintenance, returned tensors, synchronization, and power are excluded.",
            "The published throughput was measured at 2 MiB. Larger model payload estimates extrapolate the large-payload rate.",
            "The Cyclone V measurement configuration uses 256 KiB FPGA on-chip RAM, so the full model projection represents streaming/copy traffic, not a model resident in that RAM.",
            "The EOS S3 has much less fabric RAM and no measured transfer rate in this calculation; these A9-board projections do not estimate EOS S3 latency.",
        ],
        "results": rows,
    }
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(OUTPUT.relative_to(ROOT)), "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
