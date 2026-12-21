import argparse
import copy
import hashlib
import json
import math
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np
import torch
import timm
from PIL import Image, __version__ as PIL_VERSION
from torchvision.models import MobileNet_V2_Weights


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "tflm_project/models_v1/mobilenet_v1_int8w_int8a_float32.pth"
DEFAULT_DATASET_ROOT = Path("/tmp/imagenette/imagenette2-160")
OUT_DIR = ROOT / "tflm_project/results_v1/matched_w4_w6_w8"
SEED = 60718
WNID_TO_CATEGORY = {
    "n01440764": "tench",
    "n02102040": "English springer",
    "n02979186": "cassette player",
    "n03000684": "chain saw",
    "n03028079": "church",
    "n03394916": "French horn",
    "n03417042": "garbage truck",
    "n03425413": "gas pump",
    "n03445777": "golf ball",
    "n03888257": "parachute",
}
SKIP_ACTIVATION_MODULES = (torch.nn.Identity, torch.nn.Dropout, torch.nn.Flatten)


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_preprocess(path):
    with Image.open(path) as image:
        image = image.convert("RGB")
        width, height = image.size
        resize_short = 256
        if width <= height:
            resized = (resize_short, int(round(height * resize_short / width)))
        else:
            resized = (int(round(width * resize_short / height)), resize_short)
        image = image.resize(resized, Image.Resampling.BICUBIC)
        left = (image.width - 224) // 2
        top = (image.height - 224) // 2
        image = image.crop((left, top, left + 224, top + 224))
        array = np.asarray(image, dtype=np.float32) / 255.0
    array = np.transpose(array, (2, 0, 1))
    return torch.from_numpy((array - 0.5) / 0.5)


def collect_files(dataset_root, split, categories):
    split_path = dataset_root / split
    files = []
    for wnid, category in WNID_TO_CATEGORY.items():
        class_path = split_path / wnid
        if not class_path.is_dir():
            raise FileNotFoundError(f"Expected Imagenette class directory: {class_path}")
        target = categories.index(category)
        class_files = sorted(path for path in class_path.iterdir() if path.suffix.lower() in (".jpg", ".jpeg", ".png"))
        files.extend((path, target, wnid) for path in class_files)
    return sorted(files, key=lambda item: (item[2], item[0].name))


def stratified_sample(records, per_class, seed):
    if not per_class:
        return records
    generator = np.random.default_rng(seed)
    selected = []
    for wnid in WNID_TO_CATEGORY:
        group = [record for record in records if record[2] == wnid]
        count = min(per_class, len(group))
        indices = generator.choice(len(group), size=count, replace=False)
        selected.extend(group[int(index)] for index in indices)
    return sorted(selected, key=lambda item: (item[2], item[0].name))


def batches(records, batch_size):
    for start in range(0, len(records), batch_size):
        group = records[start:start + batch_size]
        inputs = torch.stack([load_preprocess(path) for path, _, _ in group])
        labels = torch.tensor([target for _, target, _ in group], dtype=torch.long)
        yield inputs, labels


def quantize_dequantize(values, threshold, bitwidth):
    qmax = (1 << (bitwidth - 1)) - 1
    scale = max(float(threshold) / qmax, 1e-12)
    return torch.clamp(torch.round(values / scale), -qmax, qmax) * scale


def quantize_weight(weight, bitwidth):
    weight = weight.detach().cpu().float()
    qmax = (1 << bitwidth) - 1
    reduce_dims = tuple(range(1, weight.ndim))
    minimum = weight.amin(dim=reduce_dims, keepdim=True).clamp(max=0)
    maximum = weight.amax(dim=reduce_dims, keepdim=True).clamp(min=0)
    scales = torch.clamp((maximum - minimum) / qmax, min=1e-12)
    zero_points = torch.clamp(torch.round(-minimum / scales), 0, qmax)
    codes = torch.clamp(torch.round(weight / scales + zero_points), 0, qmax).to(torch.int16)
    reconstructed = (codes.float() - zero_points) * scales
    return codes, reconstructed, scales.reshape(-1), zero_points.reshape(-1)


