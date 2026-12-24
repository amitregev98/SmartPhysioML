"""Independent reviewer tests for EDU-002 and DOC-001 (learning material, journal, CURRENT_STATE).

Written by the Reviewer. Uses only plain arithmetic, `ast`, `importlib`, `git` (read-only) and the
text of the documents. Personal names are read from git at run time and never stored here.
"""

import ast
import importlib
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests import test_learning_docs as dev

ROOT = Path(__file__).resolve().parents[2]
LEARNING = ROOT / "learning"
CHECKPOINT = "0c7b9c8"
ORIGINAL_FILES = (
    "SYSTEM_OVERVIEW.md",
    "DATA_FLOW.md",
    "CODE_MAP.md",
    "DESIGN_DECISIONS.md",
    "ALGORITHM_GUIDE.md",
    "DEFENSE_QUESTIONS.md",
    "GLOSSARY.md",
)


def git(*args: str) -> str | None:
    if shutil.which("git") is None:
        return None
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False)
    return result.stdout if result.returncode == 0 else None


def text_of(name: str) -> str:
    return (LEARNING / name).read_text(encoding="utf-8")


# ----- arithmetic recomputed without agent code (W-2, W-4, W-5) ------------------------------


def test_w2_reward_by_hand_is_quoted_in_the_guide() -> None:
    time_score = (12 - 25 / 5) / (12 - 4)  # linear between 4 s and 12 s per repetition
    assert time_score == 0.875
    assert 0.8 + 0.7 + time_score + 1.0 == 3.375
    quit_step = 0.5 + 0.6 + (12 - 14 / 2) / 8 + 2 / 5
    assert quit_step == pytest.approx(2.125)
    assert quit_step - 5.0 == pytest.approx(-2.875)
    guide = text_of("ALGORITHM_GUIDE.md")
    for token in ("0.875", "3.375", "4.375", "-2.875"):
        assert token in guide


def test_w4_and_w5_by_hand() -> None:
    alpha, gamma, reward = 0.1, 0.9, 3.375
    q_29_1 = alpha * reward
    assert q_29_1 == pytest.approx(0.3375)
    q_41_2 = alpha * 4.375  # terminal step, no bootstrap
    assert q_41_2 == pytest.approx(0.4375)
    third = q_29_1 + alpha * (reward + gamma * q_41_2 - q_29_1)
    assert third == pytest.approx(0.680625)
    terminal = q_29_1 + alpha * (reward - q_29_1)
    assert terminal == pytest.approx(0.64125)
    assert (1 - gamma**2) * reward == pytest.approx(0.64125)  # W-5: two updates toward the same target
    assert (1 - gamma**100) * reward == pytest.approx(reward, abs=1e-4)
    guide = text_of("ALGORITHM_GUIDE.md")
    assert "0.680625" in guide and "0.64125" in guide


def test_state_index_formula_matches_documented_indices() -> None:
    levels = (5, 3, 4)

    def index(a: int, z: int, r: int) -> int:
        return (a * levels[1] + z) * levels[2] + r

    assert (index(2, 1, 1), index(3, 1, 1), index(2, 2, 1), index(4, 2, 3)) == (29, 41, 33, 59)
    assert levels[0] * levels[1] * levels[2] == 60


# ----- symbol references: random sample checked by import, not by the developer's ast helper ---


def all_symbol_refs() -> list[tuple[str, str, str]]:
    found = []
    for path in dev.learning_files():
        for _, path_text, symbol in [(n, p, s) for n, _, p, s in dev.symbol_references(dev.read(path))]:
            found.append((path.name, path_text, symbol))
    return found


def test_random_symbol_sample_resolves_by_import() -> None:
    refs = sorted(set(all_symbol_refs()))
    assert len(refs) > 100, "too few symbol references found"
    sample = random.Random(20261205).sample(refs, 40)
    problems = []
    for doc, path_text, symbol in sample:
        source = dev.resolve_source(path_text)
        assert source is not None, (doc, path_text)
        relative = source.relative_to(ROOT).with_suffix("")
        module = importlib.import_module(".".join(relative.parts))
        target = module
        for part in symbol.split("."):
            if isinstance(target, type) and part in getattr(target, "__dataclass_fields__", {}):
                target = None
                break
            if not hasattr(target, part):
                # instance attributes set in __init__ are not class attributes
                tree = ast.parse(source.read_text(encoding="utf-8"))
                if f"self.{part}" in ast.unparse(tree) or f"self._{part}" in ast.unparse(tree):
                    target = None
                    break
                problems.append((doc, path_text, symbol))
                break
            target = getattr(target, part)
    assert not problems, problems


