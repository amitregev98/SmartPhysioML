"""Mechanical checks of the Hebrew learning material in `learning/` (EDU-002, DOC-001).

STRUCTURAL CHECKS ONLY. Mermaid diagrams are NOT rendered here: mermaid-cli (mmdc) is not
installed and installing it would be a new dependency. The validator below is a conservative
approximation of the Mermaid grammar (header, balanced brackets and quotes, quoting rules for
Hebrew and special characters, subgraph/block balance, linkStyle indices, no bidi controls).
Passing this test does NOT guarantee that GitHub or VS Code renders a diagram: open every
diagram in a preview once (the list is in the EDU-002 IMPLEMENTATION.md).

What is checked, for every `learning/*.md` except `MORNING_REPORT.md` (owned by the Orchestrator):

- Mermaid blocks (per block) and the validator itself (negative controls, so it is not vacuous);
- relative Markdown links resolve to files; backticked repository paths exist and `:N` suffixes
  are inside the file;
- `path::Symbol` references exist in the file (via `ast`);
- every `# source:` excerpt occurs verbatim, line by line, in the cited source file;
- no private data (absolute user paths, e-mail addresses, bidi marks in headings) and no line
  that presents an unapproved decision as approved;
- the structure of CODE_WALKTHROUGH, ALGORITHM_GUIDE, DATA_FLOW, the journal and the file list.

Documents are coupled to the code on purpose (CLAUDE.md section 7): a refactor that renames a
documented symbol or changes a quoted line fails these tests until `learning/` is updated.

False positive of the approval rule: if a sentence must mention an unapproved decision next to
the word "Approved" without a negation, add `Proposed` or `Preliminary` to the same line.

Personal names are NOT checked here (writing them into a test would put them in the repository);
the reviewer checks them by grep.

HOW THE SWITCHES WORK: `PENDING_FILES` and `PLACEHOLDER_JOURNAL_ENTRIES` below list files and
journal entries that were written in a later developer call. They are empty since call 3b: every
learning file is required and every journal entry needs its 13 subsections. Keep them empty;
`FUTURE_LABEL_CHECK_FILES` lists the files in which an implemented term must not be `[עתידי]`.
"""

import ast
import re
from pathlib import Path

import pytest
from _pytest.mark.structures import ParameterSet

from tests.test_package_boundaries import FORBIDDEN_IMPORTS

ROOT = Path(__file__).resolve().parent.parent
LEARNING = ROOT / "learning"
BACKEND = ROOT / "backend"

# Files that are written in a later developer call are skipped while they do not exist.
# Empty since call 3b: a missing learning file now fails `test_required_files_exist`.
PENDING_FILES: set[str] = set()

# Journal entries that are only a header table plus a placeholder. Empty since call 3b: every
# entry must contain the 13 fixed subsections.
PLACEHOLDER_JOURNAL_ENTRIES: set[str] = set()

# Files in which an implemented term (Q-Learning, Dyna-Q, reward, Q-table) must not be labelled
# `[עתידי]`.
FUTURE_LABEL_CHECK_FILES: tuple[str, ...] = ("ALGORITHM_GUIDE.md", "SYSTEM_OVERVIEW.md", "GLOSSARY.md")

REQUIRED_FILES = (
    "SYSTEM_OVERVIEW.md",
    "DATA_FLOW.md",
    "CODE_MAP.md",
    "DESIGN_DECISIONS.md",
    "ALGORITHM_GUIDE.md",
    "DEFENSE_QUESTIONS.md",
    "GLOSSARY.md",
    "DEVELOPMENT_JOURNAL.md",
    "CODE_WALKTHROUGH.md",
    "START_HERE.md",
    "HANDS_ON_GUIDE.md",
    "EXPERIMENTS_GUIDE.md",
    "CURRENT_STATE.md",
)

JOURNAL_ENTRY_ORDER = (
    "DEV-001",
    "DEV-001B",
    "RES-002",
    "DEV-002",
    "DEV-003",
    "DEV-004",
    "EDU-001",
    "DEV-004B",
    "DEV-005",
    "DEV-006",
    "DEV-007",
    "DEV-008",
    "EDU-002",
    "DOC-001",
    "RES-003",
    "INT-001",
    "ALG-001",
    "ALG-002",
    "ALG-003",
)

JOURNAL_SUBSECTIONS = (
    "מה היה קיים לפני",
    "הבעיה שנפתרה",
    "איך תוכנן הפתרון",
    "קבצים ורכיבים שנוצרו או שונו",
    "למה נבחר המימוש",
    "חלופות שנשקלו",
    "החיבור לקוד הקיים",
    "זרימת הנתונים",
    "איך להריץ ולהתנסות",
    "איך נבדק",
    "מגבלות שנותרו",
    "היכן נעצר הפיתוח",
    "במה תלויה המשימה הבאה",
)

# The commits the journal may cite (Orchestrator's list, verified against git in DOC-001 call 1).
KNOWN_COMMITS = ("92d7a80", "d5881b3", "7f29d76", "d4fa6ea", "6d2587b", "7af6788", "0c7b9c8", "0f1b6f4")  # 0f1b6f4: version 1 (D-100)

BIDI = frozenset("\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")

PATH_ROOTS = ("backend", "experiments", "tests", "docs", "learning", "workflow", "scripts")
SHORT_ROOTS = ("core", "rl", "safety", "simulation", "reward", "training")
MAY_NOT_EXIST_ROOTS = ("results", "references")  # git-ignored folders

BACKEND_PACKAGES = ("core", "rl", "safety", "simulation", "reward", "training")


# ----- helpers -------------------------------------------------------------------------------


def learning_files() -> list[Path]:
    """All learning documents that exist and are in scope (MORNING_REPORT is out of scope)."""
    return sorted(path for path in LEARNING.glob("*.md") if path.name != "MORNING_REPORT.md")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def fenced_blocks(text: str) -> list[tuple[str, list[str], int]]:
    """Fenced code blocks as (language, lines, 1-based line number of the opening fence)."""
    blocks: list[tuple[str, list[str], int]] = []
    language: str | None = None
    current: list[str] = []
    start = 0
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            if language is None:
                language = stripped[3:].strip()
                current = []
                start = number
            else:
                blocks.append((language, current, start))
                language = None
            continue
        if language is not None:
            current.append(line)
    assert language is None, f"unclosed code fence opened at line {start}"
    return blocks


