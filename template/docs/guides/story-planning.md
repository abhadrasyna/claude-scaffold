# Story/epic planning (`docs/plan/`)

Moved from `AGENTS.md` by TE-6. Read this guide before you write, plan or change a story or epic.

Work above a single-sitting fix is tracked as a story (one coherent goal) or epic (2+ related stories) under `docs/plan/<slug>/` — see `docs/plan/README.md` for the per-task session steps ("Working a
story") and the file-set conventions, and `docs/plan/_TEMPLATE/README.md` for how to start one (`cp -r docs/plan/_TEMPLATE/story docs/plan/<slug>`). To write or rewrite a story, use the `story-writer`
skill. Structure, content and checkbox consistency are enforced at commit time by the `docs-plan-story-structure`/`docs-plan-story-content`/`docs-plan-checkbox-consistency` pre-commit hooks (see
`tooling/docs-plan/`) — a malformed plan folder fails the commit, not a later review. **Run `pre-commit install` once per clone**, or none of this repo's hooks run on `git commit` and the enforcement
above is only advisory (the two plan hooks existed in `tooling/docs-plan/` but were unregistered until 2026-11-18, so they had never run).
