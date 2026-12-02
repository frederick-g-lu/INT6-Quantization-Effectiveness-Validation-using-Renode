#!/usr/bin/env python3
"""Independently compare every saved raw code with AIMET quantize() output."""
from pathlib import Path
import argparse, json, sys, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_complete_aimet_weights import ROOT, build_sim
from aimet_common import libpymo
from aimet_torch.qc_quantize_op import QcQuantizeWrapper

def main():
 p=argparse.ArgumentParser(); r=ROOT/'results_v1'; m=ROOT/'models_v1'
 p.add_argument('--npz',type=Path,default=r/'mobilenet_v1_int6_complete_weights.npz'); p.add_argument('--model',type=Path,default=m/'mobilenet_v1_int6w_int8a_float32.pth'); p.add_argument('--encodings',type=Path,default=m/'mobilenet_v1_int6w_int8a_float32_torch.encodings'); p.add_argument('--config',type=Path,default=m/'aimet_config.json'); p.add_argument('--input-size',type=int,default=224); a=p.parse_args()
 saved=np.load(a.npz,allow_pickle=False); sim=build_sim(a.model,a.encodings,a.config,a.input_size); compared=bad=0; first=None; maxdiff=0
 for name,module in sim.model.named_modules():
  if not isinstance(module,QcQuantizeWrapper) or not hasattr(module._module_to_wrap,'weight') or module._module_to_wrap.weight is None: continue
  actual=(module.param_quantizers['weight'].quantize(module._module_to_wrap.weight.detach(),libpymo.RoundingMode.ROUND_NEAREST).cpu().numpy().astype(np.int16)&0x3f).astype(np.uint8)
  if name not in saved or saved[name].shape != actual.shape: raise RuntimeError(f'missing/shape mismatch: {name}')
  delta=np.abs(saved[name].astype(np.int16)-actual.astype(np.int16)); n=int(np.count_nonzero(delta)); compared+=actual.size; maxdiff=max(maxdiff,int(delta.max()))
  if n and first is None:
   ix=tuple(np.argwhere(delta)[0]); first={'layer':name,'index':ix,'saved':int(saved[name][ix]),'actual':int(actual[ix])}
  bad+=n
 print(json.dumps({'number_compared':compared,'mismatches':bad,'first_mismatch':first,'maximum_discrepancy':maxdiff},indent=2)); raise SystemExit(bool(bad))
if __name__=='__main__': main()
