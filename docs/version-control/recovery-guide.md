# Git & GitHub Recovery Guide

**Policy Authority:** [AGENTS.md](../../AGENTS.md)  

## 1. Recovering from a Failed Push
1. **Never discard or reset local commits.** Your committed work remains safe in local `.git`.
2. Inspect network/auth error (`git remote -v`, proxy variables, credential helper).
3. Fetch remote state before retrying:
   ```bash
   git fetch origin
   git status
   ```
4. If the remote branch advanced unexpectedly (`non-fast-forward`), inspect divergence (`git log --oneline --left-right HEAD...origin/<branch>`) and integrate cleanly (`git merge` or `git rebase` only on unshared local feature branches—never rewrite shared `main`/`develop` history).
5. Retry `git push origin <branch>` and confirm with `git ls-remote origin`.

## 2. Removing an Accidentally Staged Secret or Media File (Before Push)
```bash
# Unstage without deleting working copy
git reset HEAD <file>
# Add pattern to .gitignore and re-check
git status
```
If already committed locally *before* pushing, amend/reset only the unpushed local commit (`git reset --soft HEAD~1`), remove the sensitive file from staging, add to `.gitignore`, and re-commit. If ever pushed to GitHub, **rotate/revoke any exposed credentials immediately** before cleaning history.

## 3. Restoring Local PostgreSQL After Clone on a New Machine
```bash
cp .env.example .env
./infrastructure/postgres/start_local_pg.sh
cd apps/api && .venv/bin/alembic upgrade head
```