def prose_lines(text: str) -> list[tuple[int, str]]:
    """(line number, line) of every line that is outside a fenced block."""
    result = []
    inside = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip().startswith("```"):
            inside = not inside
            continue
        if not inside:
            result.append((number, line))
    return result


def inline_code_spans(text: str) -> list[tuple[int, str]]:
    """(line number, content) of every inline `code` span outside fenced blocks."""
    spans = []
    for number, line in prose_lines(text):
        spans.extend((number, match) for match in re.findall(r"`([^`\n]+)`", line))
    return spans


def resolve_source(path_text: str) -> Path | None:
    """A source path as written in the docs: from the root, or short form under backend/."""
    candidate = ROOT / path_text
    if candidate.exists():
        return candidate
    candidate = BACKEND / path_text
    if candidate.exists():
        return candidate
    return None


# ----- Mermaid validator ---------------------------------------------------------------------

HEADER_RE = re.compile(r"^(?:(?:flowchart|graph)\s+(?:TB|TD|BT|RL|LR)|sequenceDiagram|stateDiagram-v2|classDiagram)\s*$")
SIMPLE_LABEL_RE = re.compile(r"^[A-Za-z0-9_ .\-/?!=+*&]*$")
LINK_RE = re.compile(r"<-->|-->|-\.->|==>|---|--x|--o")
OPENERS = {"[": "]", "(": ")", "{": "}"}
CLOSERS = {v: k for k, v in OPENERS.items()}
SEQ_BLOCK_RE = re.compile(r"^\s*(alt|opt|loop|par|rect|critical|break)\b")
SEQ_ARROW_RE = re.compile(r"^\s*(\w+)\s*(?:-->>|->>|-->|->|--x|-x|--\)|-\))\s*[+-]?(\w+)\s*:(.*)$")
SEQ_ARROW_NO_TEXT_RE = re.compile(r"^\s*\w+\s*(?:-->>|->>|-->|->|--x|-x|--\)|-\))\s*[+-]?\w+\s*$")
SEQ_PARTICIPANT_RE = re.compile(r"^\s*(?:participant|actor)\s+(\w+)")
NODE_ID_END_RES = (
    re.compile(r"(?:-->|---|-\.->|==>|\|)\s*end\b"),
    re.compile(r"^\s*end\s*(?:[\[\(\{]|-->|---|-\.->|==>)"),
)


def _brackets_balanced(clean: str) -> bool:
    stack: list[str] = []
    for char in clean:
        if char in OPENERS:
            stack.append(char)
        elif char in CLOSERS:
            if not stack or stack.pop() != CLOSERS[char]:
                return False
    return not stack


def _flowchart_line_errors(clean: str) -> list[str]:
    """Quoting rules for one flowchart line whose quoted spans were replaced by `""`."""
    errors = []
    if any(ord(char) > 127 for char in clean):
        errors.append("non-ASCII text outside double quotes (quote every Hebrew label)")
    # Innermost bracket contents must be a quoted string or plain ASCII words.
    for content in re.findall(r"[\[\(\{]([^\[\]\(\)\{\}]*)[\]\)\}]", clean):
        if content != '""' and not SIMPLE_LABEL_RE.match(content):
            errors.append(f"unquoted label with special characters: {content!r}")
    for content in re.findall(r"\|([^|]*)\|", clean):
        if content != '""' and not SIMPLE_LABEL_RE.match(content):
            errors.append(f"unquoted edge label with special characters: {content!r}")
    return errors


def validate_mermaid(block: str) -> list[str]:
    """Return a list of structural problems of one Mermaid block (empty list = no problem found)."""
    errors: list[str] = []
    if any(char in BIDI for char in block):
        errors.append("bidi control character inside the diagram")
    lines = block.splitlines()
    meaningful = [line for line in lines if line.strip() and not line.strip().startswith("%%")]
    if not meaningful:
        return ["empty diagram"]
    header = meaningful[0].strip()
    if not HEADER_RE.match(header):
        return errors + [f"missing or unsupported diagram header: {header!r}"]
    is_flowchart = header.startswith(("flowchart", "graph"))
    is_sequence = header == "sequenceDiagram"
    body = meaningful[1:]

    subgraph_depth = 0
    block_depth = 0
    link_count = 0
    link_style_indices: list[int] = []
    declared: set[str] = set()
    used: set[str] = set()
    for line in body:
        stripped = line.strip()
        if line.count('"') % 2 != 0:
            errors.append(f"odd number of double quotes: {stripped!r}")
            continue
        clean = re.sub(r'"[^"]*"', '""', line)
        if not _brackets_balanced(clean):
            errors.append(f"unbalanced brackets: {stripped!r}")
        if is_flowchart:
            keyword = stripped.split(None, 1)[0] if stripped else ""
            if keyword in ("classDef", "class", "style", "direction"):
                continue
            if keyword == "linkStyle":
                for token in re.findall(r"\d+", stripped.split(None, 2)[1] if len(stripped.split()) > 1 else ""):
                    link_style_indices.append(int(token))
                continue
            if stripped == "end":
                subgraph_depth -= 1
                if subgraph_depth < 0:
                    errors.append("`end` without a matching `subgraph`")
                continue
            if keyword == "subgraph":
                subgraph_depth += 1
            if any(regex.search(clean) for regex in NODE_ID_END_RES):
                errors.append(f"`end` used as a node id: {stripped!r}")
            errors.extend(f"{message}: {stripped!r}" for message in _flowchart_line_errors(clean))
            link_count += len(LINK_RE.findall(clean))
        elif is_sequence:
            if ";" in clean:
                errors.append(f"`;` in a sequence diagram line: {stripped!r}")
            if SEQ_BLOCK_RE.match(line):
                block_depth += 1
            elif stripped == "end":
                block_depth -= 1
                if block_depth < 0:
                    errors.append("`end` without a matching block opener")
            participant = SEQ_PARTICIPANT_RE.match(line)
            if participant:
                declared.add(participant.group(1))
                continue
            arrow = SEQ_ARROW_RE.match(line)
            if arrow:
                used.update(arrow.group(1, 2))
            elif SEQ_ARROW_NO_TEXT_RE.match(line):
                errors.append(f"message arrow without `:` text: {stripped!r}")
    if is_flowchart:
        if subgraph_depth != 0:
            errors.append("`subgraph` blocks are not balanced with `end`")
        errors.extend(
            f"linkStyle index {index} >= number of links ({link_count})"
            for index in link_style_indices
            if index >= link_count
        )
    if is_sequence:
        if block_depth != 0:
            errors.append("alt/opt/loop/par blocks are not balanced with `end`")
        if declared and not used <= declared:
            errors.append(f"participants used but not declared: {sorted(used - declared)}")
    return errors


