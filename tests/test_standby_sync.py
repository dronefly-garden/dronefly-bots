"""Tests for the standby sync: bin/publish_standby, bin/apply_standby, the manifest read.

Run from this checkout with the shared virtualenv:

    uv run --project ../dronefly-monorepo pytest -q tests

The workspace DB fixtures use the real schema from `dronefly.core.workspace.db`, so the
snapshot/apply tests run against the same v5 DDL the bots write.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

BIN = Path(__file__).resolve().parents[1] / "bin"


def load_script(name: str):
    """Import an extensionless script from bin/ as a module."""
    loader = importlib.machinery.SourceFileLoader(f"ops_{name}", str(BIN / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = module
    loader.exec_module(module)
    return module


publish_standby = load_script("publish_standby")
apply_standby = load_script("apply_standby")
check_standby = load_script("check_standby")
check_intents = load_script("check_intents")
push_taxa_db = load_script("push_taxa_db")
refresh_taxa_db_copies = load_script("refresh_taxa_db_copies")


def git(cwd: Path, *args: str) -> str:
    env = dict(os.environ)
    env.update(
        GIT_AUTHOR_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Test",
        GIT_COMMITTER_EMAIL="test@example.invalid",
    )
    done = subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env
    )
    assert done.returncode == 0, f"git {' '.join(args)}: {done.stderr}"
    return done.stdout.strip()


def commit_repo(path: Path, files: dict[str, str]) -> str:
    """Create (or add to) a working repo with the files committed; returns HEAD."""
    path.mkdir(parents=True, exist_ok=True)
    if not (path / ".git").exists():
        git(path, "init", "--quiet", "-b", "main")
    for name, content in files.items():
        (path / name).write_text(content)
    git(path, "add", ".")
    git(path, "commit", "--quiet", "-m", "commit")
    return git(path, "rev-parse", "HEAD")


def create_workspace_db(path: Path, schema) -> None:
    """A workspace DB with the real v5 schema and a little of everything in it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(schema.SCHEMA_V5_SQL)
        conn.execute(
            "INSERT INTO schema_meta (id, schema_version, updated_at) VALUES (1, ?, 'x')",
            (schema.SCHEMA_VERSION,),
        )
        conn.execute("INSERT INTO scopes (namespace, key) VALUES ('workspace', 'global')")
        conn.execute(
            "INSERT INTO scoped_settings (scope_id, name, value_json)"
            " VALUES (1, 'red_import_done', 'true')"
        )
        conn.execute(
            "INSERT INTO menu_sessions (message_key, menu_kind, state_blob, expires_at,"
            " created_at, updated_at)"
            " VALUES ('m1', 'TaxonMenu', x'00', '2099-01-01T00:00:00Z', 'x', 'x')"
        )
        conn.commit()
    finally:
        conn.close()


def read_db(path: Path) -> dict:
    conn = sqlite3.connect(str(path))
    try:
        return {
            "schema_version": conn.execute(
                "SELECT schema_version FROM schema_meta WHERE id = 1"
            ).fetchone()[0],
            "menu_sessions": conn.execute("SELECT count(*) FROM menu_sessions").fetchone()[0],
            "settings": conn.execute(
                "SELECT name, value_json FROM scoped_settings ORDER BY name"
            ).fetchall(),
        }
    finally:
        conn.close()


REPO_FILES = {
    "dronefly-monorepo": {
        ".gitignore": ".venv/\n",
        "pyproject.toml": "[project]\nname = 'dronefly-monorepo'\n",
    },
    "dronefly": {"file.txt": "one"},
}


def make_origin(tmp_path: Path, name: str, files: dict[str, str]) -> dict:
    """A bare origin with two commits: the bundle's target, and one commit behind it."""
    seed = tmp_path / "seed" / name
    behind = commit_repo(seed, files)
    (seed / "second.txt").write_text("two")
    git(seed, "add", "second.txt")
    git(seed, "commit", "--quiet", "-m", "second commit")
    head = git(seed, "rev-parse", "HEAD")
    bare = tmp_path / "origins" / f"{name}.git"
    bare.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--bare", "--quiet", str(seed), str(bare)], check=True)
    return {"bare": bare, "head": head, "behind": behind}


@pytest.fixture(scope="session")
def workspace_schema():
    return pytest.importorskip("dronefly.core.workspace.db")


