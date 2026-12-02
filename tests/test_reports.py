import hashlib
import json
from pathlib import Path

import pytest

from experiment_auditor.reports import CRITERIA, harness_evidence_paths, validate_index


def test_harness_evidence_manifest_rejects_traversal(tmp_path: Path) -> None:
    project = tmp_path / "auditor"
    (project / "docs").mkdir(parents=True)
    evidence = tmp_path / "proof.json"
    evidence.write_text("{}")
    manifest = project / "docs/harness-runs.json"
    manifest.write_text(json.dumps(["proof.json"]))
    assert harness_evidence_paths(project, tmp_path) == [manifest, evidence]
    manifest.write_text(json.dumps(["../outside.json"]))
    with pytest.raises(ValueError, match="escapes workspace"):
        harness_evidence_paths(project, tmp_path)


def test_final_report_requires_independent_complete_hash_verified_evidence(tmp_path: Path) -> None:
    path = tmp_path / "proof.json"
    path.write_text('{"unit_only":true}')
    index = {
        "independent_review": {"status": "accepted", "reviewer": "unit-reviewer"},
        "criteria": [
            {
                "id": identifier,
                "status": "verified",
                "verification": "Unit gate check",
                "evidence": [
                    {"path": "proof.json", "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                ],
            }
            for identifier in CRITERIA
        ],
    }
    validate_index(index, tmp_path)
    with pytest.raises(ValueError, match="25"):
        validate_index({**index, "criteria": index["criteria"][:-1]}, tmp_path)
    with pytest.raises(ValueError, match="independent"):
        validate_index({**index, "independent_review": {"status": "pending"}}, tmp_path)
    path.write_text("changed")
    with pytest.raises(ValueError, match="SHA changed"):
        validate_index(index, tmp_path)


def render_latex(markdown: str) -> str:
    import shutil
    import subprocess

    if shutil.which("pandoc") is None:
        pytest.skip("Pandoc is required for document renderer integration")
    renderer = Path(__file__).resolve().parents[1] / "docs/reports/inline-code.lua"
    return subprocess.run(
        [
            "pandoc",
            "-f",
            "markdown",
            "-t",
            "latex",
            "--no-highlight",
            "--lua-filter",
            str(renderer),
        ],
        input=markdown,
        text=True,
        capture_output=True,
        check=True,
    ).stdout


@pytest.mark.parametrize(
    "markdown",
    [
        "```python\nprint(`this_is_a_long_identifier_but_code_should_remain_verbatim`)\n```\n",
        "~~~python\nprint(`this_is_a_long_identifier_but_code_should_remain_verbatim`)\n~~~\n",
        "    print(`this_is_a_long_identifier_but_code_should_remain_verbatim`)\n",
    ],
)
def test_ast_filter_never_changes_fenced_or_indented_code(markdown: str) -> None:
    latex = render_latex(markdown)
    content = latex.split(r"\begin{verbatim}", 1)[1].split(r"\end{verbatim}", 1)[0]
    assert content.strip() == "print(`this_is_a_long_identifier_but_code_should_remain_verbatim`)"
    assert r"\texttt" not in content and r"\allowbreak" not in content


def test_ast_inline_filter_handles_double_backticks_and_prose() -> None:
    latex = render_latex(
        "`x` ordinary prose longer than twenty four characters before "
        "``literal `backtick` value`` and `long_identifier_with_multiple_components`."
    )
    assert "ordinary prose longer than twenty four characters before" in latex.replace("\n", " ")
    assert latex.count(r"\texttt{") == 3
    assert "`backtick`" in latex.replace(r"\allowbreak{}", "")
    assert r"\allowbreak{}" in latex
