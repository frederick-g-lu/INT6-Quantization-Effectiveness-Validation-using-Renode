# W4/W6 accuracy investigation and training audit

## Purpose

This note records why the first reported accuracy table looked implausibly
poor, what was corrected, which quantization-aware training experiment failed,
and what has to pass before a W6 result is used to support the paper. The
project's claim is conditional: W6 is useful only when a task-trained W6 model
meets a stated quality target and the measured system cost is better than CPU
and NPU alternatives.

## Evaluation audit

The archived checkpoint is `mobilenetv1_100.ra4_e3600_r224_in1k`, a 1,000-class
ImageNet model. Its stored timm configuration specifies bicubic interpolation,
224x224 input, a 0.875 crop fraction, and per-channel mean and standard
deviation of 0.5. The original evaluator used a 256-pixel short-side resize,
224 center crop, and the stored normalization. A second run with the model's
larger 256-pixel test input gave 71.6% full ImageNet-label top-1, so resolution
choice did not explain the low score.

The first README table reported 71.7% for FP32/W8, 28.6% for W6, and 0% for W4
by taking argmax over all 1,000 ImageNet logits while evaluating images from a
10-class subset. The class IDs were mapped to their ImageNet indices
correctly, so this was not a label-index bug. However, that metric penalizes a
prediction of any of the 990 classes absent from the closed-set task. For a
10-class deployment, the relevant metric is argmax over those 10 outputs (or,
preferably, a model with a task-specific 10-output head). On the exact original
sample, closed-set accuracy was:

| Model path | 1,000-class argmax | Ten-class restricted argmax |
| --- | ---: | ---: |
| FP32 | 71.7% | 98.5% |
| W8A8 | 71.7% | 98.4% |
| W6A8, original post-training fake quant | 28.6% | 70.3% |
| W4A8, original post-training fake quant | 0.0% | 9.9% |

This corrects the task metric but does not make the original W6 model accurate.
The W6 drop remains real on the closed-set comparison. The 71.7% number is a
valid full-label ImageNet score, but it was a poor headline metric for a
ten-class task and should not have been presented without the closed-set
result.

## First task-specific QAT attempt

To test whether quantization-aware fine-tuning could recover the loss, a
ten-output MobileNetV1 head was made by selecting the ten Imagenette class rows
from the archived 1,000-output head. The backbone and selected head were
fine-tuned for W8, W6, and W4 using per-output-channel affine weight
fake-quantization with a straight-through estimator and static per-tensor
affine A8 activation fake-quantization. Training used 2,000 balanced images,
calibration used 200 training images, and validation used 1,000 different
balanced images. Each width ran three epochs with a 0.5 cross-entropy / 0.5
teacher-distillation loss.

| Format | FP32 task teacher | QAT WnA8 | QAT weights with FP32 activations | Packed weight bytes |
| --- | ---: | ---: | ---: | ---: |
| W8A8 | 98.4% | 97.1% | 97.1% | 3,195,328 |
| W6A8 | 98.4% | 15.1% | 14.7% | 2,396,496 |
| W4A8 | 98.4% | 92.3% | 92.2% | 1,597,664 |

The non-monotonic W6 failure, between W8 at 97.1% and W4 at 92.3%, is not a
credible quantization conclusion. The run is preserved in
[`unfrozen_batchnorm_initial_run.json`](../tflm_project/results_v1/task_qat_w4_w6_w8/unfrozen_batchnorm_initial_run.json),
but it is excluded from the paper's positive or negative W6 claims.

The first QAT script had two uncontrolled training conditions: it updated
BatchNorm running statistics on a small 2,000-image sample, and it used a
different shuffled minibatch order for each bit width. Those defects made the
W4/W6/W8 comparison non-matched and made validation vulnerable to changed
running statistics. The training script was changed to use the same shuffled
minibatch order for all widths and to record validation accuracy after every
epoch. BatchNorm freezing was evaluated separately rather than assumed to be
the fix. The frozen-BatchNorm W6 pilot produced validation scores of 93.6%,
95.3%, and 92.3% over three epochs. A controlled unfrozen-BatchNorm W6 run,
with the same sample and minibatch order, produced 97.8%, 34.0%, and 97.4%.
Validation collapsed at epoch 2 while training loss continued to fall,
consistent with unstable BatchNorm running statistics on this small training
sample. Selecting epoch 1 using validation accuracy gave 96.8% on the disjoint
test subset. The final matched W4/W6/W8 run used unfrozen BatchNorm and
validation-based epoch selection; it did not claim that BatchNorm instability
was eliminated.