@pytest.fixture
def scenario(tmp_path, workspace_schema, monkeypatch):
    """A primary that would publish, its bundle, and an empty standby with a Red config."""
    origins = {name: make_origin(tmp_path, name, files) for name, files in REPO_FILES.items()}
    primary = tmp_path / "primary"
    for name, info in origins.items():
        subprocess.run(
            ["git", "clone", "--quiet", str(info["bare"]), str(primary / name)], check=True
        )
    primary_data = tmp_path / "primary-data" / "Dronefly"
    primary_db = primary_data / "cogs" / "INatCog" / "workspace.db"
    create_workspace_db(primary_db, workspace_schema)
    primary_config = tmp_path / "primary-red-config.json"
    primary_config.write_text(json.dumps({"Dronefly": {"DATA_PATH": str(primary_data)}}))

    bundle = tmp_path / "standby-sync"
    monkeypatch.setenv("REDBOT_CONFIG", str(primary_config))
    monkeypatch.setenv("DRONEFLY_MONOREPO", str(primary / "dronefly-monorepo"))
    monkeypatch.setenv("SYNC_DIR", str(bundle))
    assert publish_standby.main(["--no-publish"]) == 0

    standby = tmp_path / "standby"
    standby_data = tmp_path / "standby-data" / "Dronefly"
    standby_data.mkdir(parents=True)
    standby_config = tmp_path / "standby-red-config.json"
    standby_config.write_text(json.dumps({"Dronefly": {"DATA_PATH": str(standby_data)}}))

    sync_calls: list[Path] = []
    monkeypatch.setattr(apply_standby, "running_instances", lambda: [])
    monkeypatch.setattr(
        apply_standby, "sync_env", lambda monorepo, python="": sync_calls.append(monorepo)
    )
    monkeypatch.setattr(
        apply_standby, "code_schema_version", lambda monorepo: workspace_schema.SCHEMA_VERSION
    )
    monkeypatch.setenv("REDBOT_CONFIG", str(standby_config))
    monkeypatch.setenv("DRONEFLY_MONOREPO", str(standby / "dronefly-monorepo"))
    return {
        "origins": origins,
        "primary_db": primary_db,
        "bundle": bundle,
        "manifest": json.loads((bundle / "deployed.json").read_text()),
        "standby": standby,
        "standby_db": standby_data / "cogs" / "INatCog" / "workspace.db",
        "sync_calls": sync_calls,
    }


def test_publish_manifest_and_snapshots(scenario, workspace_schema):
    manifest = scenario["manifest"]
    assert set(manifest["repos"]) == set(REPO_FILES)
    for name, info in scenario["origins"].items():
        entry = manifest["repos"][name]
        assert entry["head"] == info["head"]
        assert entry["branch"] == "main"
        assert entry["origin"] == str(info["bare"])
    assert set(manifest["bots"]) == {"Dronefly"}
    meta = manifest["bots"]["Dronefly"]
    snapshot = scenario["bundle"] / "Dronefly" / "workspace.db"
    assert meta["schema_version"] == workspace_schema.SCHEMA_VERSION
    assert meta["sha256"] == hashlib.sha256(snapshot.read_bytes()).hexdigest()
    assert sorted(p.name for p in snapshot.parent.iterdir()) == ["workspace.db"]
    dump = read_db(snapshot)
    assert dump["menu_sessions"] == 0
    assert ("red_import_done", "true") in dump["settings"]
    # the live database was read, not modified
    assert read_db(scenario["primary_db"])["menu_sessions"] == 1


def test_publish_dry_run_changes_nothing(tmp_path, monkeypatch):
    origin = make_origin(tmp_path, "dronefly-monorepo", REPO_FILES["dronefly-monorepo"])
    primary = tmp_path / "primary"
    subprocess.run(
        ["git", "clone", "--quiet", str(origin["bare"]), str(primary / "dronefly-monorepo")],
        check=True,
    )
    config = tmp_path / "red.json"
    config.write_text("{}")
    bundle = tmp_path / "standby-sync"
    monkeypatch.setenv("REDBOT_CONFIG", str(config))
    monkeypatch.setenv("DRONEFLY_MONOREPO", str(primary / "dronefly-monorepo"))
    monkeypatch.setenv("SYNC_DIR", str(bundle))
    assert publish_standby.main(["--dry-run"]) == 0
    assert not bundle.exists()


def test_snapshot_tolerates_a_db_without_menu_sessions(tmp_path, workspace_schema):
    # Production's schema-5 DB on 2026-12-30 predated the menu_sessions table.
    live = tmp_path / "live" / "workspace.db"
    create_workspace_db(live, workspace_schema)
    conn = sqlite3.connect(str(live))
    try:
        conn.execute("DROP TABLE menu_sessions")
        conn.commit()
    finally:
        conn.close()
    snapshot = tmp_path / "snap" / "workspace.db"
    meta = publish_standby.snapshot_workspace_db(live, snapshot)
    assert meta["schema_version"] == workspace_schema.SCHEMA_VERSION
    assert snapshot.is_file()


