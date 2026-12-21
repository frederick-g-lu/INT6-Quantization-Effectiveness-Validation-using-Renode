import argparse
import copy
import hashlib
import json
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np
import timm
import torch
from PIL import Image, __version__ as PIL_VERSION
from torch.nn.utils import parametrize
from torchvision.models import MobileNet_V2_Weights


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "tflm_project/models_v1/mobilenet_v1_int8w_int8a_float32.pth"
DEFAULT_DATASET_ROOT = Path("/tmp/imagenette/imagenette2-160")
OUT_DIR = ROOT / "tflm_project/results_v1/task_qat_w4_w6_w8"
SEED = 81427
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
SKIP_MODULES = (torch.nn.Identity, torch.nn.Dropout, torch.nn.Flatten)


class PerChannelWeightFakeQuant(torch.nn.Module):
    def __init__(self, bits):
        super().__init__()
        self.bits = bits

    def forward(self, weight):
        qmax = (1 << self.bits) - 1
        reduce_dims = tuple(range(1, weight.ndim))
        with torch.no_grad():
            minimum = weight.amin(dim=reduce_dims, keepdim=True).clamp(max=0)
            maximum = weight.amax(dim=reduce_dims, keepdim=True).clamp(min=0)
            scale = ((maximum - minimum) / qmax).clamp(min=1e-12)
            zero_point = torch.round(-minimum / scale).clamp(0, qmax)
            codes = torch.round(weight / scale + zero_point).clamp(0, qmax)
            quantized = (codes - zero_point) * scale
        return weight + (quantized - weight).detach()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def serialize_records(records, dataset_root):
    return [
        {
            "path": record[0].relative_to(dataset_root).as_posix(),
            "label": int(record[1]),
            "wnid": record[2],
        }
        for record in records
    ]


def load_preprocess(path):
    with Image.open(path) as image:
        image = image.convert("RGB")
        width, height = image.size
        short = 256
        size = (short, int(round(height * short / width))) if width <= height else (int(round(width * short / height)), short)
        image = image.resize(size, Image.Resampling.BICUBIC)
        left = (image.width - 224) // 2
        top = (image.height - 224) // 2
        image = image.crop((left, top, left + 224, top + 224))
        array = np.asarray(image, dtype=np.float32) / 255.0
    return torch.from_numpy((np.transpose(array, (2, 0, 1)) - 0.5) / 0.5)


def collect_records(dataset_root, split, categories):
    records = []
    category_names = list(WNID_TO_CATEGORY.values())
    global_indices = [categories.index(name) for name in category_names]
    global_to_local = {index: local for local, index in enumerate(global_indices)}
    for wnid, category in WNID_TO_CATEGORY.items():
        folder = dataset_root / split / wnid
        if not folder.is_dir():
            raise FileNotFoundError(f"Expected Imagenette class directory: {folder}")
        target = global_to_local[categories.index(category)]
        files = sorted(path for path in folder.iterdir() if path.suffix.lower() in (".jpg", ".jpeg", ".png"))
        records.extend((path, target, wnid) for path in files)
    return sorted(records, key=lambda record: (record[2], record[0].name))


def stratified_sample(records, per_class, seed):
    if not per_class:
        return records
    generator = np.random.default_rng(seed)
    output = []
    for wnid in WNID_TO_CATEGORY:
        group = [record for record in records if record[2] == wnid]
        count = min(per_class, len(group))
        selected = generator.choice(len(group), size=count, replace=False)
        output.extend(group[int(index)] for index in selected)
    return sorted(output, key=lambda record: (record[2], record[0].name))


def split_validation_records(records, per_class, seed):
    generator = np.random.default_rng(seed)
    validation = []
    test = []
    for wnid in WNID_TO_CATEGORY:
        group = [record for record in records if record[2] == wnid]
        if len(group) < 2 * per_class:
            raise ValueError(f"Need {2 * per_class} validation images for {wnid}, found {len(group)}")
        order = generator.permutation(len(group))
        validation.extend(group[int(index)] for index in order[:per_class])
        test.extend(group[int(index)] for index in order[per_class:2 * per_class])
    key = lambda record: (record[2], record[0].name)
    return sorted(validation, key=key), sorted(test, key=key)


