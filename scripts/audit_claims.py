import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def contains_all(text, values):
    normalized_text = " ".join(text.split())
    return all(" ".join(value.split()) in normalized_text for value in values)


def main():
    readme = (ROOT / "README.md").read_text(errors="replace")
    claims = (ROOT / "docs/CLAIMS.md").read_text(errors="replace")
    legacy_model_path = ROOT / "tflm_project/results_v1/matched_w4_w6_w8/matched_w4_w6_w8_results.json"
    qat_model_path = ROOT / "tflm_project/results_v1/task_qat_w4_w6_w8/task_qat_w4_w6_w8_results.json"
    qat_manifest_path = ROOT / "tflm_project/results_v1/task_qat_w4_w6_w8/task_qat_run_manifest.json"
    bridge_path = ROOT / "results/cross_board_transfer_measurements.json"
    projection_path = ROOT / "results/cross_board_weight_transfer_projection.json"
    renode_path = ROOT / "results/zynq_renode.json"
    cpu_fpga_path = ROOT / "results/zynq_cpu_fpga_instruction_counts.json"
    cpu_w6_fpga_w6_path = ROOT / "results/zynq_cpu_w6_vs_fpga_w6.json"
    affine_mac_path = ROOT / "results/affine_int6_mac_validation.json"
    affine_package_path = ROOT / "results/affine_w6_package_validation.json"
    legacy_model = json.loads(legacy_model_path.read_text())
    qat_model = json.loads(qat_model_path.read_text())
    qat_manifest = json.loads(qat_manifest_path.read_text())
    bridges = json.loads(bridge_path.read_text())
    projections = json.loads(projection_path.read_text())
    renode = json.loads(renode_path.read_text())
    cpu_fpga = json.loads(cpu_fpga_path.read_text())
    cpu_w6_fpga_w6 = json.loads(cpu_w6_fpga_w6_path.read_text())
    affine_mac = json.loads(affine_mac_path.read_text())
    affine_package = json.loads(affine_package_path.read_text())
    checks = []

    qat_values = []
    for item in qat_model["results"]:
        accuracy = item["qat_test_top1_after_pack_roundtrip"]
        correct = round(accuracy * item["independent_test_images"])
        qat_values.extend([
            f"{item['packed_weight_bytes']:,}",
            f"{accuracy:.1%} ({correct:,}/1,000)",
        ])
    qat_values.extend([
        "2.5 MB",
        "selected after seeing these results",
        "task_qat_run_manifest.json",
        "does not establish MCU/FPGA latency, power, energy",
    ])
    checks.append({
        "check": "task-specific QAT metrics and limits match the model artifact",
        "status": "PASS" if contains_all(readme, qat_values) else "FAIL",
    })

    legacy_values = [
        "Restricting argmax to those ten classes fixes the task metric",
        "post-training quality loss remained substantial",
        "post-training quality loss remained substantial",
    ]
    legacy_correct = [item["imagenette_validation_correct"] for item in legacy_model["results"]]
    legacy_examples = legacy_model["results"][0]["imagenette_validation_examples"]
    legacy_values.extend(f"{correct / legacy_examples:.1%}" for correct in legacy_correct)
    legacy_values.extend(
        f"{item['closed_set_top1_accuracy']:.1%} ({item['closed_set_correct']:,}/1,000)"
        for item in legacy_model["results"]
    )
    legacy_values.append(
        f"{legacy_model['validation']['fp32_closed_set_top1_accuracy']:.1%} "
        f"({legacy_model['validation']['fp32_closed_set_correct']:,}/1,000)"
    )
    checks.append({
        "check": "legacy post-training scores are identified and corrected for the closed-set task",
        "status": "PASS" if contains_all(readme, legacy_values) else "FAIL",
    })

    manifest_digest = hashlib.sha256(qat_manifest_path.read_bytes()).hexdigest()
    split_counts = {name: len(records) for name, records in qat_manifest["records"].items()}
    manifest_valid = (
        qat_model["run_manifest"] == qat_manifest_path.name
        and qat_model["run_manifest_sha256"] == manifest_digest
        and all(split_counts[name] == expected for name, expected in {
            "training": 2000,
            "calibration": 200,
            "validation": 1000,
            "test": 1000,
        }.items())
        and all(result["run_manifest_sha256"] == manifest_digest for result in qat_model["results"])
    )
    checks.append({
        "check": "QAT sample split and run manifest hashes match the result artifact",
        "status": "PASS" if manifest_valid else "FAIL",
        "details": {"sha256": manifest_digest, "counts": split_counts},
    })

    bridge_values = []
    for board in bridges["boards"]:
        bridge_values.extend([
            f"{board['cpu_to_fpga']['throughput_mb_s']:.3f} MB/s",
            f"{board['fpga_to_cpu']['throughput_mb_s']:.3f} MB/s",
            board["source_sheet"],
        ])
    bridge_values.extend([
        "not isolated Wishbone latency or energy/byte",
        "The measurements are not EOS S3 timings",
    ])
    checks.append({
        "check": "published cross-board rates and limits match the sourced measurement artifact",
        "status": "PASS" if contains_all(readme, bridge_values) else "FAIL",
    })

    projected_values = [
        f"{item['one_way_weight_transfer_milliseconds_estimate']:.1f} ms"
        for item in projections["results"]
        if item["model_variant"] == "Archived MobileNetV1 1,000-class checkpoint"
    ]
    projected_values.extend(
        f"{item['one_way_weight_transfer_milliseconds_estimate']:.1f} ms"
        for item in projections["results"]
        if item["model_variant"] == "Task-specific MobileNetV1 ten-class QAT model"
        and item["board"] == "Xilinx ZedBoard / Zynq-7000"
    )
    projected_values.extend(["not a per-image cost", "do not demonstrate model-resident FPGA inference"])
    checks.append({
        "check": "transfer projections match the generated payload calculation",
        "status": "PASS" if contains_all(readme, projected_values) else "FAIL",
    })

    renode_values = [
        str(renode["translator_raw_codes"]),
        str(renode["dot_product_vector_count"]),
        "passes all 64 raw INT6 translation codes",
        "six MobileNet-shaped dot-product golden vectors",
        "This system-bus-driven test is separate from the CPU benchmark below",
    ]
    checks.append({
        "check": "Renode functional status and timing limitation are reported",
        "status": "PASS" if contains_all(readme, renode_values) else "FAIL",
    })

    benchmark_results = cpu_fpga["results"]
    expected_benchmark_counts = {
        9: (72, 300),
        27: (198, 730),
        512: (4105, 12575),
        1024: (8201, 25119),
    }
    benchmark_valid = (
        cpu_fpga["status"] == "PASS"
        and len(cpu_fpga["raw_runs"]) == 24
        and all(item["outputs_match"] for item in benchmark_results)
        and all(
            item["CPU_INT8"]["repeats"] == 3
            and item["CPU_plus_PythonPeripheral_INT6"]["repeats"] == 3
            and item["CPU_INT8"]["median"] == expected_benchmark_counts[item["K"]][0]
            and item["CPU_plus_PythonPeripheral_INT6"]["median"] == expected_benchmark_counts[item["K"]][1]
            for item in benchmark_results
        )
    )
    benchmark_readme_values = [
        "not worth pursuing as implemented",
        "not processor cycles or elapsed time",
        "Python-side compute has no modeled service delay",
        "simulated CPU instruction counts",
    ]
    benchmark_readme_values.extend(
        f"| {terms:,} | {cpu_count:,} | {fpga_count:,} |"
        for terms, (cpu_count, fpga_count) in expected_benchmark_counts.items()
    )
    checks.append({
        "check": "CPU-versus-INT6 instruction counts, output equality, and bounded decision match the Renode artifact",
        "status": "PASS" if benchmark_valid and contains_all(readme, benchmark_readme_values) else "FAIL",
    })

    expected_w6 = {
        9: (156, 23, 1.56, 0.23, 21, 0.73, 0.99),
        27: (354, 24, 3.54, 0.24, 49, 1.58, 1.89),
        512: (6283, 24, 62.83, 0.24, 896, 27.09, 28.61),
        1024: (12555, 24, 125.55, 0.24, 1792, 54.09, 56.89),
    }
    w6_results = {item["K"]: item for item in cpu_w6_fpga_w6["results"]}
    w6_benchmark_valid = (
        cpu_w6_fpga_w6["status"] == "PASS"
        and len(cpu_w6_fpga_w6["raw_runs"]) == 24
        and set(w6_results) == set(expected_w6)
        and all(item["outputs_match"] for item in w6_results.values())
        and all(
            w6_results[terms]["CPU_W6A8_software_unpack_mac"]["repeats"] == 3
            and w6_results[terms]["FPGA_W6A8"]["repeats"] == 3
            and w6_results[terms]["CPU_W6A8_software_unpack_mac"]["median_cpu_instructions"] == expected[0]
            and w6_results[terms]["FPGA_W6A8"]["median_cpu_instructions"] == expected[1]
            and round(w6_results[terms]["CPU_W6A8_software_unpack_mac"]["median_renode_virtual_time_us"], 2) == expected[2]
            and round(w6_results[terms]["FPGA_W6A8"]["median_renode_virtual_time_us"], 2) == expected[3]
            and w6_results[terms]["payload_and_bus_metrics"]["input_bytes_per_call"] == expected[4]
            and round(w6_results[terms]["transfer_projections"]["1"]["stream_all_inputs_us"], 2) == expected[5]
            and round(
                next(
                    scenario["modeled_fpga_total_us"]
                    for scenario in w6_results[terms]["timing_scenarios"]
                    if scenario["pl_clock_hz_assumption"] == 100_000_000
                    and scenario["pl_cycles_per_four_term_group_assumption"] == 1
                    and scenario["weight_residency_inferences_assumption"] == 1
                ),
                2,
            ) == expected[6]
            for terms, expected in expected_w6.items()
        )
    )
    w6_readme_values = [
        "worth pursuing as a focused hardware-validation experiment",
        "not physical Zynq latency or cycle-accurate silicon measurements",
        "all 24 outputs matched",
        "these benchmark payloads are only 21 B to 1,792 B",
        "one cycle per four-term MAC group",
        "the Python peripheral executes synchronously and consumes zero modeled virtual time",
        "evidence that the fused architecture merits a physical timing test",
    ]
    w6_readme_values.extend(
        f"| {terms:,} | {expected[0]:,} / {expected[2]:.2f} | "
        f"{expected[1]} / {expected[3]:.2f} | {expected[4]:,} | "
        f"{expected[5]:.2f} | {expected[6]:.2f} |"
        for terms, expected in expected_w6.items()
    )
    checks.append({
        "check": "matched CPU W6 versus FPGA W6 timing, data movement, output, and caveats match the Renode artifact",
        "status": "PASS" if w6_benchmark_valid and contains_all(readme, w6_readme_values) else "FAIL",
    })

    comparison_values = [
        "no physical-board CPU-W6 versus FPGA-W6 timing has been measured",
        "Unpack-only offload leaves CPU MAC work in place",
        "No placed-and-routed Zynq accelerator",
        "CPU W6 has no CPU-to-FPGA copy term",
        "software CPU W6 remains the proven, lower-risk implementation",
        "beat CPU W6 after measured costs",
    ]
    checks.append({
        "check": "Zynq CPU W6 and FPGA trade-offs are stated without claiming unmeasured speedups",
        "status": "PASS" if contains_all(readme, comparison_values) else "FAIL",
    })

    affine_values = [
        "1,001 vectors",
        "3,195,328 codes",
        "0 mismatches",
        "Bias addition, per-channel requantization, nonlinearities",
        "not a complete FPGA model implementation",
    ]
    affine_valid = (
        affine_mac["status"] == "PASS"
        and affine_mac["vectors"] == 1001
        and affine_package["status"] == "PASS"
        and affine_package["weight_layers_checked"] == 28
        and affine_package["weight_codes_checked"] == 3195328
        and affine_package["packed_code_mismatches"] == 0
        and contains_all(readme, affine_values)
    )
    checks.append({
        "check": "affine W6A8 MAC simulation and packed model compatibility status match validation artifacts",
        "status": "PASS" if affine_valid else "FAIL",
    })

    camera_values = [
        "4 GB DDR4",
        "two IAS MIPI sensor interfaces",
        "no live frame-ingress test was performed",
        "no defect model accuracy, recall, or quantization result is reported",
    ]
    checks.append({
        "check": "KV260 candidate specifications and unavailable NEU result are stated with limits",
        "status": "PASS" if contains_all(readme, camera_values) else "FAIL",
    })

    required_sources = bridges["sources"] + [
        "https://www.quicklogic.com/wp-content/uploads/2024/11/QL-S3-Technical-Reference-Manual.pdf",
        "https://www.quicklogic.com/wp-content/uploads/2024/11/QL-EOS-S3-Ultra-Low-Power-multicore-MCU-Datasheet-2020.pdf",
        "https://www.quicklogic.com/wp-content/uploads/2024/11/QL-TWS-Whitepaper-August-14.pdf",
        "https://github.com/QuickLogic-Corp/EOS-S3",
        "https://www.quicklogic.com/devices/quickfeather-lite-development-kit/",
        "https://blinkinlabs.github.io/QL-EOS-S3-breakout/pinout/",
        "https://www.nordicsemi.com/Products/nRF54LM20B",
        "https://github.com/fastai/imagenette",
        "https://faculty.neu.edu.cn/songkechen/zh_CN/zdylm/263270/list/index.htm",
        "https://doi.org/10.1016/j.rcim.2015.09.008",
        "https://doi.org/10.1016/j.apsusc.2013.09.002",
        "https://doi.org/10.1109/TCSII.2020.2983648",
        "https://doi.org/10.1098/rsta.2019.0155",
        "https://doi.org/10.1109/CVPR.2019.00881",
        "https://arxiv.org/abs/2203.08368",
        "https://www.amd.com/en/products/adaptive-socs-and-fpgas/versal/ai-edge-series.html",
        "https://www.microchip.com/en-us/product/hailo-8",
        "https://www.nordicsemi.com/Products/Technologies/Edge-AI/Axon-NPU?lang=en",
        "https://docs.amd.com/r/en-US/ds986-kv260-starter-kit/Product-Details",
        "https://www.amd.com/en/products/system-on-modules/kria/k26/kv260-vision-starter-kit.html",
        "https://xilinx.github.io/kria-apps-docs/kv260/2022.1/build/html/docs/smartcamera/docs/introduction.html",
        "https://digilent.com/reference/_media/zedboard%3Azedboard_ug.pdf#page=4",
        "https://digilent.com/shop/fmc-pcam-adapter/",
        "https://github.com/renode/renode/blob/master/platforms/boards/zedboard.repl",
        "https://github.com/renode/renode/blob/master/platforms/cpus/zynq-7000.repl",
        "https://renode.readthedocs.io/en/latest/basic/monitor-syntax.html",
        "https://www.avnet.com/fsp/opasdata/d120001/medias/docus/53/AES-FMC-HDMI-CAM-G-HDMI-Input-Output-FMC-module-PB.pdf",
        "docs/sources/DDI0439B_cortex_m4_r0p0_trm.pdf",
    ]
    checks.append({
        "check": "primary measurement, board, and dataset references are present in README",
        "status": "PASS" if contains_all(readme, required_sources) else "FAIL",
    })

    hardware_scope = [
        "no public measured completed-access latency was located for EOS S3",
        "per-kernel or whole-inference board power measurement",
        "physical-board result for these quantities",
    ]
    checks.append({
        "check": "EOS S3 hardware measurement gaps are explicit",
        "status": "PASS" if contains_all(readme, hardware_scope) else "FAIL",
    })

    claim_rows = [line for line in claims.splitlines() if line.startswith("|") and "---" not in line and "Claim |" not in line]
    malformed = [line for line in claim_rows if line.count("|") < 5 or "`" not in line]
    checks.append({
        "check": "claim ledger rows include source and reproduction fields",
        "status": "FAIL" if malformed else "PASS",
        "details": malformed,
    })

    unexplained = [token for token in ("TODO", "UNKNOWN", "NOT RUN", "PENDING_SOURCE") if token in readme and token not in claims]
    checks.append({
        "check": "open statuses used in README are represented in claim ledger",
        "status": "FAIL" if unexplained else "PASS",
        "details": unexplained,
    })

    status = "PASS" if all(item["status"] == "PASS" for item in checks) else "FAIL"
    report = {
        "label": "Evidence consistency",
        "status": status,
        "checks": checks,
        "method": "README task QAT and legacy quantization metrics, sample split manifest, bridge rates, projections, Renode functional and CPU instruction-count results, sources, and limitations compared with generated artifacts and claim ledger",
    }
    output = ROOT / "results/audit_claims.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"output": str(output), "status": status, "checks": checks}, indent=2))
    if status != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