def is_activation_boundary(name, module, modules):
    if isinstance(module, SKIP_ACTIVATION_MODULES):
        return False
    if module.__class__.__name__ == "BatchNormAct2d":
        return True
    if isinstance(module, (torch.nn.ReLU, torch.nn.ReLU6, torch.nn.Hardswish)):
        parent_name = name.rpartition(".")[0]
        return modules.get(parent_name).__class__.__name__ != "BatchNormAct2d" if parent_name in modules else True
    return isinstance(module, (torch.nn.MaxPool2d, torch.nn.AvgPool2d, torch.nn.AdaptiveAvgPool2d, torch.nn.Linear))


def collect_activation_thresholds(model, calibration_records, batch_size):
    thresholds = {}
    handles = []
    input_threshold = 0.0
    modules = dict(model.named_modules())
    for name, module in model.named_modules():
        if not name or not is_activation_boundary(name, module, modules):
            continue

        def collect(_, __, output, module_name=name):
            if isinstance(output, torch.Tensor):
                value = float(output.detach().abs().max().item())
                thresholds[module_name] = max(thresholds.get(module_name, 0.0), value)

        handles.append(module.register_forward_hook(collect))
    model.eval()
    with torch.inference_mode():
        for inputs, _ in batches(calibration_records, batch_size):
            input_threshold = max(input_threshold, float(inputs.abs().max().item()))
            model(inputs)
    for handle in handles:
        handle.remove()
    return input_threshold, {name: max(value, 1e-8) for name, value in thresholds.items()}


def pack_codes(codes, bitwidth):
    mask = (1 << bitwidth) - 1
    output = bytearray()
    accumulator = 0
    bit_count = 0
    for value in codes:
        accumulator |= (int(value) & mask) << bit_count
        bit_count += bitwidth
        while bit_count >= 8:
            output.append(accumulator & 255)
            accumulator >>= 8
            bit_count -= 8
    if bit_count:
        output.append(accumulator & 255)
    return bytes(output)


def unpack_codes(packed, count, bitwidth):
    mask = (1 << bitwidth) - 1
    output = []
    accumulator = 0
    bit_count = 0
    position = 0
    for _ in range(count):
        while bit_count < bitwidth:
            accumulator |= packed[position] << bit_count
            position += 1
            bit_count += 8
        output.append(accumulator & mask)
        accumulator >>= bitwidth
        bit_count -= bitwidth
    return output