def make_task_model(base_model, categories):
    model = copy.deepcopy(base_model).eval()
    selected = torch.tensor([categories.index(name) for name in WNID_TO_CATEGORY.values()])
    old_head = model.classifier
    head = torch.nn.Linear(old_head.in_features, len(selected), bias=old_head.bias is not None)
    with torch.no_grad():
        head.weight.copy_(old_head.weight.index_select(0, selected))
        if old_head.bias is not None:
            head.bias.copy_(old_head.bias.index_select(0, selected))
    model.classifier = head
    return model


def is_activation_boundary(name, module, modules):
    if isinstance(module, SKIP_MODULES):
        return False
    if module.__class__.__name__ == "BatchNormAct2d":
        return True
    if isinstance(module, (torch.nn.ReLU, torch.nn.ReLU6, torch.nn.Hardswish)):
        parent = name.rpartition(".")[0]
        return modules.get(parent).__class__.__name__ != "BatchNormAct2d" if parent in modules else True
    return isinstance(module, (torch.nn.MaxPool2d, torch.nn.AvgPool2d, torch.nn.AdaptiveAvgPool2d, torch.nn.Linear))


def batches(records, batch_size):
    for start in range(0, len(records), batch_size):
        group = records[start:start + batch_size]
        inputs = torch.stack([load_preprocess(record[0]) for record in group])
        labels = torch.tensor([record[1] for record in group], dtype=torch.long)
        yield group, inputs, labels


def collect_activation_ranges(model, records, batch_size):
    ranges = {}
    modules = dict(model.named_modules())
    handles = []
    for name, module in model.named_modules():
        if not name or not is_activation_boundary(name, module, modules):
            continue

        def observe(_, __, output, module_name=name):
            if isinstance(output, torch.Tensor):
                low = float(output.detach().amin().item())
                high = float(output.detach().amax().item())
                previous = ranges.get(module_name, (float("inf"), float("-inf")))
                ranges[module_name] = (min(previous[0], low), max(previous[1], high))

        handles.append(module.register_forward_hook(observe))
    model.eval()
    with torch.inference_mode():
        for _, inputs, _ in batches(records, batch_size):
            model(inputs)
    for handle in handles:
        handle.remove()
    return {name: (min(low, 0.0), max(high, 0.0)) for name, (low, high) in ranges.items()}


def quantize_activation(values, low, high, bits=8):
    qmin = 0
    qmax = (1 << bits) - 1
    scale = max((float(high) - float(low)) / qmax, 1e-12)
    zero_point = min(qmax, max(qmin, round(qmin - float(low) / scale)))
    codes = torch.clamp(torch.round(values / scale + zero_point), qmin, qmax)
    quantized = (codes - zero_point) * scale
    return values + (quantized - values).detach()


def install_activation_fake_quant(model, ranges):
    modules = dict(model.named_modules())
    handles = []
    for name, module in model.named_modules():
        if name not in ranges or not is_activation_boundary(name, module, modules):
            continue
        low, high = ranges[name]

        def quantize_output(_, __, output, minimum=low, maximum=high):
            if isinstance(output, torch.Tensor):
                return quantize_activation(output, minimum, maximum)
            return output

        handles.append(module.register_forward_hook(quantize_output))
    return handles


def install_weight_fake_quant(model, bits):
    for module in model.modules():
        if isinstance(module, (torch.nn.Conv2d, torch.nn.Linear)):
            parametrize.register_parametrization(module, "weight", PerChannelWeightFakeQuant(bits))


def cache_teacher_logits(teacher, records, batch_size):
    logits = []
    teacher.eval()
    with torch.inference_mode():
        for _, inputs, _ in batches(records, batch_size):
            logits.append(teacher(inputs).cpu())
    return torch.cat(logits)


