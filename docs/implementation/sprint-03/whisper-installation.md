# `whisper.cpp` Native Apple Silicon & Metal Installation (`TSK-009`)

**Installer:** [`scripts/install_whisper_cpp.py`](../../../scripts/install_whisper_cpp.py)  
**Model Downloader:** [`scripts/download_whisper_models.py`](../../../scripts/download_whisper_models.py)  
**Evidence:** [`EVD-002-whisper-install.json`](../../evidence/checks/sprint-03/EVD-002-whisper-install.json), [`EVD-003-model-provenance.json`](../../evidence/checks/sprint-03/EVD-003-model-provenance.json)

---

## 1. Runtime & Compilation Architecture

- **Engine:** `whisper.cpp` (`ggml-org/whisper.cpp`, tag `v1.7.6`, MIT License).
- **Host Target:** Apple MacBook Air M5, `arm64`, `16.0 GiB` unified memory, macOS `27.2.1`.
- **Metal Compiler:** Apple Xcode Metal compiler toolchain (`/Applications/Xcode.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/metal`).
- **Build Configuration:** CMake `4.5.1` (installed inside the isolated virtual environment) configured `-DGGML_METAL=ON -DWHISPER_BUILD_TESTS=OFF -DBUILD_SHARED_LIBS=ON` using `-j8`.
- **Output Binaries:** Stored outside tracked source files in gitignored `data/tools/whisper.cpp/build/bin/whisper-cli` alongside `libggml-metal.dylib` and `libwhisper.1.7.6.dylib`.
- **Verification (`file` & `--help`):** Confirmed Mach-O 64-bit executable `arm64` supporting `--language`, `--output-json`, `--no-gpu`, and `--prompt`, with live logs reporting `ggml_metal_init: found device: Apple M5`.

## 2. Reproducible Setup Commands

```bash
apps/api/.venv/bin/python scripts/install_whisper_cpp.py
apps/api/.venv/bin/python scripts/download_whisper_models.py
```

Downloaded GGML weights are stored strictly inside gitignored `data/models/whisper/` (`*.bin` excluded in `.gitignore`) with verified SHA-1 and SHA-256 checksums.