def build_precision_model(base_model, bitwidth, activation_thresholds, input_threshold):
    model = copy.deepcopy(base_model).eval()
    packed_path = OUT_DIR / f"mobilenet_v1_w{bitwidth}a8_weights.bin"
    npz_arrays = {}
    layer_records = []
    overall_errors = []
    total_elements = 0
    byte_offset = 0
    with packed_path.open("wb") as packed_file:
        for name, module in model.named_modules():
            if not isinstance(module, (torch.nn.Conv2d, torch.nn.Linear)):
                continue
            codes, reconstructed, scales, zero_points = quantize_weight(module.weight, bitwidth)
            error = module.weight.detach().cpu().float() - reconstructed
            overall_errors.append((float(error.abs().sum().item()), float(error.square().sum().item()), int(error.numel()), float(error.abs().max().item())))
            total_elements += int(error.numel())
            qmax = (1 << bitwidth) - 1
            unsigned = codes.to(torch.uint8).numpy()
            packed = pack_codes(unsigned.reshape(-1), bitwidth)
            if unpack_codes(packed, unsigned.size, bitwidth) != unsigned.reshape(-1).tolist():
                raise RuntimeError(f"Packed weight verification failed for {name} at W{bitwidth}")
            packed_file.write(packed)
            npz_arrays[name] = unsigned
            module.weight.data.copy_(reconstructed.to(module.weight.device))
            layer_records.append({
                "name": name,
                "shape": list(module.weight.shape),
                "element_count": int(module.weight.numel()),
                "qmin": 0,
                "qmax": qmax,
                "per_output_channel_scale": scales.tolist(),
                "per_output_channel_zero_point": zero_points.tolist(),
                "packed_offset_bytes": byte_offset,
                "packed_length_bytes": len(packed),
                "padding_bits": len(packed) * 8 - int(module.weight.numel()) * bitwidth,
            })
            byte_offset += len(packed)
    codes_path = OUT_DIR / f"mobilenet_v1_w{bitwidth}a8_codes.npz"
    np.savez_compressed(codes_path, **npz_arrays)
    activation_handles = []
    modules = dict(model.named_modules())
    for name, module in model.named_modules():
        if name not in activation_thresholds or not is_activation_boundary(name, module, modules):
            continue
        threshold = activation_thresholds[name]

        def apply_activation_quantizer(_, __, output, quant_threshold=threshold):
            if isinstance(output, torch.Tensor):
                return quantize_dequantize(output, quant_threshold, 8)
            return output

        activation_handles.append(module.register_forward_hook(apply_activation_quantizer))
    return model, activation_handles, {
        "weight_bits": bitwidth,
        "activation_bits": 8,
        "quantization": "asymmetric per-output-channel affine weight fake quantization; symmetric per-module activation fake quantization",
        "weight_element_count": total_elements,
        "weight_mae": sum(item[0] for item in overall_errors) / total_elements,
        "weight_rmse": math.sqrt(sum(item[1] for item in overall_errors) / total_elements),
        "weight_max_abs_error": max(item[3] for item in overall_errors),
        "packed_payload_bytes": byte_offset,
        "packed_payload_file": packed_path.name,
        "codes_npz_file": codes_path.name,
        "layers": layer_records,
        "activation_thresholds": activation_thresholds,
        "input_threshold": input_threshold,
    }


def evaluate(model, records, batch_size, input_threshold=None, return_logits=False):
    model.eval()
    predictions = []
    targets = []
    logits_list = []
    elapsed = 0.0
    with torch.inference_mode():
        for inputs, labels in batches(records, batch_size):
            started = time.perf_counter()
            if input_threshold is not None:
                inputs = quantize_dequantize(inputs, input_threshold, 8)
            logits = model(inputs)
            predictions.append(logits.argmax(dim=1).cpu())
            targets.append(labels)
            if return_logits:
                logits_list.append(logits.float().cpu())
            elapsed += time.perf_counter() - started
    prediction = torch.cat(predictions)
    target = torch.cat(targets)
    accuracy = float((prediction == target).float().mean().item())
    return {
        "top1_accuracy": accuracy,
        "correct": int((prediction == target).sum().item()),
        "examples": len(records),
        "elapsed_inference_seconds_host": elapsed,
        "host_images_per_second": len(records) / elapsed,
        "predictions": prediction,
        "targets": target,
        "logits": torch.cat(logits_list) if return_logits else None,
    }


