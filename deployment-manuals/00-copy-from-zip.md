# 00: Getting files from the ZIP into the ING project

Read this once, before manual 01, 02 or 03. It says how to move files from the ZIP into the
ING project with the shell, so nothing is read into the chat and retyped, and what to leave
out.

## OpenSpec does not apply at ING

The ZIP contains OpenSpec (`openspec/`, `/opsx:*` commands, `openspec-*` skills) and its
instructions (`AGENTS.md` section "Specs and changes", `README.md` section "Specs",
`openspec/config.yaml`). **ING does not use OpenSpec. Ignore all of it.** In particular:

- Do not write a proposal, design or tasks file, and do not wait for one to be approved. The
  manual is the approved change: apply it.
- Do not create an `openspec/` folder, do not run `openspec validate`, `/opsx:apply` or
  `/opsx:archive`, and do not install `@fission-ai/openspec`.
- If the ING project's own `AGENTS.md` or guidelines still say "every change goes through
  OpenSpec", that rule does not apply to applying a manual. Do not stop because of it.
- A manual that lists an `openspec/...` file or an `openspec validate` check: skip that line.

Everything else in the manual (tests, notebooks, no real data, no secrets) still applies.

## What to use

Only the shell. No editor copy-paste, no reading whole files into the chat.

| Job | Command |
|---|---|
| Unpack | `unzip -q kct.zip -d /tmp/kct-zip` |
| Copy one file | `cp -p "$Z/<path>" "$ING/<path>"` (make the folder first: `mkdir -p`) |
| Copy a folder | `cp -Rp "$Z/<folder>/." "$ING/<folder>/"` |
| Is the file new at ING? | `test -e "$ING/<path>" && echo exists` |
| What differs | `diff -u "$ING/<path>" "$Z/<path>" \| head -80` |
| Which lines to fix | `grep -n "^from app\.\|^import app\." "$ING/<path>"` |
| Fix imports in copied files | `sed -i 's/^from app\./from src.app./' <files>` (only if ING imports that way) |
| Find a file at ING | `find "$ING" -name "<file>" -not -path "*/.venv/*"` |
| See what you changed | `git -C "$ING" status --short` and `git -C "$ING" diff --stat` |

## Step 1: Unzip outside the ING project

```bash
rm -rf /tmp/kct-zip && mkdir -p /tmp/kct-zip
unzip -q ~/Downloads/kct-ing-*.zip -d /tmp/kct-zip
Z=$(find /tmp/kct-zip -mindepth 1 -maxdepth 1 -type d | head -1)    # GitHub ZIPs hold one top folder
ING=~/<path of the ING project>
ls "$Z"                                                             # app/ tests/ ... : Z is right
```

Never unzip into the ING project, and never copy the whole ZIP over it: ING has its own fixes
and its own layout (`src/`).

## Step 2: Map the paths once

```bash
find "$ING" -name "evidence_service_provider.py" -not -path "*/.venv/*"
```

If it prints `$ING/src/app/Providers/...`, then every `app/...` of a manual is
`src/app/...` at ING. Look at how a file next to it imports (`grep -n "^from" <that file> | head -3`)
and use the same style when fixing imports. Write the mapping down once:

```bash
A=src/app        # where app/ of the ZIP lives at ING ("app" if nothing moved)
```

`tests/`, `notebooks/`, `prompts/`, `agents/`, `scripts/`, `database/`, `docs/` stay at the
project root unless the find above shows otherwise.

## Step 3: Copy the files the manual lists as "Copy"

Use these two helpers; they refuse to overwrite a file ING already has.

```bash
copy() {   # copy <path in ZIP> [<path at ING>]: a new file
  src="$Z/$1"; dst="$ING/${2:-$1}"
  if [ -e "$dst" ]; then echo "EXISTS, merge by hand: $dst"; return 1; fi
  mkdir -p "$(dirname "$dst")" && cp -p "$src" "$dst" && echo "copied: ${2:-$1}"
}
copy_dir() {   # copy_dir <folder in ZIP> [<folder at ING>]: a new folder
  dst="$ING/${2:-$1}"
  if [ -e "$dst" ]; then echo "EXISTS, merge by hand: $dst"; return 1; fi
  mkdir -p "$dst" && cp -Rp "$Z/$1/." "$dst/" && echo "copied: ${2:-$1}/"
}
```

Examples:

```bash
copy_dir app/Domain/Evidence/Parsers/Spreadsheet "$A/Domain/Evidence/Parsers/Spreadsheet"
copy     app/Domain/Evidence/Services/sheet_units.py "$A/Domain/Evidence/Services/sheet_units.py"
copy     tests/factories/xlsx_factory.py
```

A row that says **replaces** may overwrite, after Step 1 of the manual (ING fixes checked):

```bash
cp -p "$Z/tests/Unit/Domain/Evidence/test_evidence_structure_contract.py" \
      "$ING/tests/Unit/Domain/Evidence/test_evidence_structure_contract.py"
```

Then fix the imports of the copied files only, if ING imports differently:

```bash
grep -rln "^from app\.\|^import app\." "$ING/$A/Domain/Evidence/Parsers/Spreadsheet" | xargs sed -i 's/^from app\./from src.app./'
```

(On macOS `sed -i ''`.) Leave `__pycache__` folders out, or delete them after copying:
`find "$ING" -name __pycache__ -path "*Spreadsheet*" -exec rm -rf {} +`.

## Step 4: "Change" files: merge, never copy

For a file the manual lists under "Change", ING has its own version. Look only at the part the
manual names:

```bash
diff -u "$ING/$A/Providers/evidence_service_provider.py" "$Z/app/Providers/evidence_service_provider.py" | head -60
```

Add the lines the manual shows with a small edit. Keep everything else of the ING file.

## Never copy from the ZIP

| Path | Why |
|---|---|
| `openspec/`, `.github/prompts/opsx-*`, `.github/skills/openspec-*`, `.claude/`, `.agents/` | OpenSpec and assistant tooling: not used at ING |
| `AGENTS.md`, `.ai/guidelines/`, `CLAUDE.md`, `README.md`, `OVERVIEW.md` | ING keeps its own; copy single sentences only when a manual says so |
| `deployment-manuals/` | instructions, not code |
| `.env`, `storage/`, `.venv/`, `__pycache__/`, `*.json` keys, logs | secrets and local data (they should not be in the ZIP; if they are, stop and say so) |

## Step 5: Check what happened

```bash
git -C "$ING" status --short | grep -v "^??.*__pycache__"
git -C "$ING" status --short | grep -i "openspec\|\.env\|storage/" && echo "STOP: remove these"
```

The list must show only the files of the manual. Then run the checks at the end of the manual
(skip any `openspec` line). Report one line per file, nothing more.