GOOD_FLOWCHART = """flowchart LR
    A["שלום (עולם)"] -->|"כן: נכון"| B{"u < p ?"}
    subgraph G["קבוצה"]
        C[plain text] --> D((x))
    end
    B --> C
    classDef future stroke-dasharray: 5 5
    class D future
    linkStyle 2 stroke:#999
"""

GOOD_SEQUENCE = """sequenceDiagram
    participant A as שחקן
    participant B as Gate
    A->>B: הצעה (a)
    alt ok
        B-->>A: החלטה
    else not ok
        B-->>A: KEEP
    end
"""

BAD_SAMPLES = {
    "unquoted Hebrew label with parentheses": "flowchart LR\n    A[שלום (עולם)] --> B\n",
    "unquoted special characters": "flowchart LR\n    A[x < y] --> B\n",
    "unbalanced bracket": 'flowchart LR\n    A["x" --> B\n',
    "linkStyle out of range": "flowchart LR\n    A --> B\n    linkStyle 3 stroke:#f00\n",
    "missing header": "A --> B\n",
    "unbalanced subgraph": "flowchart TB\n    subgraph S\n    A --> B\n",
    "end without subgraph": "flowchart TB\n    A --> B\n    end\n",
    "bidi mark": 'flowchart LR\n    A["x\u200f"] --> B\n',
    "odd number of quotes": 'flowchart LR\n    A["x] --> B\n',
    "node id end": "flowchart TB\n    A --> end\n",
    "sequence alt without end": "sequenceDiagram\n    A->>B: m\n    alt x\n    B-->>A: n\n",
    "sequence semicolon": "sequenceDiagram\n    A->>B: one; two\n",
    "sequence arrow without text": "sequenceDiagram\n    A->>B\n",
    "sequence undeclared participant": "sequenceDiagram\n    participant A\n    A->>B: m\n",
}


def test_mermaid_validator_accepts_known_good_samples() -> None:
    assert validate_mermaid(GOOD_FLOWCHART) == []
    assert validate_mermaid(GOOD_SEQUENCE) == []


@pytest.mark.parametrize("name", sorted(BAD_SAMPLES))
def test_mermaid_validator_rejects_known_bad_samples(name: str) -> None:
    """Negative controls: the checker must find a problem in each deliberately broken sample."""
    assert validate_mermaid(BAD_SAMPLES[name]), f"validator accepted a bad sample: {name}"


def mermaid_cases() -> list[ParameterSet]:
    cases = []
    for path in learning_files():
        for language, lines, start in fenced_blocks(read(path)):
            if language == "mermaid":
                cases.append(pytest.param(path, "\n".join(lines), id=f"{path.name}:{start}"))
    return cases


@pytest.mark.parametrize(("path", "block"), mermaid_cases())
def test_mermaid_blocks_are_structurally_valid(path: Path, block: str) -> None:
    """Structural validation only. The diagram is NOT rendered (see the module docstring)."""
    errors = validate_mermaid(block)
    assert not errors, f"{path.name}: {errors}"


def test_at_least_one_mermaid_block_is_checked() -> None:
    assert mermaid_cases(), "no Mermaid block found in learning/: the scan itself is broken"


# ----- links, paths, symbols, excerpts -------------------------------------------------------

LINK_PATTERN = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
TOKEN_RE = re.compile(r"^(?P<path>[\w./\-]+?)(?:::(?P<symbol>[\w.]+)|:(?P<first>\d+)(?:-(?P<last>\d+))?)?$")


def file_params() -> list[ParameterSet]:
    return [pytest.param(path, id=path.name) for path in learning_files()]


@pytest.mark.parametrize("path", file_params())
def test_relative_links_resolve(path: Path) -> None:
    """Every Markdown link to a file resolves relative to the linking file (anchors are ignored)."""
    text = read(path)
    cleaned = "\n".join(re.sub(r"`[^`\n]*`", "", line) for _, line in prose_lines(text))
    broken = []
    for target in LINK_PATTERN.findall(cleaned):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        file_part = target.split("#", 1)[0]
        if file_part and not (path.parent / file_part).resolve().exists():
            broken.append(target)
    assert not broken, f"{path.name}: broken links {broken}"


def referenced_paths(text: str) -> list[tuple[int, str, str, str | None, str | None]]:
    """Backticked tokens that look like repository paths: (line, token, path, first, last)."""
    found = []
    for number, token in inline_code_spans(text):
        match = TOKEN_RE.match(token)
        if not match or match.group("symbol"):
            continue
        path_text = match.group("path")
        first_part = path_text.split("/", 1)[0]
        if first_part in PATH_ROOTS and "/" in path_text:
            found.append((number, token, path_text, match.group("first"), match.group("last")))
        elif first_part in SHORT_ROOTS and path_text.endswith(".py") and "/" in path_text:
            found.append((number, token, path_text, match.group("first"), match.group("last")))
    return found


@pytest.mark.parametrize("path", file_params())
def test_referenced_paths_exist(path: Path) -> None:
    """Backticked repository paths exist; a `:N` or `:N-M` suffix lies inside the file."""
    problems = []
    for number, token, path_text, first, last in referenced_paths(read(path)):
        if path_text.split("/", 1)[0] in MAY_NOT_EXIST_ROOTS:
            continue
        target = resolve_source(path_text)
        if target is None:
            problems.append(f"line {number}: `{token}` does not exist")
            continue
        for bound in (first, last):
            if bound is not None and target.is_file() and int(bound) > len(read(target).splitlines()):
                problems.append(f"line {number}: `{token}` is beyond the end of the file")
    assert not problems, f"{path.name}: {problems}"