def evaluate(model, records, batch_size, activation_ranges=None):
    model.eval()
    handles = install_activation_fake_quant(model, activation_ranges or {})
    correct = 0
    examples = 0
    start = time.perf_counter()
    with torch.inference_mode():
        for _, inputs, labels in batches(records, batch_size):
            predictions = model(inputs).argmax(1)
            correct += int((predictions == labels).sum().item())
            examples += int(labels.numel())
    elapsed = time.perf_counter() - start
    for handle in handles:
        handle.remove()
    return {"correct": correct, "examples": examples, "top1_accuracy": correct / examples, "host_seconds": elapsed}


def pack_codes(codes, bits):
    mask = (1 << bits) - 1
    packed = bytearray()
    accumulator = 0
    count = 0
    for code in codes:
        accumulator |= (int(code) & mask) << count
        count += bits
        while count >= 8:
            packed.append(accumulator & 255)
            accumulator >>= 8
            count -= 8
    if count:
        packed.append(accumulator & 255)
    return bytes(packed)


def unpack_codes(packed, count, bits):
    mask = (1 << bits) - 1
    codes = []
    accumulator = 0
    bit_count = 0
    position = 0
    for _ in range(count):
        while bit_count < bits:
            accumulator |= packed[position] << bit_count
            bit_count += 8
            position += 1
        codes.append(accumulator & mask)
        accumulator >>= bits
        bit_count -= bits
    return codes


def collect_logits(model, records, batch_size, activation_ranges=None):
    model.eval()
    handles = install_activation_fake_quant(model, activation_ranges or {})
    outputs = []
    with torch.inference_mode():
        for _, inputs, _ in batches(records, batch_size):
            outputs.append(model(inputs).cpu())
    for handle in handles:
        handle.remove()
    return torch.cat(outputs)


def export_weights(model, bits, output_dir):
    binary_path = output_dir / f"mobilenetv1_imagenette_w{bits}a8_weights.bin"
    arrays = {}
    layers = []
    byte_offset = 0
    maximum_reconstruction_error = 0.0
    with binary_path.open("wb") as stream:
        for name, module in model.named_modules():
            if not isinstance(module, (torch.nn.Conv2d, torch.nn.Linear)):
                continue
            if parametrize.is_parametrized(module, "weight"):
                weight = module.parametrizations.weight.original.detach().cpu().float()
                reference_quantized = module.weight.detach().cpu().float()
            else:
                weight = module.weight.detach().cpu().float()
                reference_quantized = weight
            qmax = (1 << bits) - 1
            reduce_dims = tuple(range(1, weight.ndim))
            low = weight.amin(dim=reduce_dims, keepdim=True).clamp(max=0)
            high = weight.amax(dim=reduce_dims, keepdim=True).clamp(min=0)
            scale = ((high - low) / qmax).clamp(min=1e-12)
            zero = torch.round(-low / scale).clamp(0, qmax)
            codes = torch.round(weight / scale + zero).clamp(0, qmax).to(torch.uint8).numpy()
            packed = pack_codes(codes.reshape(-1), bits)
            decoded_codes = np.asarray(unpack_codes(packed, codes.size, bits), dtype=np.uint8).reshape(codes.shape)
            if not np.array_equal(codes, decoded_codes):
                raise RuntimeError(f"Packed-code round trip failed for {name} at W{bits}")
            decoded = (torch.from_numpy(decoded_codes).to(weight.dtype) - zero) * scale
            reconstruction_error = float((reference_quantized - decoded).abs().max().item())
            maximum_reconstruction_error = max(maximum_reconstruction_error, reconstruction_error)
            stream.write(packed)
            arrays[name] = codes
            layers.append({"name": name, "shape": list(weight.shape), "count": int(weight.numel()), "packed_offset": byte_offset, "packed_bytes": len(packed), "scales": scale.reshape(-1).tolist(), "zero_points": zero.reshape(-1).tolist(), "max_reconstruction_error": reconstruction_error})
            byte_offset += len(packed)
    npz_path = output_dir / f"mobilenetv1_imagenette_w{bits}a8_codes.npz"
    np.savez_compressed(npz_path, **arrays)
    return binary_path, npz_path, byte_offset, layers, maximum_reconstruction_error


