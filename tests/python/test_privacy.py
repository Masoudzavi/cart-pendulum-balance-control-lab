"""Nothing private may be tracked or recorded in the commit log."""
import os
import re
import subprocess

import pytest

from cartpendulum.config import ROOT

FORBIDDEN = (".mlx", ".mat", ".docx", ".doc", ".pdf", ".zip", ".jpg", ".jpeg", ".pptx", ".xlsx")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com)[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
ALLOWED = {"noreply" + "@" + "github.com"}  # GitHub's committer address for merges made on the web
USER_PATH = re.compile(r"[A-Za-z]:(\\|/){1,4}Users(\\|/)|(?<![A-Za-z0-9_])/(home|Users|c/Users)/[A-Za-z]")
SECRET = re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8").stdout


def texts():
    for name in git("ls-files", "-z").split("\0"):
        if name:
            yield name, (ROOT / name).read_text(encoding="utf-8", errors="replace")
    yield "commit log", git("log", "--all", "--format=%an <%ae>%n%cn <%ce>%n%B")


def test_no_private_file_types_were_ever_committed():
    names = git("log", "--all", "--name-only", "--format=").split()
    assert not [n for n in names if n.lower().endswith(FORBIDDEN)]


@pytest.mark.parametrize("pattern", [EMAIL, USER_PATH, SECRET], ids=["email", "user path", "secret"])
def test_tracked_text_and_log_are_clean(pattern):
    assert [name for name, text in texts() if any(m.group(0) not in ALLOWED for m in pattern.finditer(text))] == []


def test_the_patterns_do_catch_what_they_claim():
    assert EMAIL.search("someone" + "@" + "example.org")
    assert USER_PATH.search("C:" + "\\Users\\someone") and USER_PATH.search("/home" + "/someone")
    assert not EMAIL.search("1+name@users.noreply.github.com")


def test_commits_use_the_noreply_address_without_co_authors():
    log = git("log", "--all", "--format=%ae%x09%ce%x09%B%x00")
    for record in filter(str.strip, log.split("\0")):
        author, committer, message = record.strip().split("\t", 2)
        assert author.endswith("@users.noreply.github.com") and (committer.endswith("@users.noreply.github.com") or committer == "noreply@github.com")
        assert "co-authored-by" not in message.lower()


def test_identifier_is_absent():
    pattern = os.environ.get("STUDENT_ID_PATTERN")
    if not pattern:
        pytest.skip("STUDENT_ID_PATTERN is not set, so the identifier scan did not run")
    hits = [name for name, text in texts() if re.search(pattern, text)]
    hits += ["file name" for name in git("ls-files").splitlines() if re.search(pattern, name)]
    assert not hits, f"identifier found in {len(hits)} place(s)"
