# Hosts: primary, standby, and what a failover actually takes

Status: verified 2026-12-23 against both hosts with `dronefly-bots/bin/check_standby`
(which reproduces every claim here, read-only, in about a minute), re-verified after the
0.7 cutover on 2026-12-27 (49 checks, 0 failed), after the 0.7.1.dev1 promotion on
2027-01-02 (53 checks, 0 failed), and again later that day after the standby's failed
rebuild and the changes it brought: **65 checks, 0 failed** (run as `redbot` on the
primary). The sections below keep the history of each day (the 12-23 state, the standby
pass, the cutover, the promotion, the failed standby rebuild) - see *Scheduled host jobs*
for the current state.

The bots are pull-based (Discord gateway), so there is no DNS or load balancer to
flip: a failover means restoring data and starting services somewhere else. The
standby is a *cold* one - it receives tarballs and nothing else - which is why it
drifts without anyone noticing.

| (as of 2026-12-23; see *After the cutover* for the current state) | primary | standby |
|---|---|---|
| host | `bgpc` (Halifax) | `atutuwej.wrweo.ca` |
| role | runs Dronefly, Dumbo, Polistes, SeedWasp | receives `redbot-setup backup` tarballs |
| OS | Debian 13 trixie | Debian 13 trixie, 218 GiB free |
| code | `/home/redbot/dronefly-monorepo` + 7 sibling checkouts (see below) | **legacy single repo** `/home/redbot/dronefly-devel` |
| python | pyenv 3.11.10 -> `dronefly-monorepo/.venv` (uv) | `dronefly-devel/.venv` (3.11.4) **and** pyenv `red-3.5` (3.11.10) |
| Red | 3.5.26 (PyPI), aiohttp 3.9.5, filelock 4.3.2 | 3.5.24 in *both* envs, aiohttp 3.9.5, filelock 3.32.7 |
| dronefly | 0.6.dev4 editable | 0.5.3 / 0.2.3 / 0.2.0 from PyPI |
| service | `red@.service` enabled; `uv run --directory .../dronefly-monorepo python -O -m redbot %I` | `red@.service` **disabled**; ExecStart -> pyenv `red-3.5/bin/python`; plus a stale 2022 *user* unit on `python3.9` |
| instances running | all four | none |
| instance data | `~/.local/share/<Bot>` (Red JSON) | same paths, restored 2026-05-11 |
| backups | `~/backups/redbot` -> `hope.edennet` (port 2202) + `atutuwej`, 04:00 daily | 3,272 tarballs mirrored in |

Primary checkouts and what they are actually on (2026-12-23; **superseded by the 2026-12-27
cutover** - production is now at the tag, `dronefly` at `4943764`, with `dronefly` and
`dronefly-core` on their branches; `check_standby`: 40 passed, 9 failed):

| repo | branch | HEAD |
|---|---|---|
| `dronefly-monorepo` | `main` | `c313490` |
| `dronefly` | `red-3.5.26` | `fb07d0f` |
| `dronefly-core` | `feature/core-writable-workspace` | `fd9cbe5` |
| `dronefly-discord` | `main` | `caa8b62` |
| `dronefly-cli` | `main` | `75b9dd9` |
| `dronefly-miner` | `main` | `023f763` |
| `Red-DiscordBot` | `3.5.8-fixes` | `8e118733` (2024-04-01) |
| `dronefly-bots` | `main` | `be714fb` |

Note the mix: production is *not* on the fork yet (the venv resolves Red from PyPI
3.5.26 while the checkout sits on a 2024 branch), and `dronefly-core` is on a feature
branch. The standby has to mirror what production runs, not an idealised branch.

## After the cutover (2026-12-27)

**Production moved to the 0.7 set on 2026-12-27, and the standby matches it check for check**
(`check_standby --quiet`: **49 passed, 0 failed**). Both hosts run the same refs:

| repo | branch | HEAD |
|---|---|---|
| `dronefly-monorepo` | `main` | `99a456d` |
| `dronefly` | `main` | `4943764` |
| `dronefly-core` | `main` | `9452449` |
| `dronefly-discord` | `main` | `929a9c2` |
| `dronefly-cli` | `main` | `db9324c` |
| `dronefly-miner` | `main` | `c830976` |
| `Red-DiscordBot` | `dronefly/3.5` | `ed393aea` |
| `dronefly-bots` | `main` | `0ed473c` |

- Venv: pyenv `3.11.10`, `Red-DiscordBot 3.5.26` (the fork), `aiohttp 3.14.5`, `filelock
  4.5.1`, `dronefly-core/-discord/-miner 0.7.0.dev1` on both hosts.
- `red@.service` is the same unit on both (ExecStart through `uv run --directory ...`), the
  four instance units (`red@Dronefly|Dumbo|Polistes|SeedWasp.service`) are enabled on the
  standby and not started; `red.env` on the standby carries the primary's `RED_ARGS_*` lines.
  The legacy pyenv `red-3.5`, the 2022 user unit and the `python3.9` shims are gone.