def test_snapshot_reads_committed_wal_rows(tmp_path, workspace_schema):
    live = tmp_path / "live" / "workspace.db"
    create_workspace_db(live, workspace_schema)
    writer = sqlite3.connect(str(live))
    try:
        writer.execute("PRAGMA journal_mode = WAL;")
        writer.execute("INSERT INTO scopes (namespace, key) VALUES ('server', 'wal-row')")
        writer.commit()
        assert Path(str(live) + "-wal").exists()
        snapshot = tmp_path / "bundle" / "Dronefly" / "workspace.db"
        meta = publish_standby.snapshot_workspace_db(live, snapshot)
    finally:
        writer.close()
    assert meta["schema_version"] == workspace_schema.SCHEMA_VERSION
    conn = sqlite3.connect(str(snapshot))
    try:
        rows = [row[0] for row in conn.execute("SELECT key FROM scopes")]
    finally:
        conn.close()
    assert "wal-row" in rows
    assert not Path(str(snapshot) + "-wal").exists()


def test_failed_publish_keeps_previous_bundle(scenario):
    bundle = scenario["bundle"]
    manifest_before = (bundle / "deployed.json").read_text()
    snapshot = bundle / "Dronefly" / "workspace.db"
    sha_before = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    # an empty database: no schema_meta row, so the snapshot cannot succeed
    scenario["primary_db"].unlink()
    sqlite3.connect(str(scenario["primary_db"])).close()
    assert publish_standby.main(["--no-publish"]) == 1
    assert (bundle / "deployed.json").read_text() == manifest_before
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == sha_before
    assert not (bundle / "Dronefly" / "workspace.db.new").exists()


def test_apply_clones_checkouts_and_replaces_dbs(scenario):
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    for name, info in scenario["origins"].items():
        path = scenario["standby"] / name
        assert (path / ".git").is_dir()
        assert git(path, "rev-parse", "HEAD") == info["head"]
        assert git(path, "branch", "--show-current") == "main"
    assert scenario["sync_calls"]  # checkouts changed, so uv sync ran
    dump = read_db(scenario["standby_db"])
    assert dump["schema_version"] == scenario["manifest"]["bots"]["Dronefly"]["schema_version"]
    assert dump["menu_sessions"] == 0
    assert ("red_import_done", "true") in dump["settings"]
    assert hashlib.sha256(scenario["standby_db"].read_bytes()).hexdigest() == (
        scenario["manifest"]["bots"]["Dronefly"]["sha256"]
    )


def test_apply_second_run_is_a_noop(scenario, capsys):
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    scenario["sync_calls"].clear()
    venv_python = scenario["standby"] / "dronefly-monorepo" / ".venv" / "bin" / "python"
    venv_python.parent.mkdir(parents=True)
    venv_python.write_text("#!/bin/sh\n")
    capsys.readouterr()
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    assert scenario["sync_calls"] == []
    assert "already applied" in capsys.readouterr().out


def test_apply_moves_a_behind_checkout_to_the_bundle(scenario, capsys):
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    path = scenario["standby"] / "dronefly"
    git(path, "reset", "--hard", scenario["origins"]["dronefly"]["behind"])
    capsys.readouterr()
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    assert git(path, "rev-parse", "HEAD") == scenario["origins"]["dronefly"]["head"]
    assert "dronefly (updated)" in capsys.readouterr().out


def test_apply_refuses_a_dirty_checkout(scenario, capsys):
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    scenario["standby_db"].unlink()  # would be replaced, if the run got that far
    (scenario["standby"] / "dronefly" / "scratch.txt").write_text("dirty")
    capsys.readouterr()
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 1
    assert "uncommitted changes" in capsys.readouterr().out
    assert not scenario["standby_db"].exists()


def test_apply_refuses_a_schema_mismatch(scenario, monkeypatch, capsys):
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 0
    scenario["standby_db"].unlink()
    monkeypatch.setattr(apply_standby, "code_schema_version", lambda monorepo: 6)
    capsys.readouterr()
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 1
    assert "refusing" in capsys.readouterr().out
    assert not scenario["standby_db"].exists()


def test_apply_refuses_an_incomplete_bundle(scenario, capsys):
    snapshot = scenario["bundle"] / "Dronefly" / "workspace.db"
    snapshot.write_bytes(snapshot.read_bytes() + b"\x00")
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 1
    assert "does not match" in capsys.readouterr().out
    assert not (scenario["standby"] / "dronefly").exists()


