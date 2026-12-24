
from pathlib import Path
import json

import app.analyzers as analyzers


def test_python_files_finds_root_and_nested_files(tmp_path: Path):
    (tmp_path / "root.py").write_text("print('hello')")

    app_dir = tmp_path / "app"
    app_dir.mkdir()
    (app_dir / "example.py").write_text("print('hello')")

    venv_dir = tmp_path / "venv"
    venv_dir.mkdir()
    (venv_dir / "ignored.py").write_text("print('ignored')")

    files = analyzers._python_files(tmp_path)

    assert "root.py" in files
    assert "app/example.py" in files
    assert not any("venv" in file for file in files)


def test_bandit_accepts_string_repository_path(tmp_path: Path, monkeypatch):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "example.py").write_text("x = 1\nassert x")

    payload = {
        "results": [{
            "test_id": "B101",
            "test_name": "assert_used",
            "issue_text": "Use of assert detected.",
            "issue_severity": "LOW",
            "filename": "app/example.py",
            "line_number": 3,
            "issue_confidence": "HIGH",
            "code": "2: x = 1\n3: assert x",
        }]
    }

    monkeypatch.setattr(
        analyzers.shutil,
        "which",
        lambda _: "bandit",
    )
    monkeypatch.setattr(
        analyzers,
        "_run",
        lambda *args, **kwargs: json.dumps(payload),
    )

    findings = analyzers.run_bandit(str(tmp_path))

    assert len(findings) == 1
    assert findings[0].source == "bandit"
    assert findings[0].severity == "low"


def test_bandit_scans_root_level_python_file(tmp_path: Path, monkeypatch):
    (tmp_path / "example.py").write_text("assert True")

    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        return '{"results": []}'

    monkeypatch.setattr(
        analyzers.shutil,
        "which",
        lambda _: "bandit",
    )
    monkeypatch.setattr(analyzers, "_run", fake_run)

    analyzers.run_bandit(tmp_path)

    assert "example.py" in captured["command"]


def test_semgrep_scans_root_level_python_file(tmp_path: Path, monkeypatch):
    (tmp_path / "example.py").write_text("assert True")

    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        return '{"results": []}'

    monkeypatch.setattr(
        analyzers.shutil,
        "which",
        lambda _: "semgrep",
    )
    monkeypatch.setattr(analyzers, "_run", fake_run)

    analyzers.run_semgrep(tmp_path)

    assert "example.py" in captured["command"]