- Instance data: **Dronefly and SeedWasp have their schema-5 `workspace.db`** (imported from
  Red JSON at restart; the `red_import_done` cookie is set); Dumbo and Polistes do not load
  inatcog, so they have none - they were restarted last, all their cogs load on the fork,
  and their cogs were updated to the 2026-12-27 repo commits.
- Backups: the first 0.7 set (`2026-12-27T13-43Z`) is published to both mirrors and its
  Dronefly DB passes `pragma integrity_check`; the pre-copy `PRAGMA wal_checkpoint(TRUNCATE)`
  leaves a 0-byte `-wal` in the tarball (the `-shm`/zero-length `-wal` ride along because the
  bot keeps them open) - see `docs/history/cutover-0.7.md` §7 step 9.
- Origins: every checkout on both hosts resolves `origin` to `dronefly-garden` (the old
  `synrg/...` URLs redirect but are not canonical); `check_standby` compares the origins
  between the hosts, so both were updated together (2026-12-28).

The order that got there, for the record: `cogs.toml` on Apis first (18 passed, 2 accepted
soft failures, 2 skipped), then §6 aligned this standby at the `v0.7.0.dev1` tag, then §7
moved production. The day's intermediate audit counts were 11/28 -> 28/21 -> 40/9 -> 46/3 ->
48/1 -> 49/0. One regression was found and fixed on the way (workspace place/project aliases
resolved only by autocomplete; `dronefly 4943764`, deployed the same day) - the details are
in `docs/history/cutover-0.7.md`.

## After the 0.7.1.dev1 promotion (2027-01-02)

**Production moved to `0.7.1.dev1` on 2027-01-02 - reaction controls are gone, posted
menus persist across restarts - and the standby tracks it check for check**
(`bin/check_standby --remote redbot@atutuwej.wrweo.ca` from the primary:
**53 passed, 0 failed, 53 checks**). Both hosts run the same `main` heads:

| repo | branch | HEAD |
|---|---|---|
| `dronefly-monorepo` | `main` | `3a79bf2` |
| `dronefly` | `main` | `153c4fe` |
| `dronefly-core` | `main` | `5c351be` |
| `dronefly-discord` | `main` | `4a6d07a` |
| `dronefly-cli` | `main` | `9bb02d4` |
| `dronefly-miner` | `main` | `98fddf1` |
| `dronefly-doc` | `main` | `2b9fba4` |
| `Red-DiscordBot` | `dronefly/3.5` | `c396ac1b` |
| `dronefly-bots` | `main` | `edd132d` |

- Venv on both hosts: `dronefly-core`/`-discord`/`-miner 0.7.1.dev1` (the published set,
  tags `v0.7.1.dev1`), `Red-DiscordBot 3.5.26` (the fork), `aiohttp 3.14.5`,
  `filelock 4.5.1`. Dronefly and SeedWasp load `inatcog`; Dumbo and Polistes do not.
- Verified before the bots moved: `smoke.toml` from the `redbot` account on the primary
  (its report is on the primary under `dronefly-bots/reports/`, which is gitignored),
  plus selective steps from `menus.toml` and `config-layer.toml`. The full `menus.toml`
  walk (including the new `persistence.inactive` step), the full `config-layer.toml`
  walk and the `failover.toml` drill were **not** run for this promotion and stay open.
- What users see: reaction buttons are gone (views and selects instead); posted
  TaxonMenu/CountMenu messages survive a restart; unpersisted menus (owner-only lists,
  search results) answer a late press with an ephemeral "no longer active" notice
  instead of the client reporting that the bot did not respond.

## What a failover would have taken before §6 (2026-12-23)

`check_standby` on 2026-12-23: **11 passed, 28 failed** (39 checks), after the backup
repair described below. The instance data directories, `taxa.db`, free space, the tarball
mirror (current as of 2026-12-23) and the unit file's presence are in place. Missing:

1. **Every repo.** The standby has no `dronefly-monorepo` and none of its siblings, so
   there is no code to run - only the legacy `dronefly-devel` checkout (0.5.3 era).
2. **The environment.** No `dronefly-monorepo/.venv`; the two environments that do
   exist are on Red 3.5.24 with the 0.5.x/0.2.x cog libraries.
3. **A working unit.** `red@.service` is disabled, and its ExecStart points at the
   pyenv environment instead of `uv run --directory .../dronefly-monorepo`. The stale
   user unit (2022, `python3.9`) and `~/.config/systemd/user/red.env` should be removed
   so they cannot shadow the real one.
4. **Secrets.** `/etc/systemd/system/red.env` is the token/credential file the unit
   reads. Confirm it is present and current on the standby (it is root-owned and
   readable only by root, so this check needs `sudo`).