def module_symbols(tree: ast.Module) -> tuple[set[str], dict[str, set[str]], dict[str, list[str]]]:
    """Module-level names, class members, and the same-file base classes of each class."""
    names: set[str] = set()
    members: dict[str, set[str]] = {}
    bases: dict[str, list[str]] = {}

    def target_names(target: ast.expr) -> list[str]:
        if isinstance(target, ast.Name):
            return [target.id]
        if isinstance(target, (ast.Tuple, ast.List)):
            return [name for element in target.elts for name in target_names(element)]
        return []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, ast.ClassDef):
            names.add(node.name)
            bases[node.name] = [base.id for base in node.bases if isinstance(base, ast.Name)]
            class_members: set[str] = set()
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    class_members.add(item.name)
                    for inner in ast.walk(item):
                        if (
                            isinstance(inner, ast.Attribute)
                            and isinstance(inner.ctx, ast.Store)
                            and isinstance(inner.value, ast.Name)
                            and inner.value.id == "self"
                        ):
                            class_members.add(inner.attr)
                elif isinstance(item, ast.Assign):
                    for target in item.targets:
                        class_members.update(target_names(target))
                elif isinstance(item, ast.AnnAssign):
                    class_members.update(target_names(item.target))
            members[node.name] = class_members
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                names.update(target_names(target))
        elif isinstance(node, ast.AnnAssign):
            names.update(target_names(node.target))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add((alias.asname or alias.name).split(".")[0])
    return names, members, bases


def symbol_exists(source: Path, symbol: str) -> bool:
    names, members, bases = module_symbols(ast.parse(read(source)))
    parts = symbol.split(".")
    if len(parts) == 1:
        return parts[0] in names
    if len(parts) != 2 or parts[0] not in members:
        return False

    def has_member(class_name: str, seen: frozenset[str] = frozenset()) -> bool:
        if class_name in seen or class_name not in members:
            return False
        if parts[1] in members[class_name]:
            return True
        return any(has_member(base, seen | {class_name}) for base in bases.get(class_name, []))

    return has_member(parts[0])


def symbol_references(text: str) -> list[tuple[int, str, str, str]]:
    """Backticked `path::Symbol` tokens: (line, token, path, symbol)."""
    found = []
    for number, token in inline_code_spans(text):
        match = TOKEN_RE.match(token)
        if match and match.group("symbol"):
            found.append((number, token, match.group("path"), match.group("symbol")))
    return found


@pytest.mark.parametrize("path", file_params())
def test_symbol_references_exist(path: Path) -> None:
    """Every `path::Name` or `path::Class.member` is defined in that Python file (checked with ast)."""
    problems = []
    for number, token, path_text, symbol in symbol_references(read(path)):
        source = resolve_source(path_text)
        if source is None or source.suffix != ".py":
            problems.append(f"line {number}: `{token}`: no such Python file")
        elif not symbol_exists(source, symbol):
            problems.append(f"line {number}: `{token}`: symbol not defined")
    assert not problems, f"{path.name}: {problems}"


def test_symbol_check_is_not_vacuous() -> None:
    """The ast lookup finds real symbols and rejects invented ones."""
    source = BACKEND / "rl" / "q_learning.py"
    assert symbol_exists(source, "QLearningAgent")
    assert symbol_exists(source, "QLearningAgent.update")
    assert symbol_exists(source, "QLearningAgent.q_table")
    assert symbol_exists(source, "QLearningConfig.learning_rate")
    # `update` is inherited from a class in ANOTHER file: the docs must cite the file that defines it.
    assert not symbol_exists(BACKEND / "rl" / "dyna_q.py", "DynaQAgent.update")
    assert symbol_exists(BACKEND / "rl" / "dyna_q.py", "DynaQAgent.plan_pair")
    assert not symbol_exists(source, "QLearningAgent.no_such_method")
    assert not symbol_exists(source, "NoSuchClass")
    assert not symbol_exists(source, "QLearningAgent.update.extra")


def source_excerpts(text: str) -> list[tuple[int, str, list[str]]]:
    """Fenced python blocks whose first non-blank line is `# source: <path>`: (line, path, code lines)."""
    found = []
    for language, lines, start in fenced_blocks(text):
        if language != "python":
            continue
        non_blank = [line for line in lines if line.strip()]
        if non_blank and non_blank[0].strip().startswith("# source:"):
            found.append((start, non_blank[0].strip()[len("# source:") :].strip(), non_blank[1:]))
    return found


def excerpt_problems(text: str) -> list[str]:
    problems = []
    for start, path_text, code in source_excerpts(text):
        source = resolve_source(path_text)
        if source is None:
            problems.append(f"excerpt at line {start}: source file {path_text!r} does not exist")
            continue
        source_lines = {line.strip() for line in read(source).splitlines()}
        real = [line.strip() for line in code if line.strip() not in ("...", "# ...")]
        if not real:
            problems.append(f"excerpt at line {start}: no code lines")
        problems.extend(
            f"excerpt at line {start}: line not found in {path_text}: {line!r}" for line in real if line not in source_lines
        )
    return problems


@pytest.mark.parametrize("path", file_params())
def test_source_excerpts_match_code(path: Path) -> None:
    """Each `# source:` excerpt is made of lines that really occur (stripped) in the cited file."""
    problems = excerpt_problems(read(path))
    assert not problems, f"{path.name}: {problems}"


def test_excerpt_check_is_not_vacuous() -> None:
    good = "```python\n# source: backend/core/transitions.py\ndef valid_actions(state: DifficultyState, config: DifficultyConfig) -> tuple[Action, ...]:\n    ...\n```\n"
    bad = "```python\n# source: backend/core/transitions.py\ndef valid_actions(state):  # invented\n```\n"
    missing = "```python\n# source: backend/core/no_such_file.py\nx = 1\n```\n"
    assert excerpt_problems(good) == []
    assert excerpt_problems(bad)
    assert excerpt_problems(missing)


# ----- privacy and status honesty ------------------------------------------------------------

PRIVATE_PATTERNS = {
    "Windows user path": re.compile(r"[A-Za-z]:\\+Users", re.IGNORECASE),
    "user directory": re.compile(r"\\Users\\|/Users/|/home/", re.IGNORECASE),
    "cloud-sync folder": re.compile(r"OneDrive", re.IGNORECASE),
    "e-mail address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
}


@pytest.mark.parametrize("path", file_params())
def test_no_private_data(path: Path) -> None:
    """No absolute user paths, e-mail addresses or bidi marks in headings (the repository is public)."""
    text = read(path)
    problems = [
        f"{label} at line {number}"
        for number, line in enumerate(text.splitlines(), start=1)
        for label, pattern in PRIVATE_PATTERNS.items()
        if pattern.search(line)
    ]
    problems.extend(
        f"bidi control character in heading at line {number}"
        for number, line in prose_lines(text)
        if line.startswith("#") and any(char in BIDI for char in line)
    )
    assert not problems, f"{path.name}: {problems}"


