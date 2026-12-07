# ste-lint

ste-lint checks markdown files against a short set of ASD-STE100 writing rules. It uses only the Python standard library.

## Usage

Run the tool from the `tooling/ste-lint` folder, or put that folder on `PYTHONPATH`.

```
python -m ste_lint [--warn-only] [--ignore GLOB]... FILE...
```

Each finding prints as one line: `<path>:<line>: <code>: <message>`. The exit code is 1 when there is a finding and 0 when there is none. With `--warn-only`, the exit code is always 0 for findings.

A path that does not exist, or a file that is not UTF-8, prints `error: <path>: <reason>` on stderr and gives exit code 2. The tool reads only `.md` files. It skips other files and prints a note on
stderr.

## Ignore list

Use `--ignore GLOB` to skip files. You can repeat the option. The tool also reads `.ste-lint-ignore` from the current folder when the file exists. Put one glob on each line. A glob matches the path as
you gave it, or the file name.

## Checks

| Code   | Check                                   |
| ------ | --------------------------------------- |
| STE001 | A sentence is longer than the guide.    |
| STE002 | A step or sentence uses a passive verb. |
| STE003 | A semicolon is in the text.             |
| STE004 | A contraction is in the text.           |
| STE005 | A Latin abbreviation is in the text.    |
| STE006 | A word has a preferred word.            |

The tool does not read code blocks. It does not check words against the STE dictionary.

## Limits

- The tool finds passive verbs by the form of the word. It can miss some and flag some that are not passive.
- Word counts are a guide. A long sentence is a warning and not an error.
- The tool does not check grammar or meaning.
- It cannot tell quoted text from your own text.
- The Claude Code hook reports only the paragraphs that an `Edit` changed. A `Write` reports the whole file. If the hook cannot find the new text in the file, it reports the whole file.
- In Claude Code, this hook and a reflow hook run at the same time. After a reflow, a line number can point to the old layout.

## Tests

```
.venv/bin/python -m pytest -c tooling/ste-lint/pytest.ini tooling/ste-lint/tests -q
```
