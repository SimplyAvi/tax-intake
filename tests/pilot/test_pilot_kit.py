"""Intent: the pilot agreement promises that the only thing leaving the firm is a weekly counts report with no names, numbers or amounts, and the
attorney packet (docs/pilot/05-attorney-questions.md) tells the attorney exactly what that report holds. The packet's list must be the report's
real lines, so a report line added or removed without telling the attorney fails here.
Fixtures: a real encrypted vault with nothing in it; the report's own labels do not depend on data."""
import re
from pathlib import Path

from taipilot import report

PILOT = Path(__file__).resolve().parents[2] / "docs" / "pilot"
LISTS = ("01-pilot-agreement.md", "05-attorney-questions.md")


def printed_labels(text: str) -> list[str]:
    return [line.split(":")[0] for line in text.splitlines()[2:] if line and not line.startswith(" ")]


def listed_in(name: str) -> list[str]:
    block = re.search(r"<!-- report-lines:start -->\n(.*?)<!-- report-lines:end -->", (PILOT / name).read_text(), re.S).group(1)
    return [line[2:].strip() for line in block.splitlines() if line.startswith("- ")]


def test_the_agreement_and_the_attorney_questions_list_exactly_the_lines_the_weekly_report_prints(vault):
    text = report.render(report.weekly(vault))
    assert text.splitlines()[0].startswith("Tax intake weekly counts, week ending ")
    for name in LISTS:
        assert ["week ending"] + printed_labels(text) == listed_in(name), name


ROOT = PILOT.parents[1]
CLOUD = (PILOT / "02b-wisp-addendum-aws.md").read_text()


def test_the_cloud_addendum_names_only_tests_and_files_that_exist_and_keeps_the_attorney_banner():
    """Intent: the cloud WISP addendum's evidence cells must each name a real test, so a renamed or deleted test fails here."""
    assert CLOUD.splitlines()[2].startswith("> **DRAFT FOR ATTORNEY REVIEW.")
    sources = "\n".join(p.read_text() for p in [*(ROOT / "tests").rglob("*.py"), *(ROOT / "deploy").rglob("*.py")])
    names = set(re.findall(r"`(test_\w+)", CLOUD)) | set(re.findall(r"::(test_\w+)", CLOUD))
    assert len(names) > 20
    assert [n for n in sorted(names) if f"def {n}(" not in sources] == []
    tofu = (ROOT / "deploy/aws/tests/mocked.tftest.hcl").read_text()
    runs = set(re.findall(r"run `(\w+)`", CLOUD))
    assert runs and [r for r in runs if f'run "{r}"' not in tofu] == []
    paths = {p.split("::")[0] for p in re.findall(r"`((?:tests|deploy)/[\w./-]+)", CLOUD)}
    assert [p for p in sorted(paths) if not (ROOT / p).exists()] == []