def test_privacy_patterns_detect_bad_samples() -> None:
    """Negative controls for the privacy patterns (generic samples, no real names)."""
    samples = {
        "Windows user path": "C:\\Users\\someone\\project",
        "user directory": "/home/someone/project",
        "cloud-sync folder": "the OneDrive folder",
        "e-mail address": "write to someone@example.org",
    }
    for label, sample in samples.items():
        assert PRIVATE_PATTERNS[label].search(sample), label


UNAPPROVED_DECISION_RE = re.compile(r"D-0(?:0[1-9]|1[0-5]|2\d|3\d|4[0-4])")
APPROVAL_WORD_RE = re.compile(r"Approved|מאושר|אושר")
NEGATION_RE = re.compile(r"לא אושר|לא מאושר|not approved|Not approved|Proposed|Preliminary|ממתין|Pending|pending")


def approval_problems(text: str) -> list[str]:
    return [
        f"line {number}: {line.strip()[:100]}"
        for number, line in enumerate(text.splitlines(), start=1)
        if UNAPPROVED_DECISION_RE.search(line) and APPROVAL_WORD_RE.search(line) and not NEGATION_RE.search(line)
    ]


@pytest.mark.parametrize("path", file_params())
def test_no_approved_claim_for_proposals(path: Path) -> None:
    """No line calls D-001..D-015 or D-020..D-044 approved without a negation, Proposed or Preliminary."""
    problems = approval_problems(read(path))
    assert not problems, f"{path.name}: {problems}"


def test_approval_rule_is_not_vacuous() -> None:
    assert approval_problems("D-035 Approved by the owner")
    assert approval_problems("D-012 מאושר")
    assert not approval_problems("D-035 Proposed, not approved")
    assert not approval_problems("D-016 Approved")  # D-016..D-019 are the approved decisions


# ----- structure ------------------------------------------------------------------------------


def test_required_files_exist() -> None:
    """The learning files of EDU-002 and DOC-001 exist (files in PENDING_FILES are written later)."""
    missing = [name for name in REQUIRED_FILES if name not in PENDING_FILES and not (LEARNING / name).exists()]
    assert not missing, missing
    assert (LEARNING / "MORNING_REPORT.md").exists()


def headings(text: str, level: int) -> list[str]:
    prefix = "#" * level + " "
    return [line[len(prefix) :].strip() for _, line in prose_lines(text) if line.startswith(prefix)]


def prose_sections(text: str, level: int) -> dict[str, str]:
    """Heading text -> body text up to the next heading of the same or a higher level.

    Lines inside fenced blocks (for example a `# source:` comment) are never headings.
    """
    result: dict[str, list[str]] = {}
    current: str | None = None
    inside = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside = not inside
        match = None if inside or line.strip().startswith("```") else re.match(r"^(#+) (.*)$", line)
        if match:
            depth = len(match.group(1))
            if depth <= level:
                current = match.group(2).strip() if depth == level else None
                if current is not None:
                    result[current] = []
                continue
        if current is not None:
            result[current].append(line)
    return {title: "\n".join(body) for title, body in result.items()}


def test_code_walkthrough_has_fourteen_steps() -> None:
    """CODE_WALKTHROUGH: exactly 14 `## שלב N:` sections, each with symbol, excerpt, input, output, hand-off."""
    text = read(LEARNING / "CODE_WALKTHROUGH.md")
    steps = [title for title in headings(text, 2) if title.startswith("שלב ")]
    numbers = [int(match.group(1)) for title in steps if (match := re.match(r"שלב (\d+):", title))]
    assert numbers == list(range(1, 15)), steps
    body = prose_sections(text, 2)
    for title in steps:
        section = body[title]
        assert symbol_references(section), f"{title}: no `path::symbol` reference"
        assert source_excerpts(section), f"{title}: no `# source:` excerpt"
        assert "קלט:" in section and "פלט:" in section, f"{title}: missing input/output lines"
        assert "לאן הולך" in section, f"{title}: missing the data hand-off sentence"
    assert len(source_excerpts(text)) >= 14
    assert any(language == "mermaid" for language, _, _ in fenced_blocks(text)), "no overview diagram"
    assert any("מה לא קורה בקוד" in title.replace("*", "") for title in headings(text, 2)), "no 'what does not happen' section"


ALGORITHM_TOPICS = 12


def test_algorithm_guide_covers_twelve_topics() -> None:
    """ALGORITHM_GUIDE: topics 1..12, each with an equation block, a symbol reference; at least 6 excerpts."""
    text = read(LEARNING / "ALGORITHM_GUIDE.md")
    topic_sections = {
        int(match.group(1)): body
        for title, body in prose_sections(text, 3).items()
        if (match := re.search(r"נושא (\d+):", title))
    }
    assert sorted(topic_sections) == list(range(1, ALGORITHM_TOPICS + 1)), sorted(topic_sections)
    for number, body in topic_sections.items():
        assert any(language in ("text", "python") for language, _, _ in fenced_blocks(body)), f"topic {number}: no equation block"
        assert symbol_references(body), f"topic {number}: no `path::symbol` reference"
    assert len(source_excerpts(text)) >= 6


def test_data_flow_has_seven_diagrams() -> None:
    """DATA_FLOW: headings DF-1..DF-7, each followed by a Mermaid block of the planned type."""
    text = read(LEARNING / "DATA_FLOW.md")
    expected_kind = {1: "flowchart", 2: "flowchart", 3: "sequenceDiagram", 4: "flowchart", 5: None, 6: "flowchart", 7: "flowchart"}
    by_title = prose_sections(text, 3)
    for number, kind in expected_kind.items():
        matching = [title for title in by_title if title.startswith(f"DF-{number}")]
        assert len(matching) == 1, f"DF-{number}: expected exactly one heading, found {matching}"
        mermaid = [lines for language, lines, _ in fenced_blocks(by_title[matching[0]]) if language == "mermaid"]
        assert len(mermaid) == 1, f"DF-{number}: expected exactly one Mermaid block"
        header = next(line for line in mermaid[0] if line.strip()).strip()
        if kind is None:
            assert header.startswith(("flowchart", "graph", "sequenceDiagram")), f"DF-{number}: {header}"
        else:
            assert header.startswith(kind), f"DF-{number}: expected {kind}, got {header}"


