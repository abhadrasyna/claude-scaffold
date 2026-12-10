# queries/

The catalog of parameterized query templates. The scaffold ships this folder empty. Each team member adds their own templates.

## Layout

```
queries/
  README.md              this file
  <source>/              one folder for each data source (a database, an API, a log tool)
    index.md             one row for each template: file, purpose, placeholders
    <slug>.<ext>         one template, in the native language of the source
```

## Rules

- A template has `{{placeholder}}` values. It never has the fixed IDs, dates or customers of one case.
- Add a row to `<source>/index.md` when you add a template. Read the index before you write a new query.
- Promote a query to a script only when the reuse needs post-processing code.
- Read `docs/guides/query-catalog.md` for the full workflow.
- A finding about the data goes to `knowledge/<topic>.md`, not to this folder.
