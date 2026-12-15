# ContentIQ Lab — Repository Agent & Engineering Instructions

This file persists permanent project rules for all development tasks, sprints, experiments, bug fixes, and documentation updates in **ContentIQ Lab**.

---

## 1. Permanent Git Version Control & GitHub Synchronisation Policy

You are explicitly authorised to commit and push project changes to the designated `ContentIQ-Lab` GitHub repository (`origin`: `https://github.com/TheCreativeCodeFlow/ContentIQ-Lab.git`) after completing every task.

### 1.1 Immediate Task Commit Policy
After completing **every individual task**:
1. Review changed files (`git status`, `git diff`).
2. Run applicable automated tests, linters, typechecks, and `python3 docs/scripts/validate_docs.py` (when `docs/` changes).
3. Update affected documentation and [docs/traceability.csv](./docs/traceability.csv).
4. Review staged changes and verify zero secrets, credentials, personal media, or local DB artifacts are included.
5. Create a meaningful Conventional Commit referencing task/requirement IDs.
6. Push the commit to GitHub (`git push`).
7. Verify the remote contains the pushed commit (`git rev-parse HEAD`, `git fetch origin`, `git ls-remote origin`).
8. Include the mandatory `GIT AND GITHUB SYNCHRONISATION` section in the completion report.

Do not wait until the end of an entire sprint to push code. For lengthy tasks, create clearly labeled intermediate checkpoint commits on the active task branch, and never represent incomplete checkpoints as a stable release.

### 1.2 Branching Strategy
- `main`: Stable, tested, and integrated application (tagged releases only).
- `develop`: Active integration branch.
- `feature/<task-id>-<description>`: Individual feature development (e.g., `feature/tsk-006-ffmpeg-worker`).
- `fix/<task-id>-<description>`: Bug fixes.
- `docs/<description>`: Documentation improvements.
- `experiment/<description>`: Experimental AI and ML work.

Integrate completed, tested task branches into `develop`. Merge validated sprint releases from `develop` into `main` while respecting any branch protection/review rules. Never bypass protection rules.

### 1.3 Commit Message Standard (Conventional Commits)
Use `<type>(<scope>): <summary>` with task and requirement IDs in the commit body when applicable (`feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `perf`, `build`). Avoid vague messages (`update`, `changes`, `final`, `done`, `new code`, `working`).

### 1.4 Release & Version Management
- Create annotated Git tags (`git tag -a vX.Y.Z -m "..."`) only for completed, validated milestones and push tags (`git push origin vX.Y.Z`).
- Semantic version roadmap:
  - `v0.1.0` — Application foundation (Sprint 1)
  - `v0.2.0` — Video and audio analysis
  - `v0.3.0` — Speech transcription
  - `v0.4.0` — Script and hook intelligence
  - `v0.5.0` — Analytics dashboard
- Maintain [CHANGELOG.md](./CHANGELOG.md) with version, release date, added features, improvements, bug fixes, database changes, breaking changes, and known limitations.

### 1.5 Files That Must NEVER Be Pushed
Never commit or push: `.env` files with real values, API keys, passwords, OAuth credentials, access tokens, private keys, personal videos, unpublished creator content, real audience data, local database files/backups, personal analytics exports, sensitive logs, machine identifiers, `node_modules/`, `.venv/`, build caches (`.next/`, `*.tsbuildinfo`), downloaded AI model weights, temporary processing files, or sensitive screenshots. Always inspect both tracked and untracked files before committing.

### 1.6 Git Safety Rules
Never run destructive Git commands without explicit user authorisation: no `git push --force`, no rewriting shared history, no deleting remote branches, no `git reset --hard` discarding unrelated local work, no overwriting another contributor's work, no disabling branch protection, and no credentials in logs or remote URLs. On unexpected remote divergence, `git fetch` and inspect before integrating.

### 1.7 Push Verification & Evidence
After every push, run verification commands (`git status`, `git branch --show-current`, `git log -1 --oneline`, `git rev-parse HEAD`, `git fetch origin`, `git ls-remote origin`), redact any credentials if present, and maintain [docs/version-control/](./docs/version-control/git-workflow.md). Avoid creating extra commits solely to record the hash of the previous commit.

### 1.8 Mandatory Completion Report Block
Every task, sprint, and phase report MUST include a dedicated **`GIT AND GITHUB SYNCHRONISATION`** section with:
`Repository`, `Repository visibility`, `Current branch`, `Completed task`, `Files changed`, `Commit message`, `Commit SHA`, `GitHub commit URL`, `Push status`, `Remote verification`, `Working tree status`, `Release tag`, and `Remaining unpushed commits`.

---

## 2. Architecture & Local Environment Guardrails
- Bind local M1–M3 services exclusively to `127.0.0.1` (`ADR-002`: API `127.0.0.1:8000`, Web `127.0.0.1:3001`, isolated PostgreSQL `127.0.0.1:5434`).
- Never modify, overwrite, transcode, or delete a creator's original `.mp4`/`.mov` files (`FR-004`, `NFR-003`).
- Keep synthetic/demo data (`is_demo = true`) strictly isolated from personal records.
- Do not introduce Redis, Celery, Ollama, Whisper, `pgvector`, or forecasting before their gated milestones (`M2`/`M3`/`M4`).
