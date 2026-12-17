import subprocess

import pytest

from settings_sync import git_io


def test_list_tags_returns_tags_in_version_order(tmp_path, monkeypatch):
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(
            cmd, 0, stdout="v2.6.0\nv2.5.2\nv2.5.1\n", stderr=""
        )

    monkeypatch.setattr(git_io.subprocess, "run", fake_run)
    tags = git_io.list_tags(tmp_path)
    assert tags == ["v2.6.0", "v2.5.2", "v2.5.1"]
    assert calls == [["git", "-C", str(tmp_path), "tag", "--list", "--sort=-v:refname"]]


def test_previous_tag_returns_tag_before_target(tmp_path, monkeypatch):
    monkeypatch.setattr(
        git_io, "list_tags", lambda _: ["v2.6.0", "v2.5.2", "v2.5.1"]
    )
    assert git_io.previous_tag(tmp_path, "v2.6.0") == "v2.5.2"
    assert git_io.previous_tag(tmp_path, "v2.5.1") is None


def test_previous_tag_skips_pre_releases_for_a_final_release(tmp_path, monkeypatch):
    # `git tag --sort=-v:refname` order: a pre-release sorts after its final.
    monkeypatch.setattr(
        git_io,
        "list_tags",
        lambda _: ["4.0.1", "4.0.0-rc1", "4.0.0", "3.8.0-beta.2", "3.8.0", "3.7.0"],
    )
    assert git_io.previous_tag(tmp_path, "4.0.1") == "4.0.0"
    assert git_io.previous_tag(tmp_path, "4.0.0") == "3.8.0"
    assert git_io.previous_tag(tmp_path, "3.8.0") == "3.7.0"


def test_previous_tag_skips_pre_releases_when_no_final_followed(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        git_io, "list_tags", lambda _: ["4.0.1", "4.0.0-RC.2", "4.0.0-rc1", "3.8.0"]
    )
    assert git_io.previous_tag(tmp_path, "4.0.1") == "3.8.0"


def test_previous_tag_falls_back_to_a_pre_release_when_no_final_precedes(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        git_io, "list_tags", lambda _: ["1.0.1", "1.0.0-rc2", "1.0.0-rc1"]
    )
    assert git_io.previous_tag(tmp_path, "1.0.1") == "1.0.0-rc2"


def test_previous_tag_keeps_post_release_builds_for_a_final_release(
    tmp_path, monkeypatch
):
    # Hotfix and debug builds reach the chart, so they stay eligible baselines.
    monkeypatch.setattr(
        git_io,
        "list_tags",
        lambda _: ["2.3.5", "2.3.4-hotfix2", "2.3.4-hotfix1", "2.3.4"],
    )
    assert git_io.previous_tag(tmp_path, "2.3.5") == "2.3.4-hotfix2"


def test_previous_tag_keeps_pre_releases_for_a_pre_release(tmp_path, monkeypatch):
    monkeypatch.setattr(
        git_io, "list_tags", lambda _: ["4.0.0-rc2", "4.0.0-rc1", "3.8.0"]
    )
    assert git_io.previous_tag(tmp_path, "4.0.0-rc2") == "4.0.0-rc1"


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("4.0.0-rc1", True),
        ("v4.0.0-rc.2", True),
        ("4.0.0-RC-3", True),
        ("4.0.0-beta.1", True),
        ("4.0.0-alpha", True),
        ("4.0.0-dev3", True),
        ("4.0.0-preview.1", True),
        ("4.0.0", False),
        ("v4.0.0", False),
        ("release-rc", False),
        ("2.3.4-hotfix2", False),
        ("1.8.3-dbg01", False),
        ("3.8.3-debug-2", False),
        ("4.0.0-rcache", False),
        ("4.0.0+build.2026.12.17-hotfix", False),
        ("4.0.0+build.2026.12.17-dev.2", False),
        ("Player.Api.Client.3.5.1-rc3", True),
    ],
)
def test_is_prerelease_tag(tag, expected):
    assert git_io.is_prerelease_tag(tag) is expected


def test_previous_tag_returns_none_when_target_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(git_io, "list_tags", lambda _: ["v2.5.2", "v2.5.1"])
    assert git_io.previous_tag(tmp_path, "v2.6.0") is None


def test_show_file_at_ref_returns_content(tmp_path, monkeypatch):
    def fake_run(cmd, **kwargs):
        assert cmd == ["git", "-C", str(tmp_path), "show", "v1.0.0:x.json"]
        return subprocess.CompletedProcess(cmd, 0, stdout='{"a": 1}', stderr="")

    monkeypatch.setattr(git_io.subprocess, "run", fake_run)
    assert git_io.show_file_at_ref(tmp_path, "v1.0.0", "x.json") == '{"a": 1}'


def test_show_file_at_ref_returns_none_when_file_missing(tmp_path, monkeypatch):
    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(
            cmd, 128, stdout="", stderr="fatal: path 'x.json' does not exist"
        )

    monkeypatch.setattr(git_io.subprocess, "run", fake_run)
    assert git_io.show_file_at_ref(tmp_path, "v1.0.0", "x.json") is None