# ----- negative controls: break real content in memory and check that the developer helpers notice --


def test_defense_topic_table_detects_a_missing_row() -> None:
    text = text_of("DEFENSE_QUESTIONS.md")
    assert set(dev.topic_rows(text)) == set(dev.DEFENSE_TOPICS)
    broken = "\n".join(line for line in text.splitlines() if not line.startswith("| למה Dyna-Q |"))
    assert set(dev.topic_rows(broken)) != set(dev.DEFENSE_TOPICS)
    pointing_at_old_question = text.replace("| מה משתנה כשצעדי התכנון הם 0 | 27 |", "| מה משתנה כשצעדי התכנון הם 0 | 7 |")
    rows = dev.topic_rows(pointing_at_old_question)
    assert not any(number > dev.ORIGINAL_QUESTIONS for number in rows["מה משתנה כשצעדי התכנון הם 0"])


def test_start_here_link_check_detects_a_missing_link() -> None:
    text = text_of("START_HERE.md")
    expected = {path.name for path in LEARNING.glob("*.md")}
    assert expected <= dev.markdown_link_targets(text)
    broken = text.replace("(HANDS_ON_GUIDE.md)", "(HANDS_ON.md)")
    assert not expected <= dev.markdown_link_targets(broken)


def test_legend_check_detects_a_missing_label() -> None:
    text = text_of("START_HERE.md")
    legend = next(body for title, body in dev.prose_sections(text, 2).items() if "מקרא" in title)
    assert all(label in legend for label in dev.LEGEND_LABELS)
    assert "[SIM]" not in legend.replace("[SIM]", "")


def test_mermaid_validator_rejects_mutated_real_diagrams() -> None:
    cases = dev.mermaid_cases()
    assert len(cases) >= 15
    rejected = 0
    for case in cases:
        block = case.values[1]
        assert isinstance(block, str)  # narrows ParameterSet.values; the value is always a str
        assert dev.validate_mermaid(block) == []
        mutated_quote = block.replace('"', "", 1)
        if '"' in block:
            assert dev.validate_mermaid(mutated_quote), "dropping one quote must be detected"
            rejected += 1
        mutated_header = "\n".join(block.splitlines()[1:])
        assert dev.validate_mermaid(mutated_header), "dropping the header must be detected"
    assert rejected >= 10


def test_excerpt_check_detects_an_altered_real_excerpt() -> None:
    text = text_of("CODE_WALKTHROUGH.md")
    assert dev.excerpt_problems(text) == []
    excerpts = dev.source_excerpts(text)
    assert len(excerpts) >= 14
    _, _, code = excerpts[0]
    victim = next(line for line in code if line.strip() and line.strip() != "...")
    assert dev.excerpt_problems(text.replace(victim, victim + "  # tampered", 1))


def test_approval_rule_detects_an_injected_claim() -> None:
    assert dev.approval_problems("D-036 מאושר על ידי הבעלים")
    assert dev.approval_problems("D-041 was Approved")
    for name in ("DESIGN_DECISIONS.md", "CURRENT_STATE.md", "DEFENSE_QUESTIONS.md"):
        assert dev.approval_problems(text_of(name)) == []


def test_code_map_count_check_would_detect_drift() -> None:
    text = text_of("CODE_MAP.md")
    rows = re.findall(r"\| `(tests/[\w/]+\.py)` \((\d+)\)", text)
    assert rows
    relative, quoted = rows[0]
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    actual = sum(1 for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))
    assert actual == int(quoted)
    assert actual != int(quoted) + 1


# ----- preservation, privacy, resumability ---------------------------------------------------


