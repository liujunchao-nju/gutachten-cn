from gutachten_cn.check import check_report, STATUS_MISSING, STATUS_STOPPED
from gutachten_cn.cli import main
from gutachten_cn.practice import missed_cards
from gutachten_cn.schemas import load_system


def test_cards_are_only_missing_and_no_input():
    system = load_system("three-tier")
    label = check_report(system, "")["details"][0]["check"]
    result = check_report(system, "# " + label + "\n个人草稿\n不再审查")
    assert any(r["status"] == STATUS_STOPPED for r in result["details"])
    cards = missed_cards(system, result)
    assert "个人草稿" not in cards
    assert len(cards.splitlines()) == sum(r["status"] == STATUS_MISSING for r in result["details"])


def test_cards_cli(tmp_path):
    source = tmp_path / "test.md"
    source.write_text("", encoding="utf-8")
    out = tmp_path / "cards.tsv"
    assert main(["check", "--system", "three-tier", "--file", str(source),
                 "--format", "tsv", "--out", str(out)]) == 1
    rows = out.read_text(encoding="utf-8").strip().splitlines()
    assert rows and all(len(row.split("\t")) == 2 for row in rows)


def test_complete_no_cards():
    system = load_system("three-tier")
    text = "\n".join("# " + d["check"] for d in check_report(system, "")["details"])
    assert not missed_cards(system, check_report(system, text))
