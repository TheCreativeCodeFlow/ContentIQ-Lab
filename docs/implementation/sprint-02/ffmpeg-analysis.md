# FFmpeg Technical Analysis Engine (`FR-005`)

**Modules:** `apps/api/app/services/analyzers/` (`probe.py`, `silence.py`, `black.py`, `loudness.py`, `scene.py`, `pipeline.py`)

---

## 1. Installed Capabilities & Protocol Hardening

Verified against bundled `static-ffmpeg` `7.0` (`darwin_arm64`, `--enable-gpl`) in [`EVD-001-baseline.txt`](../../evidence/checks/sprint-02/EVD-001-baseline.txt):
- `silencedetect` (`A->A`)
- `blackdetect` (`V->V`)
- `ebur128` (`A->N`, EBU R128 loudness & sample/true peak scanner)
- `scdet` (`V->V`, frame scene-change detector)

All FFmpeg runs enforce `-nostats -hide_banner -protocol_whitelist file,pipe` so FFmpeg cannot open network sockets (`http://`, `rtmp://`, etc.). Original `.mp4`/`.mov` files are opened read-only and verified bit-for-bit via SHA-256 before and after analysis.

## 2. Single-Pass Decode Architecture

Instead of decoding video and audio four separate times, `pipeline.py` runs at most **two passes**:
1. **Audio Pass (when `audio_present == True`):**
   `[0:a:{idx}]asplit=2[a_sil][a_ebur];[a_sil]silencedetect=...[out_sil];[a_ebur]ebur128=peak=sample+true[out_ebur]`
2. **Video Pass (when `has_video == True`):**
   `[0:v:0]split=2[v_blk][v_scd];[v_blk]blackdetect=...[out_blk];[v_scd]scdet=...[out_scd]`

## 3. Detector Specifications & Units

| Detector | Filter & Output Units | Edge Cases & Analytical Discipline |
|---|---|---|
| **Silence (`silence.py`)** | `silencedetect=n={db}dB:d={sec}` -> timestamps (`ms`), duration (`s`), % | Clamps unclosed trailing `silence_start` at `duration_ms` (`reached_eof: true`); detects `entirely_silent` clips; frames output as pacing review rather than defect. |
| **Black Frames (`black.py`)** | `blackdetect=d={sec}:pic_th={ratio}:pix_th={luma}` -> timestamps (`ms`), duration (`s`) | Distinguishes brief fades/transitions (`<1.0s` `info`) from sustained intervals (`>=1.0s` `warning`); explicitly notes intentional fades are valid. |
| **Loudness (`loudness.py`)** | `ebur128=peak=sample+true` -> Integrated (`LUFS`), LRA (`LU`), Momentary Max (`LUFS`), Short-Term Max (`LUFS`), Sample Peak (`dBFS`), True Peak (`dBTP`) | Treats `-inf` peaks and `-70.0 LUFS` floor explicitly as `unavailable` (`digital_silence_floor`); flags `true_peak_clipping` above `-1.0 dBTP` headroom threshold without fabricating platform targets; skips cleanly on audio-less videos (`audio_unavailable`). |
| **Scene Cuts (`scene.py`)** | `scdet=threshold={val}` -> cut timestamp (`ms`), score (`scd_score`), median/avg/longest shot (`ms`) | Deduplicates double triggers `<40ms`; explicitly states scene frequency is structural metadata, never viewer retention or editing quality. |