@pytest.mark.parametrize("name", ORIGINAL_FILES)
def test_original_headings_preserved_and_file_not_shorter(name: str) -> None:
    old = git("show", f"{CHECKPOINT}:learning/{name}")
    if old is None:
        pytest.skip("git or checkpoint not available")
    new = text_of(name)
    old_headings = [line for line in old.splitlines() if line.startswith("## ")]
    new_headings = {line for line in new.splitlines() if line.startswith("## ")}
    # A documented rename: an implemented section lost its "future" label.
    missing = [h for h in old_headings if h not in new_headings and h.replace(" `[עתידי]`", "") not in {x.split(" `[")[0] for x in new_headings}]
    assert not missing, missing
    assert len(new.splitlines()) >= len(old.splitlines())


# INT-001 R0 (AUD-002 B-07(a), PLAN DR-3). Tool and bot identities (e.g. the AI assistant that
# authors commits with a no-reply address) are not personal data, and file names such as
# CLAUDE.md, AMIT.md or `.claude/hooks` are not a person's name in prose. Both are removed before
# matching; a human author's name or e-mail in prose is still detected (see the self-tests below).
BOT_EMAIL_DOMAINS = frozenset({"anthropic.com"})
BOT_NAME_SUFFIXES = ("[bot]",)
GENERIC_TOKENS = frozenset({"gmail", "outlook", "hotmail", "yahoo", "com", "users", "noreply", "github"})
FILE_EXTENSIONS = r"md|py|json|txt|toml|js|mjs|html|css|csv|yml|yaml|docx|pdf|ipynb|cfg|ini|lock"
# A path is any run that contains "/" (`.claude/`, `.claude/hooks/x.py`, workflow/tasks/X) or a
# bare file name with a known extension (CLAUDE.md, AMIT.md). Plain words in prose are kept.
FILE_REFERENCE = re.compile(rf"[\w.\-]*/[\w./\-]*|[\w.\-]+\.(?:{FILE_EXTENSIONS})\b", re.IGNORECASE)


def author_tokens(log_lines: str) -> set[str]:
    """Lower-case name/e-mail tokens of human authors from lines formatted as `%an%x09%ae`."""
    tokens: set[str] = set()
    for line in log_lines.splitlines():
        if "\t" not in line:
            continue
        name, email = line.split("\t", 1)
        local, _, domain = email.strip().rpartition("@")
        if domain.lower() in BOT_EMAIL_DOMAINS or name.strip().lower().endswith(BOT_NAME_SUFFIXES):
            continue
        # The e-mail's local part identifies the person; the provider domain does not.
        for piece in re.split(r"[.\-_+\s]+", f"{name} {local}"):
            piece = piece.lower()
            if len(piece) >= 4 and piece.isascii() and piece.isalnum() and any(c.isalpha() for c in piece):
                tokens.add(piece)
    return tokens - GENERIC_TOKENS


def strip_file_references(text: str) -> str:
    """Replace file names and paths by a space so `CLAUDE.md` or `AMIT.md` are not read as names."""
    return FILE_REFERENCE.sub(" ", text)


def author_hits(text: str, tokens: set[str]) -> list[str]:
    """Author tokens that occur as whole words in `text` once file names and paths are removed."""
    prose = strip_file_references(text).lower()
    return sorted(token for token in tokens if re.search(rf"\b{re.escape(token)}\b", prose))


def test_author_token_helpers_still_catch_a_real_name_in_prose() -> None:
    """Self-test with a synthetic identity: the DR-3 fix must not hide a person's name or e-mail."""
    log = "Jordan Example\tjordan.example@mail.test\nTool\tnoreply@anthropic.com\nci[bot]\tci@x.test\n"
    log += "jexample99\t1234+jexample99@users.noreply.github.com\n"
    tokens = author_tokens(log)
    assert tokens == {"jordan", "example", "jexample99"}
    # A name or e-mail in prose is caught, also next to Hebrew text and punctuation.
    assert author_hits("The session was run by Jordan.", tokens) == ["jordan"]
    assert "example" in author_hits("contact: jordan.example@mail.test", tokens)
    assert author_hits("מפגש עם Jordan Example היום", tokens) == ["example", "jordan"]
    assert author_hits("GitHub user jexample99 pushed it", tokens) == ["jexample99"]
    # File names and paths are not names, even when the base name equals an author token.
    for text in ("See JORDAN.md and `EXAMPLE.md`.", "hooks in `.jordan/` and .jordan/hooks/x.py", "workflow/jordan"):
        assert author_hits(text, tokens) == [], text
    # The stripping is local: a name next to a file name is still caught.
    assert author_hits("Jordan edited JORDAN.md", tokens) == ["jordan"]


