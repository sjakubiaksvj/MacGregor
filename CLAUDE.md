# MacGregor Quote Audit — project guide for Claude Code

The assignment, the data dictionary and the 16 sales beliefs:

- @data/TASK.md
- @data/DATA_GUIDE.md
- @data/hypotheses.csv

Deliverable: one offline file, `MacGregor-Quote-Audit.html`, that a regional sales manager can open by double-click, plus
`outputs/CORRELATIONS_BRIEF.md` for analysts. `python run_pipeline.py` rebuilds everything.

## Architecture

```
data/csv/*.csv ──► src/clean_data.py ──► clean_quotes (15,000 rows)  ┐
mappings/*.json ─┘   (6 traps fixed)      clean_part_lines (69,024)  ├─► src/evaluate_hypotheses.py ──► outputs/findings.json ──► ui/ (Vite) ──► MacGregor-Quote-Audit.html
                                                                      ┘    (16 beliefs, logits, LR)      outputs/CORRELATIONS_BRIEF.md
```

| Module | Role |
|---|---|
| `src/paths.py` | Repo-relative paths. CSVs from `$MACGREGOR_CSV_DIR`, then `data/csv/`, then `./csv/`. |
| `src/clean_data.py` | Two grains, never a flat table. Writes `build/*.csv` and `outputs/data_hygiene.json`. |
| `src/ai_enrichment.py` | Audited AI layer: part taxonomy, customer entity map, narrative cache. Offline by default. |
| `src/schemas.py` | Pydantic v2 contracts for every AI artefact. |
| `src/stats_utils.py` | Tests, logit fits (quote-clustered SEs on line models), LR tests, g-computation adjusted rates. |
| `src/evaluate_hypotheses.py` | One handler per belief → raw view, controlled view, verdict, limits, action. |
| `src/grounding.py` | Every number in narrative copy must trace to the findings it describes. |
| `src/brief.py` | Renders the analyst brief from findings.json. |
| `ui/` | React + TS + Vite + Tailwind, inlined into a single HTML by vite-plugin-singlefile. |
| `run_pipeline.py` | Clean → evaluate → test hooks → UI build → copy HTML to repo root (and Desktop with `--desktop`). |

## Data rules (do not break)

- `data/` is read-only. Never write, move or reformat anything in it.
- Never `Read`/`cat` `data/csv/quote_lines.csv` or `data/csv/stock.csv`; inspect CSVs only through Python (they are large).
- Join installed equipment on `equipment_number` (1:1). Joining on `imo_number` fans 74,329 lines out to 303,810 (4.09×).
- Decided win rate = Won / (Won + Closed Lost) = 40.23%. Abandoned (Inactive, closed Quote Follow-up, Cancelled) and open quotes are not losses.
- FREIGHT / HANDLING / DOC are charges, not parts: excluded from every part-level analysis.
- Customer names resolve through `mappings/customer_entity_map.json` (469 strings → 240 masters). Missing classification = tier `Unclassified`.
- The 2025-09-12 migration batch has fake dates: exclude it from turnaround and any time analysis.
- Stock is a single snapshot from after every quote was decided: never present it as causal.
- Follow `.claude/skills/hypothesis-protocol/SKILL.md` for any new belief: claim, grain, population, naive view, controlled view, effect + n + p, what the data cannot say.

## AI layer rules

- Default run is offline and deterministic: committed caches in `mappings/` are used as-is.
- `--refresh-ai` regenerates caches through the Anthropic SDK (`claude-opus-5-5`, structured outputs, Pydantic schemas) when `ANTHROPIC_API_KEY` is set.
- Narrative copy is accepted only if `src/grounding.py` finds every number in the facts; otherwise templates are used. The cache is keyed by `facts_hash`, so any change to the statistics makes it stale.

## UI rules

- Business titles lead every card; `Ref · H1` is only a small mono tag (searchable in Ctrl+K / Cmd+K).
- Style "Quote Audit night" (the user's choice, Dec 2026): deep-sea canvas `#07121D`, cards `#0D1B29` with 1px `#1B2F43` borders,
  rounded cards (`rounded-3xl`) and pill buttons. One gradient from the logo, sea blue `#5AA0DC` → foam `#8FD6C9` → sand `#F3C38A` →
  cargo orange `#F0784A`: used for one headline phrase, thin accent lines and the Try-it ring only. The logo is a navy anchor on a white tile; step numbers are white circles. The page opens with a short splash (logo, name, gradient line; skipped with reduced motion), and the 100 dots lean away from the mouse. Verdicts: forest = holds up,
  cargo orange = other cause, steel = partly, grey = can't tell. Plus Jakarta Sans (bold headings) + JetBrains Mono (bundled), tabular numbers.
- The overview is one simple page in four steps (100 quotes → five charts → belief by belief → what makes a quote win) plus "Can I trust this?".
  Keep the message plain; detail lives in the drawer, Explore, What to do and the data page.
- Chart colours are validated for colour blindness on the dark card (dataviz validator); text never wears a series colour.
- Banned: purple, neon, glassmorphism on content, blobs, emojis, decorative shadows.
- Navigation is `useState` + `location.hash` only. No BrowserRouter / `pushState` (Safari blocks it on `file://`).
- Everything (JS, CSS, fonts, data) is inlined; the file must work with no network.

## Cross-platform rules

- Python: `os.environ["PYTHONUTF8"] = "1"` and `encoding="utf-8"` on every file read and write; `pathlib` everywhere.
- Find npm with `shutil.which("npm")` (resolves `npm.cmd` on Windows).
- Desktop on Windows comes from `SHGetFolderPathW(CSIDL_DESKTOPDIRECTORY)` so OneDrive redirection works; `~/Desktop` on macOS.
- Line endings are LF (`.gitattributes`).

## Commands

```
python run_pipeline.py              # full rebuild (or: uv run python run_pipeline.py)
python run_pipeline.py --desktop    # also copy the HTML to the Desktop
python -m pytest                    # data quality, hypotheses, grounding
python -m src.evaluate_hypotheses   # statistics only
```