def train_width(task_teacher, ranges, train_records, val_records, test_records, teacher_logits, bits, args):
    student = copy.deepcopy(task_teacher)
    install_weight_fake_quant(student, bits)
    handles = install_activation_fake_quant(student, ranges)
    optimizer = torch.optim.AdamW([
        {"params": [parameter for name, parameter in student.named_parameters() if "classifier" not in name], "lr": args.backbone_lr},
        {"params": [parameter for name, parameter in student.named_parameters() if "classifier" in name], "lr": args.head_lr},
    ], weight_decay=args.weight_decay)
    rng = np.random.default_rng(SEED)
    epoch_losses = []
    epoch_validation = []
    best_validation = -1.0
    best_epoch = 0
    best_state = None
    for epoch in range(args.epochs):
        student.train()
        if args.freeze_batchnorm:
            for module in student.modules():
                if isinstance(module, torch.nn.modules.batchnorm._BatchNorm):
                    module.eval()
        shuffled = rng.permutation(len(train_records)).tolist()
        total_loss = 0.0
        batches_seen = 0
        for start in range(0, len(shuffled), args.batch_size):
            indices = shuffled[start:start + args.batch_size]
            group = [train_records[index] for index in indices]
            inputs = torch.stack([load_preprocess(record[0]) for record in group])
            labels = torch.tensor([record[1] for record in group], dtype=torch.long)
            soft_targets = teacher_logits[indices]
            optimizer.zero_grad(set_to_none=True)
            outputs = student(inputs)
            ce = torch.nn.functional.cross_entropy(outputs, labels)
            temperature = 2.0
            distill = torch.nn.functional.kl_div(
                torch.nn.functional.log_softmax(outputs / temperature, dim=1),
                torch.nn.functional.softmax(soft_targets / temperature, dim=1),
                reduction="batchmean",
            ) * temperature * temperature
            loss = 0.5 * ce + 0.5 * distill
            loss.backward()
            torch.nn.utils.clip_grad_norm_(student.parameters(), 2.0)
            optimizer.step()
            total_loss += float(loss.detach().item())
            batches_seen += 1
        epoch_losses.append(total_loss / max(batches_seen, 1))
        validation_metrics = evaluate(student, val_records, args.batch_size)
        epoch_validation.append(validation_metrics)
        if validation_metrics["top1_accuracy"] > best_validation:
            best_validation = validation_metrics["top1_accuracy"]
            best_epoch = epoch + 1
            best_state = copy.deepcopy(student.state_dict())
        print(f"W{bits} epoch {epoch + 1}/{args.epochs} loss={epoch_losses[-1]:.5f} validation={epoch_validation[-1]['top1_accuracy']:.4f}", flush=True)
    student.load_state_dict(best_state)
    for handle in handles:
        handle.remove()
    qat_validation = evaluate(student, val_records, args.batch_size, ranges)
    qat_test = evaluate(student, test_records, args.batch_size, ranges)
    plain_test = evaluate(student, test_records, args.batch_size)
    comparison_records = test_records[:64]
    logits_before_export = collect_logits(student, comparison_records, args.batch_size, ranges)
    return student.eval(), epoch_losses, epoch_validation, best_epoch, qat_validation, qat_test, plain_test, logits_before_export


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-root", type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument("--train-per-class", type=int, default=200)
    parser.add_argument("--calibration-per-class", type=int, default=20)
    parser.add_argument("--validation-per-class", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--backbone-lr", type=float, default=2e-5)
    parser.add_argument("--head-lr", type=float, default=2e-4)
    parser.add_argument("--weight-decay", type=float, default=1e-5)
    parser.add_argument("--widths", type=int, nargs="+", default=[8, 6, 4])
    parser.add_argument("--freeze-batchnorm", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--threads", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    torch.set_num_threads(max(1, args.threads))
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    categories = MobileNet_V2_Weights.DEFAULT.meta["categories"]
    base = torch.load(MODEL_PATH, map_location="cpu", weights_only=False).eval()
    task_teacher = make_task_model(base, categories).eval()
    train_all = collect_records(args.dataset_root, "train", categories)
    train_records = stratified_sample(train_all, args.train_per_class, SEED + 1)
    calibration_records = stratified_sample(train_records, args.calibration_per_class, SEED + 2)
    val_records, test_records = split_validation_records(collect_records(args.dataset_root, "val", categories), args.validation_per_class, SEED + 3)
    activation_ranges = collect_activation_ranges(task_teacher, calibration_records, args.batch_size)
    baseline_val = evaluate(task_teacher, val_records, args.batch_size)
    baseline_test = evaluate(task_teacher, test_records, args.batch_size)
    teacher_logits = cache_teacher_logits(task_teacher, train_records, args.batch_size)
    run_manifest = {
        "seed": SEED,
        "sampling": {
            "training_per_class": args.train_per_class,
            "calibration_per_class": args.calibration_per_class,
            "validation_per_class": args.validation_per_class,
            "train_seed": SEED + 1,
            "calibration_seed": SEED + 2,
            "validation_test_split_seed": SEED + 3,
        },
        "training": {
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "backbone_learning_rate": args.backbone_lr,
            "classifier_learning_rate": args.head_lr,
            "weight_decay": args.weight_decay,
            "freeze_batchnorm_running_statistics": args.freeze_batchnorm,
            "loss": "0.5 cross-entropy + 0.5 KL teacher distillation at temperature 2",
            "checkpoint_selection": "highest task validation top-1 accuracy",
        },
        "preprocessing": "RGB bicubic resize short side 256; center crop 224; normalize mean/std 0.5",
        "activation_ranges_from_calibration": {name: [float(low), float(high)] for name, (low, high) in activation_ranges.items()},
        "records": {
            "training": serialize_records(train_records, args.dataset_root),
            "calibration": serialize_records(calibration_records, args.dataset_root),
            "validation": serialize_records(val_records, args.dataset_root),
            "test": serialize_records(test_records, args.dataset_root),
        },
    }
    run_manifest_path = OUT_DIR / "task_qat_run_manifest.json"
    run_manifest_path.write_text(json.dumps(run_manifest, indent=2) + "\n")
    run_manifest_sha256 = file_sha256(run_manifest_path)
    print(f"task-only FP32 validation={baseline_val['top1_accuracy']:.4f}; test={baseline_test['top1_accuracy']:.4f}; train={len(train_records)} validation={len(val_records)} test={len(test_records)}", flush=True)
    results = []
    for bits in args.widths:
        print(f"starting W{bits}A8 QAT", flush=True)
        trained, losses, epoch_validation, best_epoch, qat_val_metrics, qat_test_metrics, plain_test_metrics, logits_before_export = train_width(task_teacher, activation_ranges, train_records, val_records, test_records, teacher_logits, bits, args)
        checkpoint = OUT_DIR / f"mobilenetv1_imagenette_w{bits}a8_qat.pth"
        weights_path, codes_path, payload_bytes, layers, max_reconstruction_error = export_weights(trained, bits, OUT_DIR)
        for module in trained.modules():
            if parametrize.is_parametrized(module, "weight"):
                parametrize.remove_parametrizations(module, "weight", leave_parametrized=True)
        torch.save(trained.state_dict(), checkpoint)
        logits_after_export = collect_logits(trained, test_records[:64], args.batch_size, activation_ranges)
        export_logit_max_error = float((logits_before_export - logits_after_export).abs().max().item())
        exported_metrics = evaluate(trained, test_records, args.batch_size, activation_ranges)
        manifest = {
            "task": "closed-set ten-class Imagenette image classification",
            "architecture": "MobileNetV1 width 1.0 backbone with a task-specific 10-logit classifier sliced from the ImageNet teacher",
            "checkpoint_sha256": file_sha256(MODEL_PATH),
            "weight_bits": bits,
            "activation_bits": 8,
            "quantization": "Per-output-channel affine weight fake quantization with straight-through-estimator QAT; per-tensor affine static A8 activation fake quantization",
            "calibration_images": len(calibration_records),
            "training_images": len(train_records),
            "validation_images": len(val_records),
            "independent_test_images": len(test_records),
            "epochs": args.epochs,
            "freeze_batchnorm_running_statistics": args.freeze_batchnorm,
            "selected_epoch_by_validation_accuracy": best_epoch,
            "epoch_losses": losses,
            "epoch_validation": epoch_validation,
            "fp32_task_validation_top1": baseline_val["top1_accuracy"],
            "fp32_task_test_top1": baseline_test["top1_accuracy"],
            "qat_validation_top1": qat_val_metrics["top1_accuracy"],
            "qat_test_top1_before_pack_roundtrip": qat_test_metrics["top1_accuracy"],
            "qat_test_top1_after_pack_roundtrip": exported_metrics["top1_accuracy"],
            "weight_only_test_top1": plain_test_metrics["top1_accuracy"],
            "packed_code_roundtrip": "PASS",
            "max_weight_reconstruction_error": max_reconstruction_error,
            "max_test_logit_error_before_vs_after_pack_roundtrip": export_logit_max_error,
            "packed_weight_bytes": payload_bytes,
            "checkpoint": checkpoint.name,
            "packed_weights": weights_path.name,
            "codes": codes_path.name,
            "seed": SEED,
            "preprocessing": "RGB bicubic resize short side 256; center crop 224; normalize mean/std 0.5",
            "run_manifest": run_manifest_path.name,
            "run_manifest_sha256": run_manifest_sha256,
            "dataset": "Imagenette2-160 train/validation, ten ImageNet classes; balanced stratified train/calibration/validation/test samples",
            "limitations": ["Software fake-quant results, not Cortex-M4 or FPGA inference measurements.", "Affine per-channel zero-point correction is not implemented by the current signed two's-complement RTL.", "Ten-class closed-set accuracy is not full ImageNet accuracy and does not establish Visual Wake Words performance."],
            "layers": layers,
        }
        manifest_path = OUT_DIR / f"mobilenetv1_imagenette_w{bits}a8_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        results.append({key: value for key, value in manifest.items() if key != "layers"})
        print(f"finished W{bits}A8 selected_epoch={best_epoch}; validation={qat_val_metrics['top1_accuracy']:.4f}; test={exported_metrics['top1_accuracy']:.4f}; weights-only={plain_test_metrics['top1_accuracy']:.4f}; export_logit_error={export_logit_max_error:.8f}; bytes={payload_bytes}", flush=True)
        del trained
    report = {
        "baseline_model": "Archived timm MobileNetV1 width 1.0",
        "fp32_closed_set_validation_top1": baseline_val["top1_accuracy"],
        "fp32_closed_set_test_top1": baseline_test["top1_accuracy"],
        "dataset": "Imagenette2-160, disjoint fixed balanced validation and test subsets",
        "run_manifest": run_manifest_path.name,
        "run_manifest_sha256": run_manifest_sha256,
        "freeze_batchnorm_running_statistics": args.freeze_batchnorm,
        "validation_per_class": args.validation_per_class,
        "runtime_environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "pytorch": torch.__version__,
            "numpy": np.__version__,
            "pillow": PIL_VERSION,
            "timm": timm.__version__,
            "threads": torch.get_num_threads(),
        },
        "results": results,
    }
    output = OUT_DIR / "task_qat_w4_w6_w8_results.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"fp32_closed_set_test_top1": baseline_test["top1_accuracy"], "results": [{"W": row["weight_bits"], "selected_epoch": row["selected_epoch_by_validation_accuracy"], "qat_test_top1": row["qat_test_top1_after_pack_roundtrip"], "weight_only_test_top1": row["weight_only_test_top1"], "export_logit_max_error": row["max_test_logit_error_before_vs_after_pack_roundtrip"], "payload_bytes": row["packed_weight_bytes"]} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