HANDS_ON_LABELS = (
    "קובץ לפתוח",
    "מה לבדוק",
    "פרמטר לשינוי",
    "פקודה",
    "התנהגות צפויה",
    "איך לפרש",
    "איך לבטל",
)
HANDS_ON_TOPICS = ("רמות קושי", "פרופיל", "seeds", "reward", "alpha", "gamma", "epsilon", "Dyna-Q", "בטיחות")


def hands_on_exercises(text: str) -> dict[int, str]:
    """Exercise number -> body, for every `### תרגיל N: ...` heading."""
    return {
        int(match.group(1)): body
        for title, body in prose_sections(text, 3).items()
        if (match := re.match(r"תרגיל (\d+):", title))
    }


def bold_labels(section: str) -> list[str]:
    """Bold labels (`**label:**` or `**label**`) at the start of a line, in order of appearance."""
    return [match.group(1).strip() for _, line in prose_lines(section) if (match := re.match(r"^\*\*([^*]+?):?\*\*", line))]


def test_hands_on_exercises_have_seven_labels_in_order() -> None:
    """HANDS_ON_GUIDE: at least 10 exercises, numbered 1..N, each with the 7 bold labels in the planned order."""
    text = read(LEARNING / "HANDS_ON_GUIDE.md")
    exercises = hands_on_exercises(text)
    assert len(exercises) >= 10, sorted(exercises)
    assert sorted(exercises) == list(range(1, len(exercises) + 1)), sorted(exercises)
    for number, body in exercises.items():
        labels = [label for label in bold_labels(body) if label in HANDS_ON_LABELS]
        assert tuple(labels) == HANDS_ON_LABELS, f"exercise {number}: {labels}"


def test_hands_on_label_check_is_not_vacuous() -> None:
    """The label scan finds a complete exercise and detects a missing or reordered label."""
    complete = "### תרגיל 1: x\n\n" + "\n\n".join(f"**{label}:** text" for label in HANDS_ON_LABELS) + "\n"
    exercises = hands_on_exercises(complete)
    assert tuple(bold_labels(exercises[1])) == HANDS_ON_LABELS
    missing = complete.replace("**איך לבטל:** text", "")
    assert tuple(bold_labels(hands_on_exercises(missing)[1])) != HANDS_ON_LABELS
    swapped = complete.replace("**מה לבדוק:**", "**TMP:**").replace("**פקודה:**", "**מה לבדוק:**").replace("**TMP:**", "**פקודה:**")
    assert tuple(bold_labels(hands_on_exercises(swapped)[1])) != HANDS_ON_LABELS


def test_hands_on_covers_the_brief_topics_and_uses_the_scratch_folder() -> None:
    """The coverage table names every brief topic; the guide names the git-ignored scratch folder and the check."""
    text = read(LEARNING / "HANDS_ON_GUIDE.md")
    coverage = next(body for title, body in prose_sections(text, 2).items() if "כיסוי" in title)
    missing = [topic for topic in HANDS_ON_TOPICS if topic not in coverage]
    assert not missing, missing
    assert "git check-ignore" in text and "results/hands_on" in text


DECIMAL_NUMBER_RE = re.compile(r"(?<![\w.])[-+]?(\d+\.\d{3,})(?!\d)")


def long_decimals(text: str) -> list[tuple[int, str]]:
    """(line, number) of every number with at least 3 decimals, except on lines marked `(נגזר)` (derived)."""
    return [
        (number, match.group(1))
        for number, line in enumerate(text.splitlines(), start=1)
        if "(נגזר)" not in line
        for match in DECIMAL_NUMBER_RE.finditer(line)
    ]


def number_occurs(token: str, corpus: str) -> bool:
    """The token occurs in the corpus as a whole number (not as a part of a longer number)."""
    return re.search(rf"(?<![\d.]){re.escape(token)}(?!\d)", corpus) is not None


def test_experiments_guide_numbers_occur_in_experiments_doc() -> None:
    """Every number with 3 or more decimals in EXPERIMENTS_GUIDE occurs verbatim in docs/EXPERIMENTS.md."""
    corpus = read(ROOT / "docs" / "EXPERIMENTS.md")
    numbers = long_decimals(read(LEARNING / "EXPERIMENTS_GUIDE.md"))
    assert len(numbers) >= 30, "the number scan found too few numbers: the scan itself is broken"
    missing = [f"line {line}: {token}" for line, token in numbers if not number_occurs(token, corpus)]
    assert not missing, missing


def test_number_check_is_not_vacuous() -> None:
    corpus = "| fixed_start | 0.781 | 10.862 |"
    assert long_decimals("a 0.781 b -0.105 c 12 d 0.5") == [(1, "0.781"), (1, "0.105")]
    assert long_decimals("derived 0.123456 (נגזר)") == []
    assert number_occurs("0.781", corpus) and number_occurs("10.862", corpus)
    assert not number_occurs("0.862", corpus), "a suffix of a longer number must not match"
    assert not number_occurs("0.782", corpus)


def test_experiments_guide_has_sections_and_caveats() -> None:
    """EXPERIMENTS_GUIDE: sections 1..6 in order, the 4/9 example, and the two mandatory caveats."""
    text = read(LEARNING / "EXPERIMENTS_GUIDE.md")
    numbers = [int(match.group(1)) for title in headings(text, 2) if (match := re.match(r"(\d+)\. ", title))]
    assert numbers == list(range(1, 7)), numbers
    assert "4/9" in text
    assert "לא קליניות" in text or "לא קליני" in text
    assert "reward גבוה אינו הוכחה" in text
    for hypothesis in ("H1", "H2", "H2b", "H3"):
        assert hypothesis in text


def package_edges(block_lines: list[str]) -> set[tuple[str, str]]:
    """Edges `importer --> imported` between backend packages found in a flowchart block."""
    edges = set()
    for line in block_lines:
        for source, target in re.findall(r"\b(\w+)\s*(?:-->|-\.->)(?:\|\"[^\"]*\"\|)?\s*(\w+)\b", line):
            if source in BACKEND_PACKAGES and target in BACKEND_PACKAGES:
                edges.add((source, target))
    return edges


def actual_package_edges() -> set[tuple[str, str]]:
    edges = set()
    for path in BACKEND.rglob("*.py"):
        package = path.relative_to(BACKEND).parts[0]
        if package not in BACKEND_PACKAGES:
            continue
        for node in ast.walk(ast.parse(read(path))):
            names = []
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            for name in names:
                parts = name.split(".")
                if parts[0] == "backend" and len(parts) > 1 and parts[1] in BACKEND_PACKAGES and parts[1] != package:
                    edges.add((package, parts[1]))
    return edges