**After the standby pass (2026-12-27)** all four were closed: the eight checkouts at the
`v0.7.0.dev1` tag (with `Red-DiscordBot` on `dronefly/3.5` and `dronefly-bots` on `main`),
the venv on the 0.7 dependency set with pyenv's `3.11.10`, the primary's unit (`ExecStart`
through `uv run --directory`), the four `red@<Bot>.service` instances enabled (not started),
and `red.env` carrying the primary's `RED_ARGS_*` lines. The audit at that point was 28
passed / 21 failed, all of it the §7 delta, and after §7 moved production and the standby
was updated to `main` the same day the audit reads **49 passed / 0 failed** (see *After the
cutover* above). The standby is a valid failover target - and a cold one still: services
enabled, never started.

## The backup path bug (2026-12-21 .. 2026-12-23) - repaired

Found while auditing the standby's tarball age. `bin/backup_redbot` passed a *relative*
destination to `redbot-setup`, but `uv run --directory <dir>` changes directory to the
monorepo first. So since the monorepo-based script was installed on 2026-12-20:

- tarballs were written to `/home/redbot/dronefly-monorepo/backups/redbot`
  (4 bots x 2026-12-20..23 = 16 files, ~16 MiB and growing);
- the following `rsync` ran with cwd `$HOME` and re-published
  `/home/redbot/backups/redbot`, which had been frozen at 2026-12-20 ever since;
- both mirrors therefore held 2026-12-20 data, and cron exited 0 the whole time.

**Repaired 2026-12-23**, as `redbot` on `bgpc`: the 16 misfiled tarballs were adopted into
`~/backups/redbot`, the monorepo `backups/` directory removed, the fixed script installed
over `~/bin/backup_redbot` (sha256 `39e4500…`), and a run published a coherent set - 3,292
tarballs on the primary and the same count on the standby, newest per bot
`2026-12-23T13-38`. `check_standby` went from 7 to 11 passing checks; its four backup checks
are the ones that flipped.

The script now refuses to publish a stale mirror: if no tarball is newer than an hour it
skips both rsyncs and exits non-zero. Exit codes alone did not catch this incident - every
step succeeded while rsync mirrored old data - so the freshness assertion is the guard that
would have.

`check_standby` should pass for repos, env, service and data before a failover can be trusted;
the ordering that gets it there - and the merge and cutover that follow - is
`docs/history/cutover-0.7.md`.

**Follow-up, done 2026-12-23.** `~/dronefly-bots` on `bgpc` still held the *buggy* script
(it had been stale at `be714fb` since before the uv-launch change), so copying from that
checkout would have silently reverted the fix. `dronefly-bots` was pushed, the checkout
fast-forwarded to `43e00e7`, and `~/bin/backup_redbot` + `~/bin/restore_redbot` are now
symlinks into `~/dronefly-bots/bin/`, matching the existing `~/bin/dronefly-miner.sh`. The
old file is kept as `~/bin/backup_redbot.pre-symlink` for a rollback.

That makes `git pull` in the checkout the *only* deployment step for these scripts - which
is the property that was missing when the installed copy drifted ahead of the repo. Keep it
that way: do not copy scripts into `~/bin` by hand again.


## Making the standby ready (the manual steps, in order)

Run as `redbot` on `atutuwej`, from the same refs the primary is on. This is the
"align it once" pass; the section after it is how to keep it aligned.

Steps 1-2 are automated by `setup.sh sync` (in the `dronefly` checkout, 2026-12-27). On
the standby, from a clone of `dronefly`:

```
./setup.sh sync --from redbot@bgpc --python 3.11.10
```

It reads each checkout's branch and HEAD on the primary over ssh, clones or resets the
local checkout to match (so a commit that exists only on the primary has to be pushed
first), then runs `uv sync --locked`. It touches no units, `red.env`, instance data or the
miner database, so steps 3-6 stay manual.

1. **Clone the monorepo and its siblings** into `/home/redbot`, on the *same branches
   and commits* as the primary (`git clone` then `git checkout <sha>`), plus
   `dronefly-bots`. At minimum: `dronefly-monorepo`, `dronefly`, `dronefly-core`,
   `dronefly-discord`, `dronefly-cli`, `dronefly-miner`, `Red-DiscordBot`,
   `dronefly-bots`. When production moves to the fork, this must include the fork
   checkout on `dronefly/3.5`, because the bot's pyproject resolves Red from it by path.
