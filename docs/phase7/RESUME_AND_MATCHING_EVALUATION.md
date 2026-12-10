# Phase 7.1 — Resume Extraction & Job Matching Evaluation

## Improvements Implemented

- **Generalized Resume Parsing (`career_assistant/resume_parser.py`, `resume_profile.py`, `career_report.py`):**
  - Removed hardcoded project names (`Demand IQ`, `AI Newsletter Automation System`, `Iris Flower Detection`).
  - Implemented `parse_project_blocks()` supporting arbitrary titles, numbered headings, markdown headings, pipe/date titles, and bullet/multiline descriptions.
  - Added DOCX table extraction alongside paragraphs and explicit scanned/image-only PDF detection (`No extractable text found in the PDF. The document appears to be scanned or image-only; OCR is not currently supported.`).
  - Expanded section aliases (`summary`, `education`, `experience`, `internships`, `projects`, `skills`, `certifications`, `achievements`, `coding_profiles`) and inline/colon/dash heading parsing.
- **Categorized Skill Extraction & False-Match Guards (`career_assistant/job_matcher.py`):**
  - Unified single-source `SKILL_CATALOG` across `resume_profile.py`, `job_matcher.py`, and `career_report.py`.
  - Word/symbol boundary guards prevent `Java` inside `JavaScript`, `C` inside `CSS`/`Section C`, `Go` inside English prose (`"go to production"`), and `R` inside `R&D`.
  - Separated `SQL` (`sql`, `t-sql`, `pl/sql`) from `PostgreSQL` / `MySQL` to avoid double-counting.
- **Transparent Matching (`career_assistant/job_matcher.py`):**
  - Preserved `match_percentage` (`required_matched / total_required * 100`) for backward compatibility.
  - Added `preferred_skills`, `experience_alignment`, `skill_categories`, `skill_evidence`, and `weighted_match_score`:
    - When preferred skills exist: `0.80 * required_skill_coverage_pct + 0.20 * preferred_skill_coverage_pct`
    - Otherwise: `1.00 * required_skill_coverage_pct`
  - Retained explicit disclaimer that scores measure recognized technical skill overlap only, not a complete ATS score or hiring probability.

## Evaluation Results (8 Synthetic Fixtures)

Machine-readable output: [`resume_evaluation.json`](resume_evaluation.json)

| Fixture | Precision | Recall | F1 | Keyword Coverage % | Weighted Score | Experience Alignment |
|---|---:|---:|---:|---:|---:|---|
| `fresher` | 1.0 | 1.0 | 1.0 | 100.0% | 80.0 | `unspecified` |
| `experienced_swe` | 1.0 | 1.0 | 1.0 | 100.0% | 80.0 | `meets_requirement` |
| `ai_ml_engineer` | 1.0 | 1.0 | 1.0 | 100.0% | 80.0 | `meets_requirement` |
| `fullstack_developer` | 1.0 | 1.0 | 1.0 | 100.0% | 80.0 | `unspecified` |
| `data_analyst` | 1.0 | 1.0 | 1.0 | 83.33% | 83.33 | `unspecified` |
| `missing_sections` | 1.0 | 1.0 | 1.0 | 50.0% | 50.0 | `unspecified` |
| `unconventional_headings` | 1.0 | 1.0 | 1.0 | 75.0% | 75.0 | `unspecified` |
| `false_match_guard` | 1.0 | 1.0 | 1.0 | 100.0% | 100.0 | `unspecified` |

- **Aggregate Micro Metrics (63 skill predictions):** Precision = **1.0000**, Recall = **1.0000**, F1 = **1.0000** (`TP=63, FP=0, FN=0`).

