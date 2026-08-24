# QCRUZER v0.1 — Experimental Results

## Evidence class

`ARCHITECTURE_TEST`, `DETERMINISTIC_DYNAMICS`, and `STOCHASTIC_STRESS`.

These results establish software persistence/reconstruction behavior only.

## Phase-native object store

- 3 endogenous Kuramoto oscillators.
- `K = 3.4`.
- final order parameter approximately `r = 0.99347`.
- relational address bound to phase class + lineage commitment.
- exact readback: PASS.
- deliberate single-bit payload corruption: rejected.

## Complex wave snapshot

Full complex FFT snapshots were stored and reconstructed with IFFT.

- complex amplitude and phase preserved;
- reconstruction error near floating-point precision;
- tamper test rejected modified payload.

## Sparse spectral checkpoint

For 1024-bin complex snapshots, the first gate satisfying mean NRMSE <= 1% and retained spectral energy >= 99.99% was observed at:

- `K = 128` retained complex modes;
- retained spectral energy approximately `99.9944%`;
- mean NRMSE approximately `0.747%`;
- checkpoint approximately `2306 B` versus `16384 B` full complex FFT;
- compression approximately `7.10x`.

## FFT-free state memory

A compact QHTRI/Kuramoto state descriptor reconstructed the tested synchronized trajectory without using FFT as either the persistence representation or reconstruction mechanism.

Selected order: `1`.

- final `r = 0.9934706791199677`;
- mean complex NRMSE `1.984227335098495e-13`;
- max complex NRMSE `7.371946621417338e-13`;
- mean checkpoint size `520.875 B`;
- compression versus raw complex128 window approximately `31.45x`.

## Synchronization–compressibility stress map

18 scenarios were tested across coupling, detuning, noise, and phase-slip configurations.

- 17/18 met the `NRMSE < 1%` checkpoint gate;
- Spearman `r` versus checkpoint bytes among passing scenarios: `-0.5750195564719421`;
- Spearman `r` versus selected representation order: `-0.5324096006281578`;
- Spearman `r` versus reconstruction error over all scenarios: `-0.45205479452054803`.

The highest observed synchronization case in that map had approximately:

- `r_mean = 0.9942662`;
- order `1`;
- checkpoint `189 B`;
- NRMSE `0.006818`;
- compression versus raw complex window approximately `86.69x`.

The lowest synchronization case had approximately:

- `r_mean = 0.1903863`;
- order `6`;
- checkpoint `398 B`;
- NRMSE `0.009207`;
- compression approximately `41.17x`.

## Next falsification gate

Run a dense coupling scan through the synchronization transition with multiple seeds and perturbation families, then test whether checkpoint complexity exhibits a reproducible transition aligned with the order parameter rather than being an artifact of one trajectory family.