def df_block(number: int) -> list[str]:
    text = read(LEARNING / "DATA_FLOW.md")
    title = next(t for t in prose_sections(text, 3) if t.startswith(f"DF-{number}"))
    return next(lines for language, lines, _ in fenced_blocks(prose_sections(text, 3)[title]) if language == "mermaid")


def test_df1_edges_match_the_real_imports_and_the_forbidden_list() -> None:
    """DF-1 draws exactly the package imports that exist, and none that FORBIDDEN_IMPORTS forbids."""
    drawn = package_edges(df_block(1))
    assert drawn, "no package edge found in DF-1: the scan itself is broken"
    assert drawn == actual_package_edges()
    for importer, imported in drawn:
        assert not any(
            f"backend.{imported}".startswith(prefix) for prefix in FORBIDDEN_IMPORTS[importer]
        ), f"DF-1 draws a forbidden import {importer} -> {imported}"


def test_df2_marks_every_unimplemented_component_as_future() -> None:
    """DF-2: camera, MediaPipe, motion analysis, API, DB, frontend and Model B carry the `future` class."""
    block = "\n".join(df_block(2))
    assert "classDef future" in block
    for node in ("camera", "mediapipe", "motion", "api", "db", "frontend", "modelb"):
        assert re.search(rf"\b{node}\b[^\n]*:::future|class\s+[\w,]*\b{node}\b[\w,]*\s+future", block), f"{node} is not marked future"
    text = read(LEARNING / "DATA_FLOW.md")
    title = next(t for t in prose_sections(text, 3) if t.startswith("DF-2"))
    assert "מקרא" in prose_sections(text, 3)[title], "DF-2 has no legend line"


def test_implemented_terms_are_not_future() -> None:
    """No line of SYSTEM_OVERVIEW, ALGORITHM_GUIDE or GLOSSARY marks an implemented term as `[עתידי]`."""
    implemented = re.compile(r"Q-Learning|Dyna-Q|טבלת Q|Q-table|\breward\b|Planning step|epsilon-greedy", re.IGNORECASE)
    allowed_future = re.compile(r"MediaPipe|Model B|\bAPI\b|מצלמה|frontend|\bDB\b|מסד", re.IGNORECASE)
    problems = []
    for name in FUTURE_LABEL_CHECK_FILES:
        for number, line in enumerate(read(LEARNING / name).splitlines(), start=1):
            if "[עתידי]" in line and implemented.search(line) and not allowed_future.search(line) and "עודכן" not in line:
                problems.append(f"{name}:{number}: {line.strip()[:90]}")
    assert not problems, problems


def journal_entries(text: str) -> dict[str, str]:
    result = {}
    for title, body in prose_sections(text, 2).items():
        match = re.match(r"^([A-Z]{3}-\d{3}B?):", title)
        if match:
            result[match.group(1)] = body
    return result


def test_journal_entries() -> None:
    """The listed entries (14 plus RES-003) exist in order; each full entry has the 13 fixed subsections in order, none empty."""
    text = read(LEARNING / "DEVELOPMENT_JOURNAL.md")
    entry_ids = [match.group(1) for title in headings(text, 2) if (match := re.match(r"^([A-Z]{3}-\d{3}B?):", title))]
    assert tuple(entry_ids) == JOURNAL_ENTRY_ORDER
    entries = journal_entries(text)
    for entry_id in JOURNAL_ENTRY_ORDER:
        if entry_id in PLACEHOLDER_JOURNAL_ENTRIES:
            continue
        subsections = [(title, body) for title, body in prose_sections(entries[entry_id], 3).items()]
        titles = [re.sub(r"^\d+\.\s*", "", title) for title, _ in subsections]
        assert tuple(titles) == JOURNAL_SUBSECTIONS, f"{entry_id}: {titles}"
        assert all(body.strip() for _, body in subsections), f"{entry_id}: an empty subsection"


def test_journal_commit_references_are_known() -> None:
    """Every backticked 7-40 character hex token in the journal and CURRENT_STATE is a known commit."""
    unknown = []
    for name in ("DEVELOPMENT_JOURNAL.md", "CURRENT_STATE.md"):
        path = LEARNING / name
        if not path.exists():
            continue
        for number, token in inline_code_spans(read(path)):
            if re.fullmatch(r"[0-9a-f]{7,40}", token) and not any(commit.startswith(token) or token.startswith(commit) for commit in KNOWN_COMMITS):
                unknown.append(f"{name}:{number}: {token}")
    assert not unknown, unknown


def test_journal_dates_have_sources() -> None:
    """Every date in the journal appears in a task file, STATUS.md, docs/ or MORNING_REPORT, or on a commit line."""
    sources = []
    for pattern in ("workflow/tasks/**/*.md", "docs/*.md"):
        sources.extend(ROOT.glob(pattern))
    sources.extend([ROOT / "workflow" / "STATUS.md", LEARNING / "MORNING_REPORT.md"])
    corpus = "\n".join(read(path) for path in sources if path.exists())
    unsourced = []
    for number, line in enumerate(read(LEARNING / "DEVELOPMENT_JOURNAL.md").splitlines(), start=1):
        for date in re.findall(r"\d{4}-\d{2}-\d{2}", line):
            if date not in corpus and not any(commit in line for commit in KNOWN_COMMITS):
                unsourced.append(f"line {number}: {date}")
    assert not unsourced, unsourced


# ----- DEFENSE_QUESTIONS, START_HERE, CURRENT_STATE, CODE_MAP counts (EDU-002 call 3b) ---------

DEFENSE_TOPICS = (
    "למה Dyna-Q",
    "למה RL טבלאי מספיק",
    "למה סימולטור עצמאי",
    "למה בטיחות נפרדת מה-RL",
    "מה משתנה כשצעדי התכנון הם 0",
    "איך ה-reward משפיע על פעולות עתידיות",
    "איך מונעים פעולות לא חוקיות",
    "איך התנהגות סטוכסטית משפיעה על המודל",
    "למה התוצאות לא מוכיחות יעילות קלינית",
    "איך מתחברים בעתיד ל-MediaPipe ול-frontend",
    "אילו פרמטרים לא אושרו ולמה",
)
ORIGINAL_QUESTIONS = 22
STATUS_MARKER_RE = re.compile(r"`\[(?:SIM|PROP|מימוש|עתידי)\]`|Proposed|Preliminary")
CITATION_RE = re.compile(r"::|docs/|\.md")