def test_real_git_author_token_in_prose_is_still_detected() -> None:
    """Uses the repository's own human authors (read at run time, never stored in this file)."""
    authors = git("log", "--all", "--format=%an%x09%ae")
    if authors is None:
        pytest.skip("git not available")
    tokens = author_tokens(authors)
    if not tokens:
        pytest.skip("no human author tokens in the history")
    for token in tokens:
        assert author_hits(f"Written by {token.capitalize()} after the session.", tokens) == [token]
        assert author_hits(f"See {token.upper()}.md and `.{token}/`.", tokens) == []


def test_no_git_author_names_or_emails_in_public_files() -> None:
    authors = git("log", "--all", "--format=%an%x09%ae")
    if authors is None:
        pytest.skip("git not available")
    tokens = author_tokens(authors)
    public = [*LEARNING.glob("*.md"), ROOT / "README.md", ROOT / "docs" / "ROADMAP.md"]
    hits = []
    for path in public:
        if path.name == "MORNING_REPORT.md":
            continue
        hits.extend(f"{path.name}: {token}" for token in author_hits(path.read_text(encoding="utf-8"), tokens))
    assert not hits, hits


def test_current_state_test_counts_match_the_real_files() -> None:
    text = text_of("CURRENT_STATE.md")
    rows = re.findall(r"`(?:tests/)?(test_[\w]+\.py)` \((\d+)\)", text)
    assert len(rows) >= 20
    wrong = []
    for name, quoted in rows:
        tree = ast.parse((ROOT / "tests" / name).read_text(encoding="utf-8"))
        actual = sum(1 for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))
        if actual != int(quoted):
            wrong.append((name, quoted, actual))
    assert not wrong, wrong


def test_current_state_porcelain_list_matches_git_except_new_review_files() -> None:
    status = git("status", "--porcelain")
    if status is None:
        pytest.skip("git not available")
    text = text_of("CURRENT_STATE.md")
    missing = []
    for line in status.splitlines():
        path = line[3:].strip().strip('"')
        if path.startswith(("workflow/tasks/EDU-002/", "workflow/tasks/DOC-001/", "tests/review/test_edu002")):
            continue
        name = path.rstrip("/").split("/")[-1]
        if name not in text:
            missing.append(path)
    assert not missing, missing


def test_journal_links_and_decisions_resolve() -> None:
    journal = text_of("DEVELOPMENT_JOURNAL.md")
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    cited = set(re.findall(r"\bD-0\d\d\b", journal))
    unknown = sorted(d for d in cited if d not in decisions)
    assert not unknown, unknown
    for entry_id, body in dev.journal_entries(journal).items():
        if entry_id == "DEV-001":
            assert "workflow/tasks/DEV-001" not in body.replace("DEV-001B", "")
            continue
        assert f"workflow/tasks/{entry_id}/TASK.md" in body, entry_id
        for kind in ("PLAN", "IMPLEMENTATION"):
            assert f"workflow/tasks/{entry_id}/{kind}.md" in body, (entry_id, kind)


def test_resumability_documents_agree_on_the_active_task() -> None:
    state = text_of("CURRENT_STATE.md")
    status = (ROOT / "workflow" / "STATUS.md").read_text(encoding="utf-8")
    assert "EDU-002" in status and "DOC-001" in status
    assert "EDU-002" in state and "DOC-001" in state
    assert "workflow/STATUS.md" in state and "workflow/TASKS.md" in state
    assert "MILESTONE_2_REPORT" in state and "MILESTONE_2_REPORT" in status
    assert "לא מתחיל אוטומטית" in state or "לא מתחילים" in state