## Final matched task-specific QAT result

The final comparison starts from one task-specific ten-output teacher, uses
the same 2,000 training examples and minibatch order at each precision, and
selects a checkpoint by validation accuracy only. Static activation ranges
were calibrated on a 200-image subset of the training set. It uses disjoint
balanced 1,000-image validation and test subsets. Test accuracy was evaluated
after packed-weight export and code reconstruction.

| Format | Test correct | Test top-1 | Packed weight bytes | Selected epoch | FP32-activation control |
| --- | ---: | ---: | ---: | ---: | ---: |
| FP32 teacher | 990/1,000 | 99.0% | — | — | — |
| W8A8 | 981/1,000 | 98.1% | 3,195,328 | 2 | 98.1% |
| W6A8 | 968/1,000 | 96.8% | 2,396,496 | 1 | 96.9% |
| W4A8 | 944/1,000 | 94.4% | 1,597,664 | 3 | 94.7% |

At an illustrative 2,500,000-byte payload cap and 96% top-1 gate, W6 is the
only tested quantized width that fits and passes. This gate is post hoc and
must not be presented as preregistered. It demonstrates a conditional W6
storage/quality point on closed-set Imagenette, not a surface-defect model or
a hardware speed or energy advantage. The dataset split, sample selection,
checkpoints, packed bytes, layer scales, and run parameters are recorded in
the adjacent `task_qat_w4_w6_w8` artifacts.

The first exporter also recalculated scales from already-dequantized weights.
In the preliminary W8 run this changed logits by as much as 0.13450432 between
fake-quant inference and the packed/dequantized model. That is a confirmed
second implementation bug. The exporter now packs codes using the original
trained parameters and the same per-channel affine calculation used during
fake-quant inference. A four-image W6 check across all 28 quantized layers
passed packed-code round trips with zero decoded-weight error and zero logit
error before versus after removing the parametrizations. The full test-set
equivalence check passed for the controlled W6 run: packed codes passed all
28 layer round trips, maximum decoded-weight error was zero, and maximum logit
error on the 64-image equivalence sample was zero.

## Required checks before accepting the replacement table

1. Re-run PTQ and QAT widths on identical train, calibration, and held-out
   validation records; report full-label and task-label metrics separately.
2. Record train and validation accuracy after every epoch. A falling training
   loss alone is not evidence that quantization has been repaired.
3. Compare fake-quant model outputs with the model reconstructed from exported
   packed codes, scales, and zero points. Require matching layer codes and a
   documented numerical tolerance before reporting exported-model accuracy.
4. Confirm the W6 per-channel scale/zero-point calculation, 6-bit code bounds,
   bit packing, and unpacking for every layer. The present FPGA RTL uses signed
   two's-complement INT6 and does not implement the affine zero-point
   corrections in these QAT artifacts; they cannot be called RTL-compatible.
5. Keep the model-quality gate explicit. For a surface-defect detector, use
   defect recall at a fixed false-reject rate and lot/lighting holdouts; a
   generic top-1 score is not an operational acceptance metric.

## Research interpretation

The inline surface-inspection example has a real capacity-cliff hypothesis:
if a task-trained 4-million-parameter model is resident in a 3.5 MB on-chip
weight store at W6 but spills to external memory at W8, W6 could reduce
per-frame weight traffic at batch size one. That is only plausible on an FPGA
with the required local memory and MAC datapath. The EOS S3 eFPGA has 64 Kibit
RAM (8 KiB), so it cannot hold this example's model; it is a small bridge and
INT6-unpack prototype, not the target hardware for the 3.5 MB capacity-cliff
claim.

The published Zynq-7000 and Cyclone V measurements are bulk Cortex-A9 bridge
throughputs, not measurements of this project's accelerator and not EOS S3
measurements. Dividing a full model's payload by those rates estimates a
one-way copy only; it does not equal per-frame inference latency if weights
remain resident. A valid capacity-cliff experiment needs FPGA-local storage
large enough for the W6 model, sustained line-rate activation ingress,
per-frame p99 latency and jitter, measured energy per frame, and a quality
comparison against a CPU/NPU option. The Nordic Axon VWW figures and the
surface-inspection scenario are different workloads and must not be presented
as an apples-to-apples benchmark.
