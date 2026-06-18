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


def _init(tmp_path, schema_text, *extra):
    schema = tmp_path / ".env.schema"
    schema.write_text(schema_text)
    target = tmp_path / ".env"
    env = {**os.environ, "PYTHONPATH": SRC}
    r = subprocess.run(
        [sys.executable, "-m", "envcheck.cli", str(target), "-s", str(schema),
         "--init", "--no-color", *extra],
        capture_output=True, text=True, env=env,
    )
    return r, target


def test_cli_init_scaffolds_env(tmp_path):
    r, target = _init(tmp_path, "PORT: port\nDEBUG: bool, optional, default=false\n")
    assert r.returncode == 0 and "wrote" in r.stdout
    body = target.read_text()
    assert "PORT=8080" in body and "DEBUG=false" in body


def test_cli_init_refuses_overwrite_then_forces(tmp_path):
    (tmp_path / ".env").write_text("PORT=1\n")
    r, target = _init(tmp_path, "PORT: port")
    assert r.returncode == 2 and "already exists" in r.stdout
    assert target.read_text() == "PORT=1\n"           # untouched
    r2, _ = _init(tmp_path, "PORT: port", "--force")
    assert r2.returncode == 0 and "PORT=8080" in target.read_text()
