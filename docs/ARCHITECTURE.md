# FinTransFlow — architecture notes (scaffold)

This document tracks **module boundaries** while the codebase is being implemented. See [`PROJECT_SCOPE.md`](./PROJECT_SCOPE.md) for product scope.

## Dual cores

- **Operations Core** — `backend/app/operations_core/` + `backend/app/api/v1/operations.py`
- **Translation Intelligence Core** — `backend/app/translation_intel_core/` + `backend/app/api/v1/translation_intel.py`

## Supporting packages

- **`data_pipeline/`** — offline corpus processing (parse → align → TM/glossary → preprocess).
- **`ml/`** — QE / routing training and inference, consumed by the Translation Intelligence Core.
- **`frontend/`** — Next.js operator experience.

## TODO

- Define cross-core contracts in `backend/app/shared/contracts.py`.
- Decide async job orchestration (queue, workers) vs. synchronous API paths.
- Document deployment topology (single service vs. split workers).
