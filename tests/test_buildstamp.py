"""The deploy check refuses a stale build number. It does not deploy."""

from pathlib import Path

from scripts.buildstamp import audit, is_shipped, real_life_problems, stamp_text


def test_a_changed_file_with_the_same_number_is_refused():
    files = [("static/js/app.js", 'import "./view.js?v=20261221-10";\n')]
    problems = audit("20261221-10", "20261221-10", files, {"static/js/app.js"})
    assert problems == ["1 shipped files changed and the build number is still 20261221-10"]


def test_an_old_number_left_behind_is_refused():
    files = [
        ("server.py", 'BUILD = "20261221-11"\n'),
        ("static/sw.js", 'const CACHE = "ab-20261221-10";\n'),
    ]
    problems = audit("20261221-11", "20261221-10", files, {"build.txt", "server.py", "static/sw.js"})
    assert problems == ["static/sw.js still says 20261221-10"]


def test_a_bumped_number_stamped_everywhere_passes():
    number = "20261221-11"
    files = [
        ("server.py", f'BUILD = "{number}"\n'),
        ("static/js/view.js", f'export const BUILD = "{number}";\nimport "./a.js?v={number}";\n'),
        ("static/js/footer.js", f'const PAGE_BUILD = "{number}";\n'),
        ("static/sw.js", f'const CACHE = "ab-{number}";\n'),
    ]
    problems = audit(number, "20261221-10", files, {"server.py", "static/js/view.js", "static/js/footer.js", "static/sw.js"})
    assert problems == []


def test_stamp_writes_the_one_number_into_every_copy():
    raw = '\n'.join([
        'BUILD = "20261221-9"',
        'export const BUILD = "20261221-9";',
        'const PAGE_BUILD = "20261221-9";',
        'const CACHE = "ab-20261221-9";',
        'import "./app.js?v=20261221-9";',
    ])
    stamped = stamp_text(raw, "20261221-11")
    assert "20261221-9" not in stamped
    assert stamped.count("20261221-11") == 5


def test_stamp_writes_the_readme_sentence():
    stamped = stamp_text("This build (20261221-10) is the bill desk.", "20261222-1")
    assert stamped == "This build (20261222-1) is the bill desk."


def test_a_test_file_is_not_a_shipped_file():
    assert is_shipped("tests/test_api.py") is False
    assert is_shipped("server.py") is True
    assert is_shipped("static/css/app.css") is True


def test_stamp_refuses_until_this_commit_passed():
    head = "abc123"
    assert real_life_problems(head, "") == [f"no passed real-life run for {head}"]
    assert real_life_problems(head, "commit other\ntime 2026-12-26T15:00:00Z\n") == [f"no passed real-life run for {head}"]
    assert real_life_problems(head, f"commit {head}\n") == [f"no passed real-life run for {head}"]
    assert real_life_problems(head, f"commit {head}\ntime 2026-12-26T15:00:00Z\n") == []


def test_stamp_on_a_tree_matches_build_txt(tmp_path: Path):
    (tmp_path / "build.txt").write_text("20261221-11\n", encoding="utf-8")
    static = tmp_path / "static" / "js"
    static.mkdir(parents=True)
    (static / "app.js").write_text('import "./view.js?v=20261221-10";\n', encoding="utf-8")
    (tmp_path / "server.py").write_text('BUILD = "20261221-10"\n', encoding="utf-8")
    import scripts.buildstamp as buildstamp

    assert buildstamp.stamp(tmp_path) == 2
    assert "20261221-11" in (static / "app.js").read_text(encoding="utf-8")
    assert 'BUILD = "20261221-11"' in (tmp_path / "server.py").read_text(encoding="utf-8")
