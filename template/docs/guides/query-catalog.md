# Query catalog workflow

Use this guide for query work against any data source. Start with `queries/README.md` for the layout of the catalog. This guide gives the decision flow: reuse a query, write a new template, or promote
a query to a script.

## 1. Reuse before you write

Before you write a new query, read the index of the source: `queries/<source>/index.md`. The index is the cheapest check for whether the query shape exists. If a matching shape is listed, reuse that
template. Fill in different `{{placeholder}}` values. Do not create a near-duplicate file with different literal IDs or dates.

## 2. Check cached schema before you re-derive it

Before you re-derive a table or column shape from a live query, look in `knowledge/` for a schema note of that source. Use the note when it exists. Query the live source only when the schema is not
documented.

## 3. When no template matches, create one

Add a parameterized template. Do not save a one-off query with fixed IDs, dates or other values of one case. Save it as `queries/<source>/<slug>.<ext>` and add one row to `queries/<source>/index.md`,
so the next session finds it by reading one file.

## 4. Promote to a script only for post-processing

A template is enough when only the parameters change. Promote the query work to a script in `scripts/` only when the reuse needs code after the query runs: joins, pivots, report generation or
normalization. The trigger is the need for code, not a count of reuses.

## 5. Each team member owns their queries

The repo ships the empty `queries/` folder. Each team member adds their own templates. A template that other people reuse stays in `queries/`. A finding about the data (a gotcha, a join key) moves to
`knowledge/<topic>.md` and gets one line in `knowledge/README.md`.
