# ADR-064: Verified-file descriptive band-spectrum observations

Date: 7 December 2026. Status: Proposed; E2e implemented, uncommitted for review.

## Decision

Add FileBandSpectrumAnalyzer in the existing file_analyzer module, with identity autonomous_mixing.file_band_spectrum_analyzer@1. Reuse verified single file capture, exact frame selection, metadata-only batch validation, UTC/identity handling and whole-batch return behavior from FileAudioAnalyzer through narrow private hooks. Keep the existing level identity, kernels, metrics and observation encodings unchanged.

Expose spectral_range_level_db@1 (unit dB re FS^2 (Welch)) over the exact whole-grid edges and relative_band_level_db@1 (unit dB) over each exact third-octave band. band_spectrum_definitions returns 27 existing MeasurementDefinition records for one source/window: one range and 26 relative values. Values come from E1b's full-grid kernel, once per artifact/frame window per call, even when only a subset is requested. No cache crosses calls or artifacts. No source, policy or observation record shape changes.

Compose with the existing AnalysisRouter by analyzer identity. A real-WAV test interleaves level and spectral jobs and checks original job order and each observation's own analyzer. Production runtime composition remains E2f. SciPy loads only on actual spectral estimation, preserving the existing level-only startup isolation check; the E1b numerical algorithm is unchanged.

## Nyquist contract clarification

The standalone kernel returns unavailable if its complete grid cannot be calculated. Existing core observation validation also forbids a requested frequency scope above its source Nyquist frequency, even for an unavailable result. Therefore the file analyzer refuses such a job as UNSUPPORTED during metadata validation, before clock or file access. A valid lower-band job can still return Unavailable if the full denominator grid cannot be calculated. No invalid observation or reduced-grid denominator is substituted. This is a necessary deviation from a literal reading of the plan's all-unavailable rule for a complete out-of-Nyquist request.

## Evidence and limits

Synthetic WAV tests cover kernel equality, metadata, exact time selection, one capture per artifact and one spectrum per window, unavailable cases, unsupported jobs before I/O, file-integrity failure without partial output, fresh IDs and clock errors, gain invariance on broadband material, fresh spectral values after a bell-filtered file and codec round-trip/reconstruction. A pre-edit byte pin protects representative legacy level observations. Three temporary-copy faults test identity, time selection and band lookup.

These are descriptive Welch estimates with fixed-grid normalization, leakage, zero-state/file boundaries and finite precision as documented by E1b. They are not raw whole-clip RMS, an IEC filter bank, a resonance diagnosis, confidence or perceptual validation. No study audio, provider call, MIDI operation, device installation or native EQ support is involved.
