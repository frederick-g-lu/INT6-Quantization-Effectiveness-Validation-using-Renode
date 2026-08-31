#include <cstdio>
#include <cstring>

#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_log.h"
#include "tensorflow/lite/micro/system_setup.h"
#include "tensorflow/lite/schema/schema_generated.h"

#if defined(USE_INT6)
    #include "model_data_int6.h"
    #define MODEL_ARRAY     mobilenet_v2_int6w_int8a_float32_tflite
    #define MODEL_ARRAY_LEN mobilenet_v2_int6w_int8a_float32_tflite_len
    #define MODEL_LABEL     "INT6W_INT8A"
#elif defined(USE_INT8)
    #include "model_data_int8.h"
    #define MODEL_ARRAY     mobilenet_v2_int8w_int8a_float32_tflite
    #define MODEL_ARRAY_LEN mobilenet_v2_int8w_int8a_float32_tflite_len
    #define MODEL_LABEL     "INT8W_INT8A"
#else
    #error "Define USE_INT6 or USE_INT8 (-DUSE_INT6 or -DUSE_INT8)"
#endif

constexpr int kTensorArenaSize = 512 * 1024;
alignas(16) static uint8_t tensor_arena[kTensorArenaSize];

using OpResolver = tflite::MicroMutableOpResolver<10>;

static TfLiteStatus RegisterOps(OpResolver& resolver) {
    TF_LITE_ENSURE_STATUS(resolver.AddConv2D());
    TF_LITE_ENSURE_STATUS(resolver.AddDepthwiseConv2D());
    TF_LITE_ENSURE_STATUS(resolver.AddAdd());
    TF_LITE_ENSURE_STATUS(resolver.AddReshape());
    TF_LITE_ENSURE_STATUS(resolver.AddAveragePool2D());
    TF_LITE_ENSURE_STATUS(resolver.AddFullyConnected());
    TF_LITE_ENSURE_STATUS(resolver.AddSoftmax());
    TF_LITE_ENSURE_STATUS(resolver.AddQuantize());
    TF_LITE_ENSURE_STATUS(resolver.AddDequantize());
    TF_LITE_ENSURE_STATUS(resolver.AddMul());
    return kTfLiteOk;
}

int main(void) {
    tflite::InitializeTarget();

    MicroPrintf("Model: %s", MODEL_LABEL);

    const tflite::Model* model = tflite::GetModel(MODEL_ARRAY);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        MicroPrintf("ERROR: Schema version mismatch");
        return -1;
    }

    OpResolver resolver;
    if (RegisterOps(resolver) != kTfLiteOk) {
        MicroPrintf("ERROR: Op registration failed");
        return -1;
    }

    tflite::MicroInterpreter interpreter(
        model, resolver, tensor_arena, kTensorArenaSize);

    if (interpreter.AllocateTensors() != kTfLiteOk) {
        MicroPrintf("ERROR: AllocateTensors failed");
        return -1;
    }

    MicroPrintf("Arena used: %d / %d bytes",
        (int)interpreter.arena_used_bytes(), (int)kTensorArenaSize);

    TfLiteTensor* input = interpreter.input(0);
    memset(input->data.int8, 0, input->bytes);

    MicroPrintf("Starting inference...");
    if (interpreter.Invoke() != kTfLiteOk) {
        MicroPrintf("ERROR: Invoke failed");
        return -1;
    }
    MicroPrintf("Inference complete.");

    TfLiteTensor* output = interpreter.output(0);
    int8_t max_val = output->data.int8[0];
    int    max_idx = 0;
    for (int i = 1; i < output->dims->data[1]; i++) {
        if (output->data.int8[i] > max_val) {
            max_val = output->data.int8[i];
            max_idx = i;
        }
    }
    MicroPrintf("Top-1 class: %d  raw_score: %d", max_idx, (int)max_val);

    while (1) { __asm volatile("wfi"); }
}
