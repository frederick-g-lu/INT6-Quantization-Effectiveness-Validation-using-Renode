# Accelerator Address Source Status

The human-provided Phase 1 decision identifies `0x40020000` as the accelerator
aperture from the EOS S3 datasheet. The datasheet citation or SDK-header
location has not yet been added to this repository, so the value is marked
`HUMAN_PROVIDED` in `config/project.yaml` pending that citation.

The alternative `0x40040000` is not selected. The repository still needs the
exact source location for the base address, fabric-bridge read/write latency,
and CPU/fabric clock domains.