def defense_questions(text: str) -> dict[int, str]:
    """Question number -> its question line plus answer, for every `**N. ...**` line."""
    questions: dict[int, list[str]] = {}
    current: int | None = None
    for _, line in prose_lines(text):
        match = re.match(r"^\*\*(\d+)\. ", line)
        if match:
            current = int(match.group(1))
            questions[current] = []
        elif line.startswith("## "):
            current = None
        if current is not None:
            questions[current].append(line)
    return {number: "\n".join(lines) for number, lines in questions.items()}


def topic_rows(text: str) -> dict[str, list[int]]:
    """Topic -> question numbers listed in its row of the mapping table (section whose title has 'מיפוי')."""
    mapping = next(body for title, body in prose_sections(text, 2).items() if "מיפוי" in title)
    rows = {}
    for line in mapping.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0] in DEFENSE_TOPICS:
            rows[cells[0]] = [int(number) for number in re.findall(r"\d+", cells[1])]
    return rows


def test_defense_questions_cover_every_brief_topic() -> None:
    """Questions 1-22 are kept, at least 11 new ones exist, and the table maps all 11 topics to real questions."""
    text = read(LEARNING / "DEFENSE_QUESTIONS.md")
    questions = defense_questions(text)
    assert sorted(questions) == list(range(1, len(questions) + 1)), sorted(questions)
    assert len(questions) >= ORIGINAL_QUESTIONS + 11, len(questions)
    rows = topic_rows(text)
    assert set(rows) == set(DEFENSE_TOPICS), set(DEFENSE_TOPICS) - set(rows)
    for topic, numbers in rows.items():
        assert numbers, f"{topic}: no question number"
        assert all(number in questions for number in numbers), f"{topic}: {numbers} is not a question"
        assert any(number > ORIGINAL_QUESTIONS for number in numbers), f"{topic}: no new question"
    for number, body in questions.items():
        if number > ORIGINAL_QUESTIONS:
            assert STATUS_MARKER_RE.search(body), f"question {number}: no status label"
            assert CITATION_RE.search(body), f"question {number}: no code or document citation"


def test_defense_checks_are_not_vacuous() -> None:
    sample = "## ו. x\n\n**1. q?**\nanswer\n\n**2. q2?**\nanswer\n\n## ז. מיפוי\n\n| נושא | שאלה |\n|---|---|\n| למה Dyna-Q | 2 |\n"
    assert sorted(defense_questions(sample)) == [1, 2]
    assert topic_rows(sample) == {"למה Dyna-Q": [2]}
    assert not STATUS_MARKER_RE.search("a plain answer") and STATUS_MARKER_RE.search("this is Proposed")
    assert not CITATION_RE.search("no citation here") and CITATION_RE.search("see `docs/EXPERIMENTS.md`")


def markdown_link_targets(text: str) -> set[str]:
    """File parts of every Markdown link, with inline code removed first (as in the link test)."""
    cleaned = "\n".join(re.sub(r"`[^`\n]*`", "", line) for _, line in prose_lines(text))
    return {target.split("#", 1)[0] for target in LINK_PATTERN.findall(cleaned)}


LEGEND_LABELS = ("[מימוש]", "[עתידי]", "[SIM]", "[PROP]", "[REQ]", "Approved", "Preliminary", "Proposed")


def test_start_here_has_legend_reading_paths_links_and_commands() -> None:
    """START_HERE: the legend, three reading paths, a link to every learning file, STATUS.md and the 3 commands."""
    text = read(LEARNING / "START_HERE.md")
    legend = next(body for title, body in prose_sections(text, 2).items() if "מקרא" in title)
    missing = [label for label in LEGEND_LABELS if label not in legend]
    assert not missing, missing
    paths = [line for _, line in prose_lines(text) if re.match(r"^\*\*\([אבג]\)", line)]
    assert len(paths) == 3, paths
    targets = markdown_link_targets(text)
    expected = {path.name for path in LEARNING.glob("*.md")}
    assert expected <= targets, sorted(expected - targets)
    assert "../workflow/STATUS.md" in targets
    commands = "\n".join("\n".join(lines) for language, lines, _ in fenced_blocks(text) if language == "powershell")
    for fragment in ("pytest", "experiments.demo_simulation", "experiments.train_agent"):
        assert fragment in commands, fragment


CURRENT_STATE_SECTIONS = (
    "1. ארכיטקטורה נוכחית",
    "2. רכיבים שהושלמו",
    "3. אישורים ממתינים",
    "4. מגבלות ידועות",
    "5. ענף ונקודת שמירה אחרונה",
    "6. שינויים שלא נכנסו ל-commit",
    "7. היכן בדיוק נעצר הפיתוח",
    "8. המשימה הבאה המומלצת",
    "9. איך לחדש עבודה",
)


def test_current_state_has_nine_sections_and_anchors() -> None:
    """CURRENT_STATE: the 9 sections in order, the branch, the checkpoint, and links to STATUS, START_HERE, the journal."""
    text = read(LEARNING / "CURRENT_STATE.md")
    titles = [title for title in headings(text, 2) if re.match(r"^\d+\. ", title)]
    assert tuple(titles) == CURRENT_STATE_SECTIONS, titles
    body = prose_sections(text, 2)
    assert all(body[title].strip() for title in CURRENT_STATE_SECTIONS), "an empty section"
    assert "backend-development" in text and "0c7b9c8" in text
    targets = markdown_link_targets(text)
    assert {"../workflow/STATUS.md", "START_HERE.md", "DEVELOPMENT_JOURNAL.md"} <= targets, targets
    for decisions in ("D-001..D-015", "D-020..D-044"):
        assert decisions in body["3. אישורים ממתינים"], decisions


def test_code_map_test_counts_match_the_suite() -> None:
    """Each `tests/<file>.py (N)` row of CODE_MAP section 3 equals the number of `test_` functions in that file."""
    text = read(LEARNING / "CODE_MAP.md")
    rows = re.findall(r"\| `(tests/[\w/]+\.py)` \((\d+)\)", text)
    assert len(rows) >= 20, "the row scan found too few rows: the scan itself is broken"
    wrong = []
    for relative, quoted in rows:
        tree = ast.parse(read(ROOT / relative))
        actual = sum(1 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))
        if actual != int(quoted):
            wrong.append(f"{relative}: quoted {quoted}, actual {actual}")
    assert not wrong, wrong
