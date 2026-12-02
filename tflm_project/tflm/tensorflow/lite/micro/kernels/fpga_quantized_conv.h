#ifndef TENSORFLOW_LITE_MICRO_KERNELS_FPGA_QUANTIZED_CONV_H_
#define TENSORFLOW_LITE_MICRO_KERNELS_FPGA_QUANTIZED_CONV_H_

#include <cstdint>

#include "fpga_driver.h"
#include "tensorflow/lite/kernels/internal/common.h"
#include "tensorflow/lite/kernels/internal/reference/integer_ops/conv.h"
#include "tensorflow/lite/kernels/internal/runtime_shape.h"
#include "tensorflow/lite/kernels/internal/types.h"

namespace tflite {
namespace micro {
namespace fpga {

inline bool PackInt6(int8_t value, uint32_t lane, uint32_t* packed) {
  if (value < -32 || value > 31) {
    return false;
  }
  const uint32_t raw = static_cast<uint8_t>(value) & 0x3Fu;
  *packed |= raw << (lane * 6);
  return true;
}

inline int8_t AdjustActivation(int8_t value, int32_t input_offset,
                               bool* supported) {
  const int32_t adjusted = static_cast<int32_t>(value) + input_offset;
  if (adjusted < -128 || adjusted > 127) {
    *supported = false;
    return 0;
  }
  return static_cast<int8_t>(adjusted);
}

inline void StorePackedGroup(uint32_t packed, uint8_t* destination) {
  destination[0] = static_cast<uint8_t>(packed);
  destination[1] = static_cast<uint8_t>(packed >> 8);
  destination[2] = static_cast<uint8_t>(packed >> 16);
}

inline bool ConvPerChannel(
    const ConvParams& params, const int32_t* output_multiplier,
    const int32_t* output_shift, const RuntimeShape& input_shape,
    const int8_t* input_data, const RuntimeShape& filter_shape,
    const int8_t* filter_data, const RuntimeShape& bias_shape,
    const int32_t* bias_data, const RuntimeShape& output_shape,
    int8_t* output_data, uint8_t* scratch) {
  if (params.input_offset != 0 || params.weights_offset != 0) {
    return false;
  }

  const int batches = MatchingDim(input_shape, 0, output_shape, 0);
  const int input_height = input_shape.Dims(1);
  const int input_width = input_shape.Dims(2);
  const int filter_height = filter_shape.Dims(1);
  const int filter_width = filter_shape.Dims(2);
  const int filter_input_depth = filter_shape.Dims(3);
  const int output_depth = MatchingDim(filter_shape, 0, output_shape, 3);
  const int output_height = output_shape.Dims(1);
  const int output_width = output_shape.Dims(2);
  const int groups = (filter_height * filter_width * filter_input_depth + 3) / 4;
  uint8_t* packed_weights = scratch;
  int8_t* activation_groups = reinterpret_cast<int8_t*>(scratch + groups * 3);

  for (int batch = 0; batch < batches; ++batch) {
    for (int out_y = 0; out_y < output_height; ++out_y) {
      const int in_y_origin = out_y * params.stride_height -
                              params.padding_values.height;
      for (int out_x = 0; out_x < output_width; ++out_x) {
        const int in_x_origin = out_x * params.stride_width -
                                params.padding_values.width;
        for (int out_channel = 0; out_channel < output_depth; ++out_channel) {
          bool supported = true;
          for (int group = 0; group < groups; ++group) {
            uint32_t packed = 0;
            for (int lane = 0; lane < 4; ++lane) {
              const int flat = group * 4 + lane;
              int8_t weight = 0;
              int8_t activation = 0;
              if (flat < filter_height * filter_width * filter_input_depth) {
                const int filter_y = flat / (filter_width * filter_input_depth);
                const int filter_x =
                    (flat / filter_input_depth) % filter_width;
                const int input_channel = flat % filter_input_depth;
                weight = filter_data[Offset(filter_shape, out_channel,
                                            filter_y, filter_x, input_channel)];
                const int in_y = in_y_origin +
                                 params.dilation_height_factor * filter_y;
                const int in_x = in_x_origin +
                                 params.dilation_width_factor * filter_x;
                if (in_x >= 0 && in_x < input_width && in_y >= 0 &&
                    in_y < input_height) {
                  activation = AdjustActivation(
                      input_data[Offset(input_shape, batch, in_y, in_x,
                                        input_channel)],
                      params.input_offset, &supported);
                }
              }
              supported = PackInt6(weight, lane, &packed) && supported;
              activation_groups[group * 4 + lane] = activation;
            }
            StorePackedGroup(packed, packed_weights + group * 3);
          }
          if (!supported) {
            return false;
          }
          int32_t acc = fpga_dot_product(
              packed_weights, activation_groups, groups, 0);
          if (bias_data) {
            acc += bias_data[out_channel];
          }
          acc = MultiplyByQuantizedMultiplier(
              acc, output_multiplier[out_channel], output_shift[out_channel]);
          acc += params.output_offset;
          acc = std::max(acc, params.quantized_activation_min);
          acc = std::min(acc, params.quantized_activation_max);
          output_data[Offset(output_shape, batch, out_y, out_x, out_channel)] =
              static_cast<int8_t>(acc);
        }
      }
    }
  }
  return true;
}

inline bool DepthwiseConvPerChannel(
    const DepthwiseParams& params, const int32_t* output_multiplier,
    const int32_t* output_shift, const RuntimeShape& input_shape,
    const int8_t* input_data, const RuntimeShape& filter_shape,
    const int8_t* filter_data, const RuntimeShape& bias_shape,
    const int32_t* bias_data, const RuntimeShape& output_shape,
    int8_t* output_data, uint8_t* scratch) {
  if (params.input_offset != 0 || params.weights_offset != 0) {
    return false;
  }

  const int batches = MatchingDim(input_shape, 0, output_shape, 0);
  const int input_height = input_shape.Dims(1);
  const int input_width = input_shape.Dims(2);
  const int filter_height = filter_shape.Dims(1);
  const int filter_width = filter_shape.Dims(2);
  const int output_depth = MatchingDim(filter_shape, 3, output_shape, 3);
  const int output_height = output_shape.Dims(1);
  const int output_width = output_shape.Dims(2);
  const int groups = (filter_height * filter_width + 3) / 4;
  uint8_t* packed_weights = scratch;
  int8_t* activation_groups = reinterpret_cast<int8_t*>(scratch + groups * 3);

  for (int batch = 0; batch < batches; ++batch) {
    for (int out_y = 0; out_y < output_height; ++out_y) {
      const int in_y_origin = out_y * params.stride_height -
                              params.padding_values.height;
      for (int out_x = 0; out_x < output_width; ++out_x) {
        const int in_x_origin = out_x * params.stride_width -
                                params.padding_values.width;
        for (int channel = 0; channel < output_depth; ++channel) {
          bool supported = true;
          const int input_channel = channel / params.depth_multiplier;
          for (int group = 0; group < groups; ++group) {
            uint32_t packed = 0;
            for (int lane = 0; lane < 4; ++lane) {
              const int flat = group * 4 + lane;
              int8_t weight = 0;
              int8_t activation = 0;
              if (flat < filter_height * filter_width) {
                const int filter_y = flat / filter_width;
                const int filter_x = flat % filter_width;
                weight = filter_data[Offset(filter_shape, 0, filter_y,
                                            filter_x, channel)];
                const int in_y = in_y_origin +
                                 params.dilation_height_factor * filter_y;
                const int in_x = in_x_origin +
                                 params.dilation_width_factor * filter_x;
                if (in_x >= 0 && in_x < input_width && in_y >= 0 &&
                    in_y < input_height) {
                  activation = AdjustActivation(
                      input_data[Offset(input_shape, batch, in_y, in_x,
                                        input_channel)],
                      params.input_offset, &supported);
                }
              }
              supported = PackInt6(weight, lane, &packed) && supported;
              activation_groups[group * 4 + lane] = activation;
            }
            StorePackedGroup(packed, packed_weights + group * 3);
          }
          if (!supported) {
            return false;
          }
          int32_t acc = fpga_dot_product(
              packed_weights, activation_groups, groups, 0);
          if (bias_data) {
            acc += bias_data[channel];
          }
          acc = MultiplyByQuantizedMultiplier(
              acc, output_multiplier[channel], output_shift[channel]);
          acc += params.output_offset;
          acc = std::max(acc, params.quantized_activation_min);
          acc = std::min(acc, params.quantized_activation_max);
          output_data[Offset(output_shape, batch, out_y, out_x, channel)] =
              static_cast<int8_t>(acc);
        }
      }
    }
  }
  return true;
}

}  // namespace fpga
}  // namespace micro
}  // namespace tflite

#endif  // TENSORFLOW_LITE_MICRO_KERNELS_FPGA_QUANTIZED_CONV_H_