2. **Materialise the environment**: `uv sync --locked` in `dronefly-monorepo`. The
   pyenv 3.11.10 interpreter is already present; `.python-version` in the monorepo pins
   what uv will look for.

   Checked 2026-12-27, two things to know before running this as `redbot`:
   - **`uv` is not installed on the standby.** `~redbot/.local/bin` has no `uv`, so the
     standalone installer has to be run there first (the primary's is at
     `/home/redbot/.local/bin/uv`).
   - **The venv's Python must be pyenv's 3.11.10**, not whatever 3.11 uv would download:
     `check_standby` compares the venv's `sys.version_info` with the primary's, which is
     `3.11.10` from pyenv, and a uv-managed 3.11.x would report the mismatch. Run it in
     `redbot`'s pyenv shell (`pyenv init` is in `~redbot/.bashrc`) so uv finds that
     interpreter, and confirm with `dronefly-monorepo/.venv/bin/python -V`.
3. **Install the unit** so the standby's service is the primary's service: copy
   `/etc/systemd/system/red@.service` (ExecStart must be
   `uv run --directory /home/redbot/dronefly-monorepo ...`), copy
   `/etc/systemd/system/red.env`, then `systemctl daemon-reload` and
   `systemctl enable red@Dronefly.service red@Dumbo.service red@Polistes.service
   red@SeedWasp.service` (enable only - do not start). Enabling the bare template
   `red@.service` enables no instance: the primary enables each instance, which is why
   `systemctl is-enabled red@.service` reports `indirect` there. Do **not** install
   `dronefly-miner.timer` here: the standby stores `taxa.db`, it does not build it
   (`Scheduled host jobs` below). `atutuwej` is an 80 GB / 4 GB RAM / 2 vCPU VPS, below a
   build's spec, and its CPU cannot run Polars at all - `dronefly-miner build` now fails
   before downloading anything there. The primary pushes the built database instead.
4. **Retire the old paths**: disable/mask the user-level unit in
   `~/.config/systemd/user/`, remove `python3.9` from `~/.local/bin` if nothing uses
   it, and drop the `red-3.5` pyenv environment once nothing references it. Leaving
   three competing interpreters on the box is how the wrong one gets started in a panic.
5. **Restore practice data**: run `bin/restore_redbot` (or untar the newest tarball per
   bot into `~/.local/share/<bot>`) so the instance dirs exist with current schema and
   `instance.json`, then confirm `bin/check_standby` reports no repo/env/service/data
   failures.
6. **The miner DB** arrives from the primary: `taxa-push.timer` there (01:00
   `dronefly-miner.timer`, 02:00 push) runs `bin/push_taxa_db`, which mirrors
   `~/.local/share/dronefly-miner/taxa.db` byte-for-byte (~800 MB, after folding any
   non-empty `-wal` into it) and rsyncs it here, replacing the file atomically and only
   when the sha256 differs - the two hosts' masters must hash the same, because the audit
   compares them and the per-instance copies are byte copies of the master on both hosts.
   The push then runs `bin/refresh_taxa_db_copies` here with the primary's copy names
   (`--copies`),
   which refreshes each `taxa-<Instance>.db` from the pushed master, creates any copy the
   standby is missing, and fails on a copy the primary does not have - the copies have to
   move too, because `inatcog` opens an instance's own copy when one exists and reloads
   it on an mtime change (that is the seamless cutover), so a stale copy would win over a
   fresh master. Only the instances that load `inatcog` have a copy: on production,
   Dronefly and SeedWasp (Dumbo and Polistes never read `taxa.db`). Nothing else in that
   directory is needed at runtime: the archives, the extracted taxonomy CSVs and
   `taxon_aggregates.parquet` are build-time inputs, and the search rows in `taxa.db`
   already carry what the parquet feeds it. Any `-wal`/`-shm` sidecars left beside the
   replaced master are removed. Do not run `dronefly-miner` on this host: `atutuwej` is
   an 80 GB / 4 GB RAM / 2 vCPU VPS - below a build's spec (~30 GiB of disk while
   downloading) - and its CPU lacks the AVX/AVX2 features Polars needs, so a build dies
   with SIGILL after the ~31 GB download (the miner's pre-flight check now fails fast
   instead). `bin/check_standby` fails when `taxa.db` is missing or more than 35 days
   old, when the standby's master differs from the primary's, when the primary lacks a
   copy for an `inatcog` instance or the two hosts' copy names differ, when any copy
   differs from its host's master, or when `dronefly-miner.timer` is enabled here.
7. **Rehearse**: stop one bot on the primary, start it on the standby, check a command,
   then reverse. A standby that has never run a bot is a plan, not a capability.

## Keeping it ready instead of assuming

- **`bin/check_standby`** (this repo) compares the standby with the last published bundle
  and with the host you run it from: repo origins/branches/HEADs against the bundle's
  manifest, venv Python and the six packages production resolves, the unit's enabled
  state and ExecStart, instance dirs, newest tarball age, free space. It exits non-zero,
  so it can gate a release or run from cron. Run it weekly, after any deployment that
  changes refs, and as pre-flight in the release pass.
