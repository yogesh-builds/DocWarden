# DocWarden

**Local-first AI Python documentation generator, AST drift detector, and web dashboard.**

DocWarden keeps your Python docstrings in sync with your code without sending a single line of source code to external APIs. It combines Python's `ast` module, Git history (`PyDriller`), local LLMs (`Ollama`), and a strict parameter-hallucination validator to generate accurate Google-style docstrings, changelogs, and MkDocs sites.

---

## Key Features

- **AST Signature & Drift Detection:** Flags missing docstrings, undocumented parameters, and stale/extra parameters (`self` and `cls` handled automatically).
- **100% Local LLM Inference:** Runs via local [Ollama](https://ollama.com/) (default: `qwen2.5-coder:3b`) with zero API costs or cloud data exposure.
- **Hallucination Guard & 1-Retry Loop:** Cross-checks every generated docstring against the function's AST signature. If the model invents a nonexistent parameter, DocWarden rejects it and retries once with explicit corrective feedback.
- **Git-Aware Context & Changelogs:** Uses `PyDriller` to feed recent commit history into prompts and generate grouped Markdown changelogs (`feat`, `fix`, `refactor`, `docs`).
- **Safe AST File Patching:** Inserts or updates docstrings bottom-to-top while preserving comments and formatting, verifying valid Python syntax via `ast.parse()` before writing.
- **MkDocs Site Builder:** Generates `mkdocs.yml`, per-module API reference pages, and `changelog.md` in one command.
- **Local Web Dashboard:** Launch a bundled FastAPI + React + SQLite dashboard (`docwarden ui`) to run scans, inspect side-by-side docstring diffs, and track hallucination metrics across runs.

---

## Prerequisites

1. **Python 3.11+**
2. **[Ollama](https://ollama.com/download)** installed and running locally:

```bash
ollama pull qwen2.5-coder:3b
ollama serve
```

---

## Installation

```bash
pip install pydocwarden
```

Or install from source for local development:

```bash
git clone [https://github.com/yogesh-builds/DocWarden.git](https://github.com/yogesh-builds/DocWarden.git)
cd DocWarden
pip install -e ".[dev]"
```

---

## CLI Usage

| Command | Description |
| :--- | :--- |
| `docwarden check <path>` | Scan Python files and print a Rich table of docstring drift issues. |
| `docwarden generate <path>` | Preview AI-generated, AST-validated docstrings for drifted functions. |
| `docwarden generate <path> --write` | Safely patch accepted docstrings directly into `.py` files. |
| `docwarden changelog <path> -o CHANGELOG.md` | Generate a categorized Markdown changelog from Git history. |
| `docwarden docs <src> -o docs_site` | Generate an MkDocs Material site (`mkdocs.yml` + API pages + changelog). |
| `docwarden ui` | Start the local FastAPI + React dashboard at `http://127.0.0.1:8000`. |

### Quick Example

```bash
# 1. Detect docstring drift
docwarden check src/

# 2. Preview generated docstrings with a specific local model
docwarden generate src/ --model qwen2.5-coder:3b --limit 5

# 3. Apply validated docstrings to disk
docwarden generate src/ --write

# 4. Launch the local web dashboard
docwarden ui
```

---

## Architecture

```text
Python Source + Git Repo
          │
          ▼
   AST Analyzer & Drift Detector
          │
          ▼
   Ollama Local LLM + PyDriller Context
          │
          ▼
   Parameter Hallucination Validator (Reject + 1 Retry)
          │
     ┌────┴──────────────────────┐
     ▼                           ▼
Safe AST Patcher / MkDocs   SQLite + FastAPI + React UI
```

---

## Benchmark Results (`qwen2.5-coder:3b`)

Evaluated across 420 library functions from `requests`, `click`, and `flask` using `scripts/benchmark.py` (total runtime: ~80.5 min on local hardware):

| Repository | Functions | Attempt 1 Hallucination % | Post-Retry Hallucination % | Time (s) |
| :--- | :---: | :---: | :---: | :---: |
| `psf/requests` | 140 | 5.71% | 5.71% | 1790.4 |
| `pallets/click` | 140 | 0.71% | 0.71% | 1079.3 |
| `pallets/flask` | 140 | 0.71% | 0.0% | 1961.6 |
| **Overall** | **420** | **2.38%** | **2.14%** | **4831.3** |

- **97.86% (411/420)** of generated docstrings passed AST parameter validation (2.38% → 2.14% hallucination rate after 1 retry, 0.0% on Flask).
- **0%** hallucinated docstrings were written to disk—all 9 persistent rejections were safely blocked by the AST validator.

---

## License

MIT License — see [LICENSE](LICENSE) for details.