def test_apply_refuses_an_unpushed_commit(scenario, capsys):
    manifest = scenario["manifest"]
    manifest["repos"]["dronefly"]["head"] = "0" * 40
    (scenario["bundle"] / "deployed.json").write_text(json.dumps(manifest))
    assert apply_standby.main(["--bundle", str(scenario["bundle"])]) == 1
    assert "is not in origin" in capsys.readouterr().out
    assert not scenario["standby_db"].exists()


def test_apply_without_a_bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(apply_standby, "running_instances", lambda: [])
    assert apply_standby.main(["--bundle", str(tmp_path / "nope")]) == 1


def test_rsync_command_is_the_backup_channels(tmp_path):
    cmd = publish_standby.rsync_command(
        tmp_path / "standby-sync", "atutuwej.wrweo.ca:standby-sync/"
    )
    assert cmd[:5] == ["rsync", "-a", "--delete", "-e", "ssh -o BatchMode=yes"]
    assert cmd[5].endswith("/standby-sync/")
    assert cmd[6] == "atutuwej.wrweo.ca:standby-sync/"


def ok_run(calls: list[list[str]]):
    """A stand-in for subprocess.run that records the command and succeeds."""

    def run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr="", stdout="")

    return run


def make_taxa_db(path: Path, rows: int = 200) -> None:
    """A small stand-in for the built taxa.db: WAL mode, as the miner leaves it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("CREATE TABLE taxa (id INTEGER PRIMARY KEY, name TEXT)")
        conn.executemany(
            "INSERT INTO taxa (name) VALUES (?)", [(f"taxon {i}",) for i in range(rows)]
        )
        conn.commit()
    finally:
        conn.close()


def journal_mode(path: Path) -> str:
    conn = sqlite3.connect(str(path))
    try:
        return conn.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        conn.close()


def test_push_taxa_db_snapshot_is_self_contained(tmp_path):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    staging = tmp_path / "taxa.db.push"
    # A bot reading the live database while the snapshot runs cannot tear it.
    reader = sqlite3.connect(str(source))
    try:
        assert reader.execute("SELECT count(*) FROM taxa").fetchone()[0] == 200
        first = push_taxa_db.snapshot(source, staging)
    finally:
        reader.close()
    assert journal_mode(staging) == "delete"
    assert not staging.with_name(staging.name + "-wal").exists()
    # The same database snapshots to the same bytes, so comparing the snapshot's
    # sha256 with the standby's copy can say "in step" on an unchanged day.
    assert push_taxa_db.snapshot(source, tmp_path / "again.db") == first
    conn = sqlite3.connect(str(staging))
    try:
        assert conn.execute("SELECT count(*) FROM taxa").fetchone()[0] == 200
    finally:
        conn.close()


def test_push_taxa_db_skips_when_the_standby_is_in_step(tmp_path, monkeypatch, capsys):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    staging = tmp_path / "taxa.db.push"
    in_step = push_taxa_db.snapshot(source, staging)
    staging.unlink()
    monkeypatch.setenv("TAXA_DB", str(source))
    monkeypatch.setattr(push_taxa_db, "remote_sha256", lambda dest: in_step)
    calls: list[list[str]] = []
    monkeypatch.setattr(push_taxa_db.subprocess, "run", ok_run(calls))

    assert push_taxa_db.main([]) == 0
    assert "in step" in capsys.readouterr().out
    assert calls == []
    assert not staging.exists()


def test_push_taxa_db_pushes_a_rebuilt_database(tmp_path, monkeypatch, capsys):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    # The primary's inatcog instances each have a copy; the standby should end with them.
    for name in ("taxa-Dronefly.db", "taxa-SeedWasp.db"):
        (tmp_path / name).write_bytes(b"copy")
    monkeypatch.setenv("TAXA_DB", str(source))
    monkeypatch.setattr(push_taxa_db, "remote_sha256", lambda dest: "0" * 64)
    calls: list[list[str]] = []
    monkeypatch.setattr(push_taxa_db.subprocess, "run", ok_run(calls))

    assert push_taxa_db.main([]) == 0
    assert len(calls) == 3
    cmd = calls[0]
    assert cmd[:4] == ["rsync", "-a", "-e", "ssh -o BatchMode=yes"]
    assert cmd[4].endswith("taxa.db.push")
    assert cmd[5] == push_taxa_db.DEFAULT_DEST
    # The replaced copy's WAL sidecars go too: the snapshot is a DELETE-mode db.
    cleanup = calls[1]
    assert cleanup[0] == "ssh"
    assert cleanup[-1].endswith("taxa.db-wal .local/share/dronefly-miner/taxa.db-shm")
    # And the standby's per-instance copies are mirrored to the primary's set.
    refresh = calls[2]
    assert refresh[0] == "ssh"
    assert refresh[-1] == (
        "/home/redbot/dronefly-bots/bin/refresh_taxa_db_copies "
        "--copies taxa-Dronefly.db,taxa-SeedWasp.db"
    )
    assert "pushed" in capsys.readouterr().out
    assert not (tmp_path / "taxa.db.push").exists()


def test_push_taxa_db_without_copies_mirrors_an_empty_set(tmp_path, monkeypatch):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    monkeypatch.setenv("TAXA_DB", str(source))
    monkeypatch.setattr(push_taxa_db, "remote_sha256", lambda dest: "0" * 64)
    calls: list[list[str]] = []
    monkeypatch.setattr(push_taxa_db.subprocess, "run", ok_run(calls))

    assert push_taxa_db.main([]) == 0
    assert push_taxa_db.local_copies(source) == []
    # An empty --copies tells the standby no copy is expected (any it has is an extra).
    assert calls[2][-1].endswith("refresh_taxa_db_copies --copies ''")


def test_push_taxa_db_reports_a_failed_transfer(tmp_path, monkeypatch, capsys):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    monkeypatch.setenv("TAXA_DB", str(source))
    monkeypatch.setattr(push_taxa_db, "remote_sha256", lambda dest: None)
    monkeypatch.setattr(
        push_taxa_db.subprocess,
        "run",
        lambda cmd, **kwargs: SimpleNamespace(
            returncode=23, stderr="ssh: connect to host failed"
        ),
    )

    assert push_taxa_db.main([]) == 1
    out = capsys.readouterr().out
    assert "failed" in out and "ssh: connect to host failed" in out
    assert not (tmp_path / "taxa.db.push").exists()


def test_push_taxa_db_dry_run_changes_nothing(tmp_path, monkeypatch, capsys):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    monkeypatch.setenv("TAXA_DB", str(source))
    monkeypatch.setattr(push_taxa_db, "remote_sha256", lambda dest: None)
    calls: list[list[str]] = []
    monkeypatch.setattr(push_taxa_db.subprocess, "run", lambda cmd, **k: calls.append(cmd))

    assert push_taxa_db.main(["--dry-run"]) == 0
    assert calls == []
    assert not (tmp_path / "taxa.db.push").exists()
    assert "to push" in capsys.readouterr().out


def test_push_taxa_db_no_push_keeps_the_snapshot(tmp_path, monkeypatch, capsys):
    source = tmp_path / "taxa.db"
    make_taxa_db(source)
    monkeypatch.setenv("TAXA_DB", str(source))
    monkeypatch.setattr(push_taxa_db, "remote_sha256", lambda dest: None)
    monkeypatch.setattr(push_taxa_db.subprocess, "run", lambda cmd, **k: None)

    assert push_taxa_db.main(["--no-push"]) == 0
    assert (tmp_path / "taxa.db.push").exists()
    assert "nothing pushed" in capsys.readouterr().out


def test_push_taxa_db_without_a_database_is_a_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TAXA_DB", str(tmp_path / "missing.db"))

    assert push_taxa_db.main([]) == 1
    assert "no taxa.db" in capsys.readouterr().out


def make_instance_copy(directory: Path, name: str, content: str, age: float) -> Path:
    """A taxa-<Instance>.db beside the master, with an mtime `age` seconds off now."""
    copy = directory / name
    copy.write_bytes(content.encode())
    stamp = time.time() + age
    os.utime(copy, (stamp, stamp))
    return copy


def test_refresh_copies_only_when_the_master_is_newer(tmp_path, monkeypatch, capsys):
    master = tmp_path / "taxa.db"
    master.write_bytes(b"new build")
    stale = make_instance_copy(tmp_path, "taxa-Dronefly.db", "old build", age=-60)
    current = make_instance_copy(tmp_path, "taxa-SeedWasp.db", "same build", age=60)
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main([]) == 0
    out = capsys.readouterr().out
    assert "refreshed : taxa-Dronefly.db" in out
    assert "taxa-SeedWasp.db" not in out
    assert stale.read_bytes() == master.read_bytes()
    assert current.read_bytes() == b"same build"


def test_refresh_copies_is_byte_identical_and_prunes_sidecars(tmp_path, monkeypatch):
    master = tmp_path / "taxa.db"
    master.write_bytes(b"new build")
    copy = make_instance_copy(tmp_path, "taxa-dronefly.db", "old", age=-60)
    (tmp_path / "taxa-dronefly.db-wal").write_bytes(b"")
    (tmp_path / "taxa-dronefly.db-shm").write_bytes(b"0" * 32)
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main([]) == 0
    assert push_taxa_db.sha256(copy) == push_taxa_db.sha256(master)
    assert not (tmp_path / "taxa-dronefly.db-wal").exists()
    assert not (tmp_path / "taxa-dronefly.db-shm").exists()


def test_refresh_copies_noop_when_current(tmp_path, monkeypatch, capsys):
    master = tmp_path / "taxa.db"
    master.write_bytes(b"build")
    make_instance_copy(tmp_path, "taxa-Dronefly.db", "build", age=60)
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main([]) == 0
    assert "are up to date" in capsys.readouterr().out


def test_refresh_copies_force_and_dry_run(tmp_path, monkeypatch, capsys):
    master = tmp_path / "taxa.db"
    master.write_bytes(b"new build")
    copy = make_instance_copy(tmp_path, "taxa-Dronefly.db", "old build", age=60)
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main(["--force", "--dry-run"]) == 0
    assert "to refresh: taxa-Dronefly.db" in capsys.readouterr().out
    assert copy.read_bytes() == b"old build"  # dry run wrote nothing

    assert refresh_taxa_db_copies.main(["--force"]) == 0
    assert copy.read_bytes() == b"new build"


def test_refresh_copies_ignores_the_master_and_staging(tmp_path, monkeypatch):
    (tmp_path / "taxa.db").write_bytes(b"build")
    staging = tmp_path / "taxa-Dronefly.db.tmp"
    staging.write_bytes(b"half")
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main([]) == 0
    assert staging.read_bytes() == b"half"


def test_refresh_copies_without_a_master_is_a_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main([]) == 1
    assert "no master database" in capsys.readouterr().out


def test_refresh_copies_creates_missing_named_copies(tmp_path, monkeypatch, capsys):
    master = tmp_path / "taxa.db"
    master.write_bytes(b"new build")
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    args = ["--copies", "taxa-Dronefly.db,taxa-SeedWasp.db"]
    assert refresh_taxa_db_copies.main(args) == 0
    out = capsys.readouterr().out
    assert "created   : taxa-Dronefly.db" in out
    assert "created   : taxa-SeedWasp.db" in out
    assert (tmp_path / "taxa-Dronefly.db").read_bytes() == b"new build"
    assert (tmp_path / "taxa-SeedWasp.db").read_bytes() == b"new build"


def test_refresh_copies_fails_on_a_copy_it_was_not_given(tmp_path, monkeypatch, capsys):
    (tmp_path / "taxa.db").write_bytes(b"new build")
    make_instance_copy(tmp_path, "taxa-Polistes.db", "old", age=-60)
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main(["--copies", "taxa-Dronefly.db"]) == 1
    out = capsys.readouterr().out
    assert "extra     : taxa-Polistes.db" in out
    assert (tmp_path / "taxa-Dronefly.db").exists()  # the named copy is still created
    assert (tmp_path / "taxa-Polistes.db").read_bytes() == b"old"  # and nothing deleted


def test_refresh_copies_empty_list_means_none_expected(tmp_path, monkeypatch, capsys):
    (tmp_path / "taxa.db").write_bytes(b"new build")
    make_instance_copy(tmp_path, "taxa-Dronefly.db", "new build", age=60)
    monkeypatch.setenv("TAXA_DIR", str(tmp_path))

    assert refresh_taxa_db_copies.main(["--copies", ""]) == 1
    assert "extra     : taxa-Dronefly.db" in capsys.readouterr().out


def test_standby_scripts_know_the_same_checkouts():
    # The bundle manifest lists every checkout publish_standby publishes, and the
    # audit must accept exactly the same set of names.
    assert set(check_standby.REPOS) == set(publish_standby.REPOS) == set(apply_standby.REPOS)


def test_check_standby_reads_the_bundle_manifest(monkeypatch):
    fresh = {
        "publish_id": "20261230T120000Z",
        "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "host": "bgpc",
        "repos": {"dronefly": {"branch": "main", "head": "a" * 40, "origin": "o"}},
        "bots": {},
    }
    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: json.dumps(fresh)
    assert check_standby.audit_bundle(audit) == fresh
    assert [r.status for r in audit.results] == [check_standby.PASS]

    stale = dict(fresh, published_at="2026-01-01T00:00:00Z")
    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: json.dumps(stale)
    assert check_standby.audit_bundle(audit) is not None
    assert [r.status for r in audit.results] == [check_standby.FAIL]

    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: None
    assert check_standby.audit_bundle(audit) is None
    assert [r.status for r in audit.results] == [check_standby.FAIL]


def test_check_standby_matches_compares_with_the_manifest():
    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: "main"
    audit.matches("repos", "x branch", "git branch", "main")
    assert audit.results[-1].status == check_standby.PASS
    audit.matches("repos", "y branch", "git branch", "other", hint=check_standby.PUBLISH_HINT)
    assert audit.results[-1].status == check_standby.FAIL
    assert "last published refs" in audit.results[-1].detail


MINER_TIMER_CMD = "systemctl is-enabled dronefly-miner.timer || true"
MINER_TIMER_STANDBY_CMD = "systemctl is-enabled dronefly-miner.timer 2>/dev/null || true"
PUSH_TIMER_CMD = "systemctl is-enabled taxa-push.timer || true"
AUDIT_TIMER_CMD = "systemctl is-enabled check-standby.timer || true"
BACKUP_TIMER_CMD = "systemctl is-enabled backup-redbot.timer || true"
TAXA_DB_CMD = f"stat -c '%Y' {check_standby.TAXA_DB} 2>/dev/null"
TAXA_SHA_CMD = (
    f"sha256sum {check_standby.TAXA_DB} 2>/dev/null | cut -d' ' -f1 | cut -c1-12"
)
STALE_COPIES_CMD = check_standby.STALE_COPIES_CMD
MISSING_COPIES_CMD = check_standby.MISSING_COPIES_CMD
COPY_NAMES_CMD = check_standby.COPY_NAMES_CMD


def test_check_standby_audits_the_scheduled_jobs():
    # The miner refresh, the push, the standby audit and the backup are timers; the
    # standby stores taxa.db without building it, both hosts must hold the same fresh
    # file, the primary must have a copy per inatcog instance, both hosts must have the
    # same set of copies, and every copy must match its host's master.
    now = int(time.time())
    sha = "0123456789ab"
    copies = "taxa-Dronefly.db taxa-SeedWasp.db "
    answers = {
        (False, MINER_TIMER_CMD): "enabled",
        (True, MINER_TIMER_STANDBY_CMD): "disabled",
        (False, PUSH_TIMER_CMD): "enabled",
        (False, AUDIT_TIMER_CMD): "enabled",
        (False, BACKUP_TIMER_CMD): "enabled",
        (False, TAXA_DB_CMD): str(now - 3 * 86400),
        (True, TAXA_DB_CMD): str(now - 3 * 86400),
        (False, TAXA_SHA_CMD): sha,
        (True, TAXA_SHA_CMD): sha,
        (False, STALE_COPIES_CMD): "",
        (True, STALE_COPIES_CMD): "",
        (False, MISSING_COPIES_CMD): "",
        (False, COPY_NAMES_CMD): copies,
        (True, COPY_NAMES_CMD): copies,
    }
    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: answers.get((remote, cmd))
    check_standby.audit_jobs(audit)
    assert [r.status for r in audit.results] == [check_standby.PASS] * 12
    assert {r.name for r in audit.results} == {
        "dronefly-miner.timer (primary)",
        "taxa-push.timer (primary)",
        "dronefly-miner.timer (standby)",
        "check-standby.timer (primary)",
        "backup-redbot.timer (primary)",
        "taxa.db age (primary)",
        "taxa.db age (standby)",
        "taxa.db sha256",
        "taxa.db copies match the master (primary)",
        "taxa.db copies match the master (standby)",
        "inatcog instance copies (primary)",
        "taxa.db copy names",
    }


def test_check_standby_jobs_fail_on_missing_timers_and_stale_db():
    now = int(time.time())
    stale = str(now - (check_standby.MAX_TAXA_DB_AGE_DAYS + 1) * 86400)
    answers = {
        (False, MINER_TIMER_CMD): "disabled",
        (True, MINER_TIMER_STANDBY_CMD): "enabled",  # the standby must not build it
        (False, PUSH_TIMER_CMD): "disabled",
        (False, AUDIT_TIMER_CMD): "disabled",
        (False, BACKUP_TIMER_CMD): "disabled",
        (False, TAXA_DB_CMD): stale,
        (True, TAXA_DB_CMD): None,
        (False, TAXA_SHA_CMD): "aaaaaaaaaaaa",
        (True, TAXA_SHA_CMD): None,  # no copy at all
        (False, STALE_COPIES_CMD): "taxa-Dronefly.db",
        (True, STALE_COPIES_CMD): "taxa-Dronefly.db",
        (False, MISSING_COPIES_CMD): "taxa-SeedWasp.db",
        (False, COPY_NAMES_CMD): "taxa-Dronefly.db taxa-SeedWasp.db ",
        (True, COPY_NAMES_CMD): "taxa-Dronefly.db ",
    }
    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: answers.get((remote, cmd))
    check_standby.audit_jobs(audit)
    assert {r.name: r.status for r in audit.results} == {
        "dronefly-miner.timer (primary)": check_standby.FAIL,
        "taxa-push.timer (primary)": check_standby.FAIL,
        "dronefly-miner.timer (standby)": check_standby.FAIL,
        "check-standby.timer (primary)": check_standby.FAIL,
        "backup-redbot.timer (primary)": check_standby.FAIL,
        "taxa.db age (primary)": check_standby.FAIL,
        "taxa.db age (standby)": check_standby.FAIL,
        "taxa.db sha256": check_standby.FAIL,
        "taxa.db copies match the master (primary)": check_standby.FAIL,
        "taxa.db copies match the master (standby)": check_standby.FAIL,
        "inatcog instance copies (primary)": check_standby.FAIL,
        "taxa.db copy names": check_standby.FAIL,
    }


def test_check_standby_jobs_fails_when_the_standby_copy_is_behind():
    now = int(time.time())
    answers = {
        (False, MINER_TIMER_CMD): "enabled",
        (True, MINER_TIMER_STANDBY_CMD): "disabled",
        (False, PUSH_TIMER_CMD): "enabled",
        (False, AUDIT_TIMER_CMD): "enabled",
        (False, BACKUP_TIMER_CMD): "enabled",
        (False, TAXA_DB_CMD): str(now - 86400),
        (True, TAXA_DB_CMD): str(now - 86400),
        (False, TAXA_SHA_CMD): "aaaaaaaaaaaa",
        (True, TAXA_SHA_CMD): "bbbbbbbbbbbb",
        (False, STALE_COPIES_CMD): "",
        (True, STALE_COPIES_CMD): "taxa-Dronefly.db",
        (False, MISSING_COPIES_CMD): "",
        (False, COPY_NAMES_CMD): "taxa-Dronefly.db ",
        (True, COPY_NAMES_CMD): "taxa-Dronefly.db ",
    }
    audit = check_standby.Audit("synrg@standby")
    audit.sh = lambda cmd, remote=False, timeout=30: answers.get((remote, cmd))
    check_standby.audit_jobs(audit)
    behind = {r.name: r for r in audit.results}["taxa.db sha256"]
    assert behind.status == check_standby.FAIL
    assert "primary aaaaaaaaaaaa != standby bbbbbbbbbbbb" in behind.detail


def test_check_intents_clean_logs(tmp_path, capsys):
    (tmp_path / "latest.log").write_text("[x] [INFO] red: started\n")
    assert check_intents.main(["--logs-dir", str(tmp_path)]) == 0
    assert "no missing optional privileged intent" in capsys.readouterr().out


def test_check_intents_reports_the_warning(tmp_path, capsys):
    warning = (
        "[2027-01-02 02:00:00] [WARNING] red.dronefly.inatcog.intents: The bot's "
        "Guild Members privileged intent is not enabled, so these features are "
        "unavailable: lists.\n"
    )
    (tmp_path / "latest.log").write_text("[x] [INFO] red: started\n" + warning)
    assert check_intents.main(["--logs-dir", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "1 privileged-intent warning(s)" in out
    assert "Guild Members privileged intent is not enabled" in out


def test_check_intents_without_logs_is_a_failure(tmp_path, capsys):
    assert check_intents.main(["--logs-dir", str(tmp_path)]) == 2
    assert "no logs for Apis" in capsys.readouterr().out


def test_check_intents_reads_the_per_instance_layout(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(check_intents, "DEFAULT_LOGS_DIR", tmp_path)
    logs = tmp_path / "Apis" / "core" / "logs"
    logs.mkdir(parents=True)
    (logs / "previous.log").write_text("... privileged intent is not enabled ...\n")
    assert check_intents.main([]) == 1
    assert "Apis: previous.log" in capsys.readouterr().out


def test_check_intents_can_read_the_journal(monkeypatch, capsys):
    class Done:
        returncode = 0
        stdout = "Jan 02 02:00:00 host redbot[1]: x privileged intent is not enabled\n"

    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return Done()

    monkeypatch.setattr(check_intents.subprocess, "run", fake_run)
    assert (
        check_intents.main(["--journal-unit", "red@Dronefly", "--since", "-7 days"]) == 1
    )
    assert calls[0][:3] == ["journalctl", "-u", "red@Dronefly"]
    assert "-7 days" in calls[0]
    assert "journal red@Dronefly" in capsys.readouterr().out