- **The standby refresh is the sync bundle, on timers**: `bin/publish_standby` on the
  primary and `bin/apply_standby` on the standby, each a redbot user timer every 10
  minutes (*The standby sync bundle* below). The `setup.sh sync --from redbot@bgpc` pull
  (above) stays for the day the WireGuard overlay (`team-operations.md`) makes
  standby -> primary reachable. Without the timers running, "ready" decays the moment
  production is redeployed.
- **Every scheduled host job is a systemd timer** (*Scheduled host jobs* below):
  `dronefly-miner.timer` refreshes `taxa.db` daily on the primary, `taxa-push.timer`
  pushes it to the standby there (the standby does not build it), `check-standby.timer`
  runs `bin/check_standby` weekly on the primary, `backup-redbot.timer` runs the 04:00
  backup there, and `check-intents.timer` (dev host, user unit) checks the Apis log. No
  hand-maintained crontab entries are left on the bot hosts. A failing timer fails its
  unit and writes to the journal (`systemctl --failed`, `journalctl -u dronefly-miner`,
  `journalctl -u check-standby`, `journalctl -u backup-redbot`).
- **The failover runbook** is `dronefly-bots/checklists/failover.toml`, walked with
  `bin/run_checklist`. Its pre-flight runs `check_standby`, so the runbook starts by
  proving the target is worth failing over to. The scenario matrix for run-throughs and
  team training - every failover case, how to stage it, what the automation must do in
  it - is `docs/failover-drills.md`.

## The standby sync bundle: publish on the primary, apply on the standby (2026-12-30)

The network is one way: `bgpc` is LAN-only, `atutuwej` is public, and the direction that
works is the primary's (the one `backup_redbot`'s rsync and `check_standby`'s ssh already
use). The refresh is built to that direction and split in two - no link from the standby
to the primary exists, or is needed:

- **Publish** - `bin/publish_standby`, run by the redbot user timer `standby-publish.timer`
  on the primary every 10 minutes. It writes `~/standby-sync/`: `deployed.json` (the
  manifest: `publish_id`, per repo branch/HEAD/origin, per bot schema version and snapshot
  sha256) and `<Bot>/workspace.db` - a sqlite-backup copy of the live DB, `menu_sessions`
  emptied when the table exists (production's schema-5 DB predates it), journal reset so
  it is one file. One `rsync -a --delete` to `atutuwej` over the same ssh invocation as
  the daily backups. A failed snapshot publishes nothing, leaving the previous bundle
  whole.
- **Apply** - `bin/apply_standby`, run by the redbot user timer `standby-apply.timer` on
  the standby every 10 minutes, two after the publish tick. It reads the manifest
  locally, checks out each repo at its HEAD from origin, `uv sync --locked` when a
  checkout changed, and replaces each bot's `workspace.db` atomically (old `-wal`/`-shm`
  removed). It refuses, changing nothing further, while a Red instance runs on the host,
  on a dirty checkout, on an unpushed commit, on a snapshot whose sha256 does not match
  the manifest, and on a schema mismatch with the code it just checked out. It reconciles
  rather than replays: a run the standby already matches changes nothing (`aligned`). The
  last bundle is replayable after the primary is gone.
- **`bin/check_standby`** reads the same manifest: its `bundle` group fails when the
  manifest is missing or older than 2 hours, and its repo checks compare the standby's
  origin/branch/HEAD with the manifest, not a live read of the primary. So a checkout
  moved by hand on both hosts (a `git pull` in `~/dronefly-bots`, say) shows as
  `standby ... != bundle ...` until the next publish tick records the new refs (within 10
  minutes, plus the 2-minute apply); the failure detail says as much.

