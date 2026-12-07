# Repo conventions: markdown, artifacts and knowledge

Read this guide before you write a markdown file, save an export or a capture, or record a reusable finding.

## Markdown formatting

Write prose paragraphs filled to ≤200 characters per line, not hard-wrapped at ~80. A paragraph is one logical block of text with no mid-sentence line breaks up to the 200-char cap — reflow it as a
single flowing block, don't hand-wrap at whatever width happens to look right in this editor. This applies to every markdown file in this project (`AGENTS.md`, `CONTEXT.md`, `README.md`, skill files,
any future `docs/`), from the first file written. Code blocks, tables, and list-item structure are unaffected — this is a prose-wrapping rule, not a whole-file reformat.

## Artifact placement

Never leave a HAR capture or a CSV/JSON export at the repo root. Save it as the work happens, not as a later cleanup:

- A raw export or a HAR capture goes under `data/<source>/` (gitignored).
- A processed result goes under `output/` (gitignored).
- A reusable finding goes into `knowledge/<topic>.md`.

## Knowledge promotion

A fact that's reusable *beyond* the one case that surfaced it — a join-key convention, a table schema, a "where does field X actually live" finding — gets a short summary in `knowledge/<topic>.md`,
linking back to the source file under `data/` or `output/` instead of duplicating the narrative. Do this as the finding comes up, not as a retroactive cleanup pass.