def evaluate_closed_set(logits, targets, task_indices, total_classes):
    task_indices = torch.tensor(task_indices, dtype=torch.long)
    class_map = torch.full((total_classes,), -1, dtype=torch.long)
    class_map[task_indices] = torch.arange(len(task_indices))
    task_targets = class_map[targets]
    task_predictions = logits.index_select(1, task_indices).argmax(dim=1)
    correct = int((task_predictions == task_targets).sum().item())
    return {
        "top1_accuracy": correct / len(targets),
        "correct": correct,
        "examples": len(targets),
        "metric": "argmax restricted to the ten Imagenette ImageNet classes",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-root", type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--calibration-per-class", type=int, default=20)
    parser.add_argument("--validation-per-class", type=int, default=0)
    parser.add_argument("--threads", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    torch.set_num_threads(max(1, args.threads))
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model = torch.load(MODEL_PATH, map_location="cpu", weights_only=False).eval()
    categories = MobileNet_V2_Weights.DEFAULT.meta["categories"]
    calibration_all = collect_files(args.dataset_root, "train", categories)
    calibration_records = stratified_sample(calibration_all, args.calibration_per_class, SEED + 1)
    print(f"calibrating on {len(calibration_records)} Imagenette train images", flush=True)
    validation_records = collect_files(args.dataset_root, "val", categories)
    validation_records = stratified_sample(validation_records, args.validation_per_class, SEED + 2)
    if not calibration_records or not validation_records:
        raise RuntimeError("The dataset did not provide calibration and validation examples")
    input_threshold, activation_thresholds = collect_activation_thresholds(model, calibration_records, args.batch_size)
    print(f"evaluating FP32 reference on {len(validation_records)} Imagenette validation images", flush=True)
    baseline = evaluate(model, validation_records, args.batch_size, return_logits=True)
    baseline_logits = baseline["logits"]
    baseline_predictions = baseline["predictions"]
    task_indices = [categories.index(category) for category in WNID_TO_CATEGORY.values()]
    baseline_closed_set = evaluate_closed_set(baseline_logits, baseline["targets"], task_indices, len(categories))
    results = []
    class_counts = {}
    for _, _, wnid in validation_records:
        class_counts[wnid] = class_counts.get(wnid, 0) + 1
    for bitwidth in (8, 6, 4):
        print(f"evaluating W{bitwidth}A8", flush=True)
        precision_model, handles, artifact = build_precision_model(model, bitwidth, activation_thresholds, input_threshold)
        measured = evaluate(precision_model, validation_records, args.batch_size, input_threshold, True)
        measured_closed_set = evaluate_closed_set(measured["logits"], measured["targets"], task_indices, len(categories))
        for handle in handles:
            handle.remove()
        weight_only = evaluate(precision_model, validation_records, args.batch_size, return_logits=True)
        weight_only_closed_set = evaluate_closed_set(weight_only["logits"], weight_only["targets"], task_indices, len(categories))
        logits = measured["logits"]
        predictions = measured["predictions"]
        artifact.update({
            "imagenette_validation_top1_accuracy": measured["top1_accuracy"],
            "imagenette_validation_correct": measured["correct"],
            "imagenette_validation_examples": measured["examples"],
            "closed_set_top1_accuracy": measured_closed_set["top1_accuracy"],
            "closed_set_correct": measured_closed_set["correct"],
            "closed_set_examples": measured_closed_set["examples"],
            "closed_set_metric": measured_closed_set["metric"],
            "prediction_agreement_with_fp32": float((predictions == baseline_predictions).float().mean().item()),
            "logit_mae_vs_fp32": float((logits - baseline_logits).abs().mean().item()),
            "logit_rmse_vs_fp32": float((logits - baseline_logits).square().mean().sqrt().item()),
            "elapsed_inference_seconds_host": measured["elapsed_inference_seconds_host"],
            "host_images_per_second": measured["host_images_per_second"],
            "activation_quantizer_count": len(activation_thresholds),
            "weight_only_fp32_activation_top1_accuracy": weight_only["top1_accuracy"],
            "weight_only_fp32_activation_correct": weight_only["correct"],
            "weight_only_closed_set_top1_accuracy": weight_only_closed_set["top1_accuracy"],
            "weight_only_closed_set_correct": weight_only_closed_set["correct"],
            "weight_only_prediction_agreement_with_fp32": float((weight_only["predictions"] == baseline_predictions).float().mean().item()),
            "weight_only_logit_mae_vs_fp32": float((weight_only["logits"] - baseline_logits).abs().mean().item()),
        })
        manifest_path = OUT_DIR / f"mobilenet_v1_w{bitwidth}a8_manifest.json"
        manifest_path.write_text(json.dumps(artifact, indent=2) + "\n")
        results.append({key: value for key, value in artifact.items() if key != "layers" and key != "activation_thresholds"})
        print(f"finished W{bitwidth}A8: top-1={artifact['imagenette_validation_top1_accuracy']:.4f}", flush=True)
        del precision_model, handles
    result = {
        "model": "MobileNetV1 timm/mobilenetv1_100.ra4_e3600_r224_in1k archived checkpoint",
        "checkpoint_path": str(MODEL_PATH.relative_to(ROOT)),
        "checkpoint_sha256": file_sha256(MODEL_PATH),
        "model_class": f"{type(model).__module__}.{type(model).__name__}",
        "parameter_count_including_non_quantized_parameters": sum(parameter.numel() for parameter in model.parameters()),
        "quantized_parameter_types": ["Conv2d.weight", "Linear.weight"],
        "non_quantized_parameters": "biases and all non-weight parameters remain float32",
        "quantization_method": "Post-training static fake quantization; asymmetric per-output-channel affine weights; symmetric per-module activations; weights W4/W6/W8 and activations A8",
        "activation_calibration": {
            "dataset": "Imagenette train split",
            "images": len(calibration_records),
            "images_per_class": args.calibration_per_class,
            "stratified_random_seed": SEED + 1,
            "activation_observer": "maximum absolute FP32 output per selected post-activation, pooling, or classifier boundary",
            "input_threshold": input_threshold,
            "activation_quantizer_count": len(activation_thresholds),
        },
        "validation": {
            "dataset": "Imagenette2-160 official validation split",
            "preprocessing": "RGB, bicubic resize with short side 256, center crop 224x224, scale to [0,1], normalize with mean=(0.5,0.5,0.5) and std=(0.5,0.5,0.5)",
            "examples": len(validation_records),
            "examples_per_class": class_counts,
            "stratified_random_seed": SEED + 2 if args.validation_per_class else None,
            "class_to_imagenet_index": {wnid: categories.index(category) for wnid, category in WNID_TO_CATEGORY.items()},
            "fp32_top1_accuracy": baseline["top1_accuracy"],
            "fp32_correct": baseline["correct"],
            "fp32_closed_set_top1_accuracy": baseline_closed_set["top1_accuracy"],
            "fp32_closed_set_correct": baseline_closed_set["correct"],
            "closed_set_metric": baseline_closed_set["metric"],
            "host_inference_seconds": baseline["elapsed_inference_seconds_host"],
            "host_images_per_second": baseline["host_images_per_second"],
        },
        "runtime_environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "pytorch": torch.__version__,
            "numpy": np.__version__,
            "torchvision": __import__("torchvision").__version__,
            "pillow": PIL_VERSION,
            "timm": timm.__version__,
            "threads": torch.get_num_threads(),
            "seed": SEED,
        },
        "limitations": [
            "The output metrics are task measurements on Imagenette and do not establish ImageNet accuracy.",
            "This is a PyTorch fake-quant simulation, not a bit-exact TFLite integer graph or embedded inference run.",
            "The W4/W6/W8 weight codes use per-output-channel affine zero points; the current signed two's-complement FPGA dot-product RTL does not implement these zero-point corrections.",
            "Host wall-clock throughput is not Cortex-M4 timing, Renode cycle cost, FPGA latency, or board power.",
            "Packed payload excludes float biases, scale metadata, container headers, and per-layer padding is included in the binary file size.",
        ],
        "results": results,
    }
    result_path = OUT_DIR / "matched_w4_w6_w8_results.json"
    result_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        "validation": result["validation"],
        "results": [{
            "W": item["weight_bits"],
            "packed_bytes": item["packed_payload_bytes"],
            "top1_accuracy": item["imagenette_validation_top1_accuracy"],
            "correct": item["imagenette_validation_correct"],
            "weight_only_top1_accuracy": item["weight_only_fp32_activation_top1_accuracy"],
            "closed_set_top1_accuracy": item["closed_set_top1_accuracy"],
            "agreement_fp32": item["prediction_agreement_with_fp32"],
            "logit_mae_fp32": item["logit_mae_vs_fp32"],
            "host_images_per_second": item["host_images_per_second"],
        } for item in results],
        "result_file": str(result_path.relative_to(ROOT)),
    }, indent=2))


if __name__ == "__main__":
    main()