Install (once, as the operator; the units live in `dronefly-bots/systemd/` and are
symlinked into redbot's user unit directory, as the scripts are into `~/bin`). Note
`redbot` is uid 1002 on `bgpc` but **uid 1000 on `atutuwej`**, and the user manager
starts with a login session - `loginctl enable-linger` alone does not start it (the
standby had no manager before this, and a `sudo -u redbot` shell under `synrg` does
not open a session either):

    # on bgpc (redbot lingers already; /run/user/1002 is its runtime dir)
    sudo -u redbot ln -sfn /home/redbot/dronefly-bots/bin/publish_standby /home/redbot/bin/publish_standby
    sudo -u redbot ln -sfn /home/redbot/dronefly-bots/systemd/standby-publish.service /home/redbot/.config/systemd/user/
    sudo -u redbot ln -sfn /home/redbot/dronefly-bots/systemd/standby-publish.timer /home/redbot/.config/systemd/user/
    sudo -u redbot XDG_RUNTIME_DIR=/run/user/1002 systemctl --user daemon-reload
    sudo -u redbot XDG_RUNTIME_DIR=/run/user/1002 systemctl --user enable --now standby-publish.timer

    # on atutuwej
    sudo loginctl enable-linger redbot
    sudo -u redbot ln -sfn /home/redbot/dronefly-bots/bin/apply_standby /home/redbot/bin/apply_standby
    sudo -u redbot ln -sfn /home/redbot/dronefly-bots/systemd/standby-apply.service /home/redbot/.config/systemd/user/
    sudo -u redbot ln -sfn /home/redbot/dronefly-bots/systemd/standby-apply.timer /home/redbot/.config/systemd/user/

Then, on the standby, put the units in place from a **login session** as redbot (on
bgpc: `sudo -u redbot -i`, then `ssh redbot@atutuwej.wrweo.ca`) - the login starts the
user manager and sets `XDG_RUNTIME_DIR` for you, so no `--user` env is needed:

    systemctl --user daemon-reload
    systemctl --user enable --now standby-apply.timer
    systemctl --user list-timers --all | grep -E 'standby|NEXT'

(`mkdir -p /home/redbot/.config/systemd/user` on each host first if it does not exist;
the standby had none.) Then prove it by hand: `sudo -u redbot /home/redbot/bin/publish_standby`
on the primary, `sudo -u redbot /home/redbot/bin/apply_standby` on the standby, and
`bin/check_standby` from the primary. `journalctl --user -u standby-publish` (and
`-u standby-apply` on the standby) shows the timers' runs.

**Verified 2026-12-30.** Installed the same day; the publish timer ran on schedule
(`20261230T132040Z`, `133040Z`, `134040Z`, `135040Z` - 9 repos and 2 bots each) and rsynced
each bundle to `atutuwej`. The standby's apply timer first fired at 13:42:07 UTC and
failed at `uv sync --locked`: the primary's checkouts were still the mixed state the
December 28 hotfix left (`dronefly` at `0.7.0.dev3`, the rest at `0.7.0.dev1`, with a
uv-rewritten `uv.lock` modified in the working tree - the manifest cannot carry a dirty
file, and the standby's clean checkouts refused the lock). With the production checkouts
caught up to `main` (all clean, the `uv.lock` change reverted first) and the bots
restarted (`Dronefly` and `SeedWasp` smoke-tested), the 13:50:40 publish carried the new
refs and the 13:52:07 apply reported `repos: 8 updated`, `venv: synced`,
`bots: Dronefly (replaced), SeedWasp (replaced)`, `applied 20261230T135040Z`.
`bin/check_standby --quiet`: **53 passed, 0 failed**.

## Scheduled host jobs: miner refresh, standby audit, Apis intent check (2027-01-02)

Every scheduled job used to be a hand-written crontab entry that nothing compared between
hosts and nothing measured. The units live in `dronefly-bots/systemd/`:

| unit | where | schedule | replaces |
|---|---|---|---|
| `dronefly-miner.service` + `.timer` | primary only (system unit, `User=redbot`) | daily 01:00 local, `Nice=19`, `uv run --directory /home/redbot/dronefly-monorepo dronefly-miner build`, then `ExecStartPost=` runs `bin/refresh_taxa_db_copies` to refresh each bot's `taxa-<Instance>.db` from the new master | the `~/bin/dronefly-miner.sh` crontab entry, its `build.log` and its copy loop |
| `taxa-push.service` + `.timer` | primary only, system unit (`User=redbot`) | daily 02:00 local, `bin/push_taxa_db` - snapshots the built `taxa.db` and rsyncs it to the standby, only when it changed | the standby's own `dronefly-miner.timer` (removed: its CPU and disk cannot run a build) |
| `check-standby.service` + `.timer` | primary only, system unit (`User=redbot`) | weekly, `bin/check_standby --remote redbot@atutuwej.wrweo.ca --quiet` | nothing - the audit ran only when someone remembered |
| `backup-redbot.service` + `.timer` | primary only (on the standby once it is promoted), system unit (`User=redbot`) | daily 04:00 local, `Nice=10`, `bin/backup_redbot` - checkpoints each workspace DB, tars every instance, rsyncs to `hope.edennet` and `atutuwej` | the `~/bin/backup_redbot` crontab entry |
| `check-intents.service` + `.timer` | the Apis owner (`synrg`, dev host), **user** unit | daily, `bin/check_intents` | nothing - an intent warning was only seen in a checklist pre-flight |

Install the system units as root on each host (and as the Apis owner for the user unit):

```sh
# primary
sudo cp ~redbot/dronefly-bots/systemd/dronefly-miner.{service,timer} \
        ~redbot/dronefly-bots/systemd/taxa-push.{service,timer} \
        ~redbot/dronefly-bots/systemd/check-standby.{service,timer} \
        ~redbot/dronefly-bots/systemd/backup-redbot.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now dronefly-miner.timer      # primary only
sudo systemctl enable --now taxa-push.timer           # primary only
sudo systemctl enable --now check-standby.timer       # primary only
sudo systemctl enable --now backup-redbot.timer       # primary only (standby: at failover)
# standby: no miner - it stores the pushed taxa.db (disable and remove any timer there)
sudo systemctl disable --now dronefly-miner.timer
sudo rm /etc/systemd/system/dronefly-miner.{service,timer} && sudo systemctl daemon-reload
# Apis owner on the dev host: user unit, symlinked from the checkout like the others
mkdir -p ~/.config/systemd/user
ln -sf ~/work/dronefly-bots/systemd/check-intents.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now check-intents.timer
loginctl enable-linger "$USER"     # so the timer runs while logged out
```

**Installed 2027-01-02:** `dronefly-miner.timer` and `check-standby.timer` on the primary
and the standby, `check-intents.timer` on the dev host; `backup-redbot.timer` replaces
the last crontab entry (the primary's miner crontab entries, redbot's and synrg's, were
dropped the same day). `check_standby` went from 53 to **58 checks** - **59** once
`backup-redbot.timer` is enabled. A freshly enabled timer does not fire until its next
tick, and `Persistent=true` does not backfill a timer that has never run, so start
`sudo systemctl start dronefly-miner` once on the primary.

**The standby's first rebuild failed (2027-01-02 10:18 UTC) and changed the design.**
`dronefly-miner` on `atutuwej` downloaded the taxonomy archive (82 MB) and the ~31 GB
observations archive, then died with SIGILL (status 132): its CPU lacks the
`avx, avx2, fma, bmi1, bmi2, lzcnt, pclmulqdq, movbe` features `polars-runtime-32`
requires, which Polars only warns about at import - after the download. Three changes
followed:

- `dronefly-miner` now checks the CPU before downloading anything and fails with the
  missing features and the remedy (`polars[rtcompat]`, or build on another host);
  `POLARS_SKIP_CPU_CHECK=1` still bypasses it. The check imports Polars in a **child
  process**: importing the runtime is itself enough to die with SIGILL on this host (the
  first version of the check imported it in-process and died the same way, 12:57 UTC).
- the standby no longer builds `taxa.db` at all: `taxa-push.timer` on the primary pushes
  it daily (`bin/push_taxa_db`), and the standby's `dronefly-miner.timer` comes out.
- the `jobs` checks in `bin/check_standby` follow: `dronefly-miner.timer` and
  `taxa-push.timer` on the primary, `dronefly-miner.timer` *not* enabled on the standby,
  `taxa.db` must be the same file on both hosts, and every `taxa-<Instance>.db` copy must
  match its host's master.
- `bin/refresh_taxa_db_copies` replaces the copy loop the dropped crontab wrapper
  (`~/bin/dronefly-miner.sh`) ran: `ExecStartPost=` on `dronefly-miner.service` refreshes
  each instance copy after a build on the primary, and `bin/push_taxa_db` runs it on the
  standby after a push, passing the primary's copy names (`--copies`). Each bot that
  loads `inatcog` opens its own copy when one exists (`inatcog/inatcog.py`) and reloads
  on its mtime, so this is what carries a new build to a running bot - and, without it,
  the primary's copies went stale the day the timer replaced the wrapper. The audit's
  list of which instances have copies is hardcoded to this fleet
  (`check_standby.INATCOG_INSTANCES`: Dronefly and SeedWasp); the parked plan in
  `dronefly-monorepo/docs/ops-inventory.md` would make that configuration and give other
  hosts WARN/INFO instead of FAIL.

**Still to do on the hosts** (operator steps, in order): copy `taxa-push.{service,timer}`

**Done 2027-01-02, the same day:** `taxa-push.{service,timer}` and the updated
`dronefly-miner.service` are installed on the primary (`taxa-push.timer` enabled, 02:00)
and its copies were refreshed; `dronefly-miner.{service,timer}` and the ~30 GB archive
cache are gone from the standby, leaving `taxa.db` and the `taxa-<Instance>.db` copies;
the first `bin/push_taxa_db` mirrored the master (byte-for-byte) and
`bin/refresh_taxa_db_copies --copies taxa-Dronefly.db,taxa-SeedWasp.db` refreshed the
standby's copies. Two fixes came out of the first runs: the push transforms nothing (a
sqlite-backup snapshot could never hash the same as the master the audit compares it
with), and the copy refresh compares content (size, then sha256) rather than mtime,
because a mirrored master keeps the primary's older mtime. The audit, run as `redbot` on
the primary (`check_standby` connects as the user running it - redbot to redbot, no
`synrg` access), passes **65 checks, 0 failed**.

- Failures surface as failed units and journal lines: `systemctl --failed`,
  `journalctl -u dronefly-miner`, `journalctl -u check-standby`, and for the user timer
  `journalctl --user -u check-intents`. `bin/check_intents` exits 1 when the Apis log has
  the warning and 2 when there is no log to read; it reads the console instance's
  `latest.log`/`previous.log` because Apis is a console instance (*Development instances*
  in `checklists/README.md`), and takes `--journal-unit red@<Bot>` for an instance that
  runs under `red@.service`.
- `bin/check_standby` now fails if `dronefly-miner.timer` or `taxa-push.timer` is not
  enabled on the primary, if `dronefly-miner.timer` *is* enabled on the standby, if
  `check-standby.timer` is not enabled on the primary, if `taxa.db` is missing, more than
  35 days old, or a different file on the standby than on the primary (the miner only
  rebuilds when upstream publishes newer archives - a ~7-day observation and ~28-day
  taxonomy cadence - so the threshold allows the slower cadence plus a week's slack), if
  the primary has no `taxa-<Instance>.db` copy for an `inatcog` instance, if the two
  hosts' copy names differ, or if any copy differs from its host's master.
- `backup-redbot.timer` runs `bin/backup_redbot` from the checkout, so the `~/bin`
  symlinks stay only for manual runs. At failover the standby becomes the backup host:
  enable `backup-redbot.timer` there, and mind `publish.backups` - the script rsyncs to
  `atutuwej` as well as `hope.edennet`, which from the standby is itself. It also becomes
  the builder: enable `dronefly-miner.timer` there, and do not enable `taxa-push.timer`
  until there is a new standby to push to.
- The miner refresh, the standby audit and the backup are systemd timers now, so no
  hand-maintained crontab entries remain on the bot hosts (the primary's
  `~/bin/dronefly-miner.sh` and `~/bin/backup_redbot` crontab lines were dropped
  2027-01-02; delete `~/bin/backup_redbot.old`, `~/bin/backup_redbot.pre-symlink` and
  `~/bin/dronefly-miner-old.sh` at leisure).
- The dev host (`synrg`) dropped its own `~/bin/dronefly-miner.sh` crontab entry on
  2027-01-02 (it had been broken since the workspace moved to `~/work`); nothing refreshes
  the dev host's `taxa.db` / `taxa-<Instance>.db` copies now - schedule
  `scripts/dronefly-miner.sh` with `DRONEFLY_MONOREPO=~/work/dronefly-monorepo` from a
  user timer or cron if Apis/CuckooBee need fresh autocomplete.

## Decisions this doc assumes

- The standby tracks production's **actual** refs, including `dronefly-core` on a
  feature branch, rather than some cleaner branch - a failover has to reproduce what
  was running.
- The standby stays **cold** (services enabled, never started) rather than warm. Two
  live copies of the same bot token fight over the gateway session; a warm standby
  would need a token swap, which is a bigger change than the restore itself.
- Restore point is the **newest daily tarball**, i.e. up to 24h of settings data can be
  lost in a failover. The workspace DB (once 0.7 ships) lives inside the instance dir,
  so it rides along in the same tarball - after 0.7, a standby running pre-0.7 code
  cannot read a restored database, which is the strongest argument for keeping the
  standby's code current.
- **A tarball contains no cog code.** `create_backup` excludes `CogManager/cogs/` and
  `RepoManager/repos/` and records only each repo's `{url, name, branch}`; reinstalling is
  `redbot-setup restore`'s job (Red 3.5.25+, so production has it). `bin/restore_redbot`
  only untars, so a host without the cogs would come up with none - and this standby,
  with its 2026-05 copies, would come up on stale ones without saying so. Moving the
  runbook to `redbot-setup restore --no-prompt` is recorded in `dronefly-monorepo/docs/backlog.md`.

## Access, and the team-operations plan (2026-12-30)

`bgpc` is reachable from the household LAN (`ssh` as `synrg`); the Bell-supplied FTH hub at the
edge can forward ports to it, so it can be made reachable from outside directly - `hope.edennet`
on port 2202 is only the operator's current personal SSH jump, not a requirement. `atutuwej` is
public and two trusted members of the iNaturalist Discord team have SSH access there plus a
sudoers rule for start/stop/restart of the standby units - that access is unchanged. `bgpc`'s
existing WireGuard is a NetworkManager connection (`bg-debian`, 10.253.0.51/32, routes
10.253.0.0/24 and 192.168.100.0/24) with one peer, an Azure Windows VM - a separate network, not
the ops one. The Bell FTH hub (with its ONT) and `hope` are on a separate, older UPS with no
monitoring, unlike `bgpc`'s NUT-monitored one (`team-operations.md` §7 covers replacing it).

A parked plan for shared team maintenance - a dedicated WireGuard overlay, one account and
workspace per bot, production in Docker on `bgpc`, and per-person team accounts holding the
standby's verbs - is [`team-operations.md`](team-operations.md) (recorded 2026-12-30; nothing
implemented yet). **Decided 2026-12-30:** the overlay's hub is the standby, not `bgpc` (the
Bell Giga Hub forwards to one host only; `atutuwej` listens on UDP 51820 and `bgpc` dials
out) - [`standby-overlay.md`](standby-overlay.md). Read both before changing any of the
above.
