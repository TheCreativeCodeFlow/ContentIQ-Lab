# Branching Strategy

**Policy Authority:** [AGENTS.md](../../AGENTS.md)  

## Branch Hierarchy

| Branch Pattern | Purpose | Merge Target | Protection / Rules |
|---|---|---|---|
| `main` | Stable, tested, tagged milestone releases | N/A (release trunk) | Merge only validated sprint releases from `develop`; never push broken or incomplete work. |
| `develop` | Active sprint integration branch | `main` | Receives tested `feature/*`, `fix/*`, and `docs/*` branches. |
| `feature/<task-id>-<description>` | Individual feature implementation (e.g., `feature/tsk-006-ffmpeg-worker`) | `develop` | Push checkpoints to remote; merge when task tests & docs pass. |
| `fix/<task-id>-<description>` | Defect fixes | `develop` (or `main` hotfix) | Include regression test before merging. |
| `docs/<description>` | Documentation & evidence updates | `develop` or `main` | Must pass `python3 docs/scripts/validate_docs.py`. |
| `experiment/<description>` | Experimental AI/ML evaluations (Whisper/Hinglish/CV gates) | `develop` (only if gated criteria pass) | Keep synthetic/experimental fixtures isolated from personal DB. |

## Intermediate Checkpoints
For multi-day or lengthy tasks, push intermediate checkpoint commits prefixed clearly (e.g., `chore(tsk-006): WIP checkpoint ...`) to the `feature/*` branch so work is recoverable on GitHub without representing it as a stable release.
