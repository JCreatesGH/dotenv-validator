import subprocess, sys, os, textwrap
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[1] / "src")


def run(tmp_path, env_text, schema_text, *extra):
    (tmp_path / ".env").write_text(env_text)
    (tmp_path / ".env.schema").write_text(schema_text)
    env = {**os.environ, "PYTHONPATH": SRC}
    return subprocess.run(
        [sys.executable, "-m", "envcheck.cli", str(tmp_path / ".env"),
         "-s", str(tmp_path / ".env.schema"), "--no-color", *extra],
        capture_output=True, text=True, env=env,
    )


def test_cli_pass(tmp_path):
    r = run(tmp_path, "PORT=8080\n", "PORT: port")
    assert r.returncode == 0 and "valid" in r.stdout


def test_cli_fail(tmp_path):
    r = run(tmp_path, "PORT=nope\n", "PORT: port")
    assert r.returncode == 1 and "problem" in r.stdout
