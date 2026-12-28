# Cutover plan: 0.7 (workspace DB) onto the production bots

Status: **§3-§8 done 2026-12-27 - 0.7 is live and the close-out written.** The matched set is
merged and tagged `v0.7.0.dev1`, production and the standby are on the same refs (the venv on
the 0.7 dependency set, the Red fork on `dronefly/3.5`), Dronefly and SeedWasp migrated to
schema-5 `workspace.db`s, Dumbo and Polistes were restarted last, `check_standby` passes all
49 checks, and the first 0.7 backup is published and verified. What remains is housekeeping
and decay automation (see `dronefly-monorepo/docs/backlog.md`, Parked). Written 2026-12-23 to survive an
interruption; every claim below was verified that day. Related: `dronefly-core/docs/core-writable-workspace.md`
(what the release is), `docs/hosts.md` (primary/standby state), `docs/releases/0.7.md` (the user
post), `dronefly-monorepo/docs/backlog.md` (what is deliberately out of scope).

## Update 2026-12-27 (later): §6 done, §7 in progress, first regression fixed

- **§6 standby** is done as far as it can go before §7 - see item 2 of the "Still ahead"
  list below (`check_standby --quiet`: 28 passed, 21 failed, all §7 delta).
- **§7 production**: the `/home/redbot` checkouts are at the tag (`dronefly c40bda5`,
  `core 9452449`, `discord 929a9c2`, `cli db9324c`, `miner c830976`, `monorepo 7d31a9d`,
  `Red-DiscordBot ed393aea`, `dronefly-bots 580104b`) and the venv is the 0.7 set on pyenv
  3.11.10 (`Red-DiscordBot 3.5.26`, `aiohttp 3.14.5`, `filelock 4.5.1`,
  `dronefly-core/-discord/-miner 0.7.0.dev1`). **Dronefly and SeedWasp were restarted
  (12:45Z / 12:52Z) and imported their Red JSON into schema-5 `workspace.db`s, and inatcog
  was reloaded on both after the alias fix; Apis and CuckooBee were restarted too. Dumbo and
  Polistes do not load inatcog at all** (no dronefly modules - they share only the venv), so
  they have no workspace DB to create; they were restarted last that day and **all their cogs
  load on the fork** - the startup out-of-date notices were cleared by updating their cogs
  (now on the same repo commits as the other four; README table refreshed).
- **First post-cutover regression - found and fixed.** `,tab birds from cantest` answered
  "Place not found." `dronefly-core`'s `match_place` / `match_project` call
  `workspace.inat_place_id()` / `inat_project_id()`, but the bot adapter
  (`LayeredContextWorkspace`) only overrode `place_id()` / `project_id()`, so the calls fell
  through to the read-only `Workspace` base - whose alias dicts are always empty - and
  every alias went to iNat autocomplete/search instead of the DB. The `cantest` alias was
  in Dronefly's DB (place `6712`, Canada) all along. Fixed in **`dronefly 4943764`**:
  `inat_place_id`/`inat_project_id` overrides that pass the guild's `scope_key`, plus
  `inatcog/tests/test_workspace_aliases.py` (the `match_place`/`match_project` path and the
  unknown-alias autocomplete fallback); bot suite 114 passed. Nothing is published, so the
  version stays `0.7.0.dev1` and `main` is one fix ahead of the tag. **Deployed to production
  the same day**: `dronefly` pulled to `4943764` on `bgpc` and inatcog reloaded on Dronefly;
  `,tab birds from cantest` on the iNat server answers again. SeedWasp shares that checkout
  and needs a reload (or its next restart); the standby still needs the same
  `git -C ~/dronefly pull --ff-only` (no dependency change, so no re-sync is needed). The
  test alias is `cantest` in the iNat hub (`525711945270296587`), added for the check;
  `can` -> `6712` was only ever an alias in the other hub (`615263302485803019`), so
  `,place can` on the iNat server resolved by autocomplete rather than as an alias.
  The checklist did not catch this because no `config-layer` step runs a `from <alias>`
  query - the `guild.aliases` step, which claimed "in queries" but only ran `,place can` /
  `,project big`, was fixed to add `,taxon birds from can` (`dronefly-bots 92beef1`).
- **§7 continued (same day)**: the rest of `config-layer.toml` was walked on production after
  the cutover - **all good** (operator; no report file was written, the newest `config-layer`
  report on disk is still the 2026-12-26 Apis one). `check_standby --quiet` after the standby
  update: **46 passed, 3 failed** - `dronefly-monorepo` and `dronefly-bots` HEADs (the primary
  is behind GitHub `main` by the 12-27 doc/checklist commits: `git pull --ff-only` as `redbot`)
  and `dronefly-core`'s branch (primary still on the merged
  `feature/core-writable-workspace`, standby on `main` at the same commit `9452449`:
  `git checkout main` on production). After those pulls and the `dronefly-core` branch switch
  to `main`, and after the Dumbo/Polistes restarts, `check_standby`: **48 passed, 1 failed** -
  only `dronefly-monorepo` HEAD remains (both hosts behind `main` by the last doc commits).
  **First 0.7 backup taken 13:43Z** (after restarting
  Dronefly and SeedWasp): two `checkpointed` lines (Dumbo and Polistes do not load inatcog),
  all four `backed up`, and the set mirrored to the standby with identical names/sizes. The
  tarball's `cogs/INatCog/workspace.db` passes `pragma integrity_check` (schema 5, 2631
  profiles, 510 aliases) and its `-wal` is 0 bytes (checkpoint `TRUNCATE`); the `-shm` and the
  zero-length `-wal` still ride along because the running bot keeps them open, so the check
  for a self-contained DB is `-wal` = 0 bytes (or absent), not "no `-wal`/`-shm`". Dumbo and
  Polistes remain the last step.

## Update 2026-12-27: merged and tagged (§3-§5 landed)

Read this first. The review, the merge to `main` and the tags happened on 2026-12-27; the
sections below still describe the plan and the state on 12-23/12-25.

| repo | `main` = `v0.7.0.dev1` | CI |
|---|---|---|
| dronefly-core | `9452449` | green (3.11-3.14) |
| dronefly-discord | `929a9c2` | green |
| dronefly-cli | `db9324c` | green |
| dronefly-miner | `c830976` | green |
| dronefly | `c40bda5` | green (3.11-3.14) |
| dronefly-monorepo | `b421efd` | green (dependency health) |

Also pinned for the record: `dronefly-bots` `023346a` (stays on `main`), `dronefly-doc`
`df4a477` (already on `main`; its lock stays frozen, out of scope), Red fork `dronefly/3.5`
`ed393aea`. The `feature/core-writable-workspace` branches are merged into `main` and can
be deleted (identical to the tag in each repo; the monorepo's `main` is a few doc-only
commits ahead of its tag).

**Verified at the merge:** suites core 189, discord 50, cli 15, miner 1, bot 111 (one
new test); `uv lock --check` clean in all seven; `dep_health divergence --fail` passes and
`audit` reports 0 advisories; every `main` build green in CI afterwards.

**Three fixes made while merging** (all on the feature branches, so they are inside the tag):

1. **`inatcog/info.json` now mirrors the bot's pyproject**, closing the drift the 12-25 note
   left open: `filelock>=3.13.3` -> `>=4.3.2,<5` and `Red-DiscordBot>=3.5.26,<3.6` -> `<4`.
   `scripts/update_dev_deps.py` writes the requirement list from
   `BASE_DEPS["dronefly"]` (minus `ebird-api`, which is ebirdcog's own
   `ebirdcog/info.json`), so the next version bump cannot pull them apart again, and
   `inatcog/tests/test_info_json.py` fails if a requirement here is not one the pyproject
   declares. The file is now written by that generator, hence the whitespace churn.
2. **monorepo `pyproject.toml`:** `pyinaturalist` pinned to `0336b09` - the commit the lock
   had already resolved - instead of `rev = "main"`, so `uv lock` cannot move it under a
   release. The `pyinaturalist-convert` source entry was inert (only the root project's own
   dependencies consult `[tool.uv.sources]`, and the convert arrives through
   `dronefly-miner`'s `>=0.10.0.dev0`), so it was dropped and the PyPI resolution written
   down. The lock diff is that rev string and nothing else.
3. **`dronefly-cli` CI was red on `main`:** the workflow checked the repo out on its own and
   `uv sync --locked` could not resolve the `../dronefly-core` path source
   (`Distribution not found`). It now checks core out as a sibling, as `dronefly-discord`
   does. This was a pre-existing workflow gap, not a 0.7 change - `cli` had never been run
   on `main` with the path source and its 0.7.0.dev1 pin.

**Decisions taken** (item 4 of the list below, as recommended): monorepo-deployed for this
cutover (nothing published to PyPI; `0.7.0.dev1` 404s, and Downloader installs are
unsupported this series); the version stays `0.7.0.dev1` with tags matching; `pyinaturalist`
pinned as above; §2 run as both options A and B on Apis. Old unmerged branches
`PR-improve-command-classes` (core `7fa8581`, cli `bfe5b1e`) and `lark-parser` (core
`8263f55`) are superseded and decided to drop - the SHAs are here so deleting them is
recoverable. The same close-out deleted every other non-`main` branch (local and remote) that
was already merged, plus three stale unmerged ones, SHAs recorded here for the same reason:
`dronefly` `customcom-sortout` `5df0714` (2022), `dronefly`
`dependabot/pip/docs/aiohttp-3.10.11` `df28372`, `dronefly-discord`
`dependabot/pip/aiohttp-3.10.11` `061deb6`. The `feature/core-writable-workspace` branches in
all six repos were merged and deleted.

**Still ahead, in this order:**

1. **`cogs.toml` is done: walked on Apis 2026-12-27, with accepted soft failures.** It is the
   one checklist that covers this change for production (the cutover is also a Red fork rebase
   plus an aiohttp/Python bump), and it needed Apis brought to Dronefly's cogs and commits.
   *2026-12-27, that morning:* Dronefly (which had been behind), SeedWasp,
   Apis and CuckooBee were aligned to the cog repo heads and reloaded, so Apis's six installed
   cogs now match Dronefly's exactly - the pre-flight only has to install the seven missing ones
   (`extendedmodlog`, `fifo`, `rss`, `rssnotifier`, `say`, `timezone`, `welcome`). The automated
   half is green on Apis (`check_cogs Apis --resolve 3.12 3.13 3.14`: `all cogs ok`) and the
   pre-flight backup is taken; the README commit table in `dronefly-bots` records the new pins.
   *Outcome* (report `dronefly-bots/reports/cogs-20261227T114827Z.md`): **18 passed, 2 failed,
   2 skipped**. Both failures are accepted as **soft - not release-critical** (the operator's
   call, recorded rather than fixed): `stats.action` - reaction-button presses are not counted in
   commandstats, and are not counted on Dronefly either, so a pre-existing gap rather than a 0.7
   regression (`dronefly-monorepo/docs/backlog.md`) - and the optional `status.stored`, where Apis has no stored embeds
   at all and production's `bonapkey`/`mapkey` path is not exercised by it. Skipped:
   `retrigger.cuckoobee` (no production bot runs without Message Content) and the 24 h soak
   (below). Checklist defects found on the walk were fixed in `dronefly-bots` as they came up
   (`a.botstatus`'s `online` subcommand, the `embed` argument order, `addtrigger interval`, the
   slow `serverstats`/`channelstats` step dropped).
   *The 24 h soak (section 7) is being skipped as a gate*: the operator's call (2026-12-27),
   since Apis is a dev instance with no users. The walk stops after section 6; Apis stays up,
   so the `latest.log` greps (tracebacks, `Task exception was never retrieved`, `Task was
   destroyed but it is pending`) can still be run before §7 - the five now-loaded third-party
   cogs are live on the fork only here and on production after the cutover, so that grep is the
   remaining check on their loops (`botstatus`, `commandstats`, `fifo`'s scheduler, `retrigger`'s
   120 s task) and should not also be skipped.
2. **§6 standby: done as far as it can go before §7.** Walked on `atutuwej.wrweo.ca` on
   2026-12-27 (as `redbot`, with root for the unit): `uv` installed, the eight repos cloned
   (the six `dronefly-*` checked out at the `v0.7.0.dev1` tag, `Red-DiscordBot` on
   `dronefly/3.5` @ `ed393aea`, `dronefly-bots` at `main`), `uv sync --locked` with pyenv's
   `3.11.10`, the primary's `red@.service` + `red.env` installed, the four instance units
   enabled (`red@Dronefly.service` etc. - enabling the bare template enables nothing),
   practice data restored, and the legacy paths retired. `check_standby --quiet`:
   **28 passed, 21 failed**, and all 21 are the §7 delta - 7 branch + 8 HEAD comparisons
   (standby detached at the tag, primary still on the 12-23 refs), `Red-DiscordBot` origin
   (`Cog-Creators` on production vs our fork), and 5 package versions (`aiohttp 3.14.5`,
   `filelock 4.5.1`, `dronefly-core/-discord/-miner 0.7.0.dev1`). They go green only when
   §7 lands the same refs and env on production.
   Two `check_standby` gaps were found and closed on the way: per-instance enablement is now
   checked separately from the template, and origins compare without the trailing `.git`.
3. **§7 production.** `systemctl restart red@<Instance>` and the `/home/redbot` checkouts are
   `redbot`/root work on `bgpc`; from `synrg` there is no passwordless sudo. Production was
   still on the 2026-12-23 refs on 2026-12-27 (re-verified read-only): monorepo `main`
   `c313490`, bot `red-3.5.26` `fb07d0f`, core on the feature branch `fd9cbe5`, discord
   `caa8b62`, cli `75b9dd9`, miner `023f763`, Red `3.5.8-fixes` `8e118733`.
   One small extra: production's `~/dronefly-bots` is at `506338d`, behind `main`'s
   `023346a`+ (now `580104b`, after the checklist fixes of 12-27). Its `bin/backup_redbot` is
   byte-identical to the current one (the WAL checkpoint fix is in), only checklists/README
   changed - but `check_standby` compares HEADs, so `git -C ~/dronefly-bots pull` (as
   `redbot`) belongs in §7 to keep the standby and primary equal.

## Update 2026-12-25: state at hand-off (read this before the plan below)

Everything below was written 12-23. Since then the fork was rebuilt, the Python range widened,
security floors added everywhere, and a cogs checklist written. **Nothing has been merged to any
`main`** (except `dronefly-bots`, which has no feature branch); that is §4 and is still ahead.

| repo | aligned branch | HEAD | suite | notes |
|---|---|---|---|---|
| dronefly-core | feature/core-writable-workspace | `2d2fb71` | 181 | pushed |
| dronefly-discord | feature/core-writable-workspace | `929a9c2` | 50 | pushed |
| dronefly-cli | feature/core-writable-workspace | `6862490` | 15 | pushed |
| dronefly-miner | feature/core-writable-workspace | `c830976` | 1 | pushed; `main` already says 0.7.0.dev1 (step 1a is done) |
| dronefly | feature/core-writable-workspace | `6f8a365` | 103 | pushed |
| dronefly-doc | feature/core-writable-workspace | `df4a477` | - | same as `main`; its lock is still frozen |
| dronefly-monorepo | feature/core-writable-workspace | see `git log` | - | pushed |
| dronefly-bots | main | `d3246a1` | - | pushed; stays on `main` |
| Red-DiscordBot (fork) | dronefly/3.5 | `ed393aea` | 330 + 7 skipped on 3.11-3.14 | pushed (force, see below) |

`uv lock --check` is clean in all seven locked repos, `dep_health divergence --fail` passes and
`dep_health audit` reports 0 advisories (the allowlist is empty).

**What changes the plan below:**

1. **The fork was rewritten and force-pushed** (`6d028932` -> `ed393aea`, lease pinned to the old
   SHA). It is now `3.5.26` + upstream PRs #6735/#6736/#6744 (Python 3.11-3.14 and the dependency
   bump, cherry-picked unchanged; #6693 skipped) + the identity patch: **two patches**, not four,
   so the "four patches" in §3 is out of date. Any checkout that already has the old
   `dronefly/3.5` needs `git fetch && git reset --hard origin/dronefly/3.5`; a plain `pull
   --ff-only` will fail there. Production's `/home/redbot/Red-DiscordBot` is on `3.5.8-fixes` with
   no local `dronefly/3.5`, so §7 step 2 is a fresh checkout, and still has to be done first. The
   old history is kept locally as `backup/dronefly-3.5-pre-py311` (not pushed).
2. **The cutover is now also a runtime upgrade.** `uv sync --locked` on production moves Red's
   own dependencies, not only ours: aiohttp 3.9.5 -> 3.14.5, rich 14 -> 15, textual 6 -> 8,
   markdown, pygments, filelock, apsw and more. That is a bigger change to four bots with real
   end users than §7 assumed, so §2 matters more: **the rebuilt fork has not been through the
   manual checklists.** The logs show Apis last started 2026-12-24 14:32, before the rewrite, so
   `smoke`, `config-layer`, `intents` and the new `cogs` checklist all still need a run on it.
3. **Python:** the bot is now `>=3.11.5,<3.15` with a 3.14 CI job. The deployed interpreter stays 3.11.
4. **Security floors** (certifi, cryptography, urllib3, virtualenv) are in every member's lock,
   because a member lock does not inherit the root's. Dependabot reads `main`, so its 70 open
   alerts (51 aiohttp, 12 virtualenv on the bot; 5 on cli) clear only after §4 merges.
5. **Third-party cogs:** `bin/check_cogs` (in `dronefly-bots`) imports every installed cog against
   the fork; all seven instances pass, production included. The behaviour half is
   `checklists/cogs.toml`, not yet run. See `docs/third-party-cogs.md`.

**Scope, from the operator (2026-12-25):** Dronefly and SeedWasp are the focus. Dumbo and Polistes
get best effort only. Apis and CuckooBee are personal dev instances whose odd config is cruft.
SeedWasp is where new servers land (invites to Dronefly default to SeedWasp, small servers only);
merging it onto Dronefly needs a bot *verified* by Discord and is deferred well past 0.7. None of
our bots is verified; privileged-intents approval is a separate gate at 10,000 users and is
irreversible. All of this is in `.clinerules`.

**Left on purpose, for the next task:**

- §3 review and §4 merge to `main`, §5 tag - **done 2026-12-27** (see the update above). §6
  standby and §7 cutover remain.
- Manual checklists on the rebuilt fork (Apis first). `cogs.toml` needs Apis brought up to
  Dronefly's cogs at Dronefly's commits (its first pre-flight step); the commands in it are from
  Red's source, untried. - **smoke, intents and config-layer were done; `cogs.toml` was walked
  on 2026-12-27 (18 passed, 2 soft failures accepted, 2 skipped - see item 1 above).**
- `dronefly/inatcog/info.json` has drifted from the bot's pyproject, which `.clinerules` says it
  must mirror: `filelock>=3.13.3` against `>=4.3.2,<5`, and Red capped `<3.6` against `<4`.
  Downloader installs are unsupported this series, so nothing is broken, but decide which is right.
  - **done 2026-12-27**: mirrored, generated from `BASE_DEPS`, and guarded by a test (above).
- The participants guide (`dronefly-doc`) still documents Phen's `,embed global list` /
  `,embed show`; production runs AAA3A's embedutils (`,embed list True` / `,embed post True`).
  - **checked 2026-12-27: no such text is left in `dronefly-doc`** - the guide was already
    updated, so this item is closed.
- Old, unmerged branches, not in any 0.7 plan: `PR-improve-command-classes` (core, cli) and
  `lark-parser` (core). Decide at §3 whether to drop them.


## Work windows

| window | kind of work | sections |
|---|---|---|
| Wed 2026-12-23 10:00-14:00 | day job, no work here | - |
| Wed afternoon, before fatigue | **mundane only**: unblock, then walk checklists on Apis/CuckooBee | 1, 2 |
| Thu 2026-12-24 (Christmas Eve, full day) | thinking-heavy: review, merge, tag, standby, cutover | 3-8 |

If the Thursday window collapses, the safe stopping points are marked **STOP**. Everything
before a STOP leaves production untouched.

## Verified state, 2026-12-23 (re-verify before merging)

| repo | branch | HEAD | origin/main | ahead | suite |
|---|---|---|---|---|---|
| dronefly-core | feature/core-writable-workspace | `70ed70c` | 0.5.4.dev5 | 30 | 175 passed |
| dronefly-discord | feature/core-writable-workspace | `4ffb9ce` | 0.2.4.dev5 | 9 | 47 passed |
| dronefly-cli | feature/core-writable-workspace | `bd5a96f` | 0.3.2.dev3 | 24 | 15 passed |
| dronefly-miner | main | `fa2391b` | 0.2.1.dev1 | 4 (unpushed) | 1 passed |
| dronefly | feature/core-writable-workspace | `6fed6a8` | 0.6.dev4 | 24 | 47 passed |
| dronefly-monorepo | feature/core-writable-workspace | `c612eb4` | 0.1.1 | 30 | - |
| dronefly-bots | main | `dd71ebc` | pushed | 0 | - |
| Red-DiscordBot (fork) | dronefly/3.5 | `6d028932` | pushed | 4 patches | 213 (tests/core) |

Also green: `uv lock --check` in all six, `dep_health divergence --fail`, `dep_health audit`
(2 Red-inherited advisories, 0 ours), all branches pushed to origin. The version set is
0.7.0.dev1 everywhere with mirrored pins and `inatcog/info.json` in step.

## 1. Close the two gaps first (about 20 min, mundane)

**1a. Push `dronefly-miner`.** `git -C dronefly-miner push origin main` (4 commits, including
"Start the 0.7.0 dev series as one matched set").

Why it blocks: the bot's CI checks out every sibling **at its default branch**
(`.github/workflows/tests.yml`; only the fork gets an explicit `ref`), and the bot's lock pins
`dronefly-miner>=0.7.0.dev1`. Until miner's main says 0.7.0.dev1, the bot's PR cannot go green.

**1b. Fix the backup checkpoint path.** `dronefly-bots/bin/backup_redbot` hardcodes
`~/.local/share/Red-DiscordBot/data/<instance>/cogs/INatCog/workspace.db`, but production's
instances live at `~/.local/share/<Bot>` (`~/.config/Red-DiscordBot/config.json`). Today it
silently finds nothing; after cutover it would keep finding nothing and tarball a live WAL DB.

Fix: read the instance `DATA_PATH`s from that config, checkpoint each
`<DATA_PATH>/cogs/INatCog/workspace.db`, and print a line per instance (or per skip).
Deploying it is `git -C ~/dronefly-bots pull` on bgpc - `~/bin/backup_redbot` is a symlink
into that checkout.

Acceptance: pre-cutover it prints no `checkpointed` line (no DBs yet) but names the paths it
looked at; post-cutover it prints four.


## 2. Test rounds on Apis and CuckooBee (mundane, afternoon)

Neither instance is running, and **neither has a data directory** under `~synrg` or `~redbot`
today (both have config entries only). Two ways to run the rounds, both worthwhile:

- **A. Empty instances** (`redbot-setup` for Apis and CuckooBee, data under `~synrg/.local/share/`):
  proves startup, the "nothing to import" path, and the intent notices. Cheap, 10 minutes.
  First run on CuckooBee found a real bug here: Red creates a never-configured cog's
  `settings.json` as `{}`, and the importer rejected it ("Could not locate GUILD/USER section"),
  disabling every command. Fixed in `red_json_importer` (an unconfigured file is an empty bundle,
  logged as `Nothing to import ...`, no cookie set); a non-empty unrecognizable file still raises.
  Covered by `dronefly-core/tests/red_json_importer_test.py` and
  `inatcog/tests/test_workspace_migrate.py`.
- **B. Restored production data into a scratch instance** (untar a real tarball into
  `~synrg/.local/share/Apis`, run as synrg): exercises the **real** Red JSON import and the
  parity steps. This is the rehearsal that matters, and the closest thing to the cutover we can
  do without touching production.

Run them as **synrg from the dev workspace**, so no state is shared with production. The
scripts live in `dronefly-bots/bin/` (symlinked into `~/bin`) and log to each instance's
`core/logs/latest.log`, not the journal:

```bash
apis.sh          # or: cuckoobee.sh   (both wrap bin/run_dev_bot <Instance>)
```

Run the checklists from `~/work/dronefly-bots` (`bin/run_checklist checklists/<name>.toml`), so
reports land in its gitignored `reports/`, not in this repo.

Progress (2026-12-24): **A (empty instances) is done**: Apis and CuckooBee both started on empty
config and reported "Nothing to import". `smoke.toml` is **done** (7 passed, 0 failed, run on
Apis before the log-reading and `,restart` rewrite of its steps; judged not worth re-running
because nothing it checks changed, and the next run will show if that call was wrong).
Next: `intents.toml`, then `config-layer.toml` with B.

Update 2026-12-26: `config-layer.toml` is **done**: walked on Apis, **26 passed, 0 failed** (report
`config-layer-20261226T151958Z.md`). The first run that morning had stopped at `permissions.denied`;
that failure was a **checklist defect**, not a permission bug: the test guild had
`manage_places_role` set to the Member role (an independent grant), and the step never cleared it
or stated whether its account was `known_in`. Section 4 now clears the role settings and covers the
known-in default, full-member, role-grant and user-management cases; the capability policy is in
`dronefly/core/permissions.py` with tests in `dronefly-core` and `dronefly`. Apis and CuckooBee
were refreshed (old `workspace.db*` removed, re-imported from their `settings.json`) before the
passing run. Step 21 (`events.role-membership`) was revised to test the event role and membership
report with a manual role assignment, since the role menu is an external button/select cog.

Checklist order, and what each proves:

1. `smoke.toml` (Apis) - loads, DB path, fork banner (`3.5.26 (Dronefly fork)`), alias round-trip.
   **Done.**
2. `intents.toml` - CuckooBee first (absent intents: settings still save, features inert, notices
   appear) then Apis (enabled: no notices, features work). Needs the new `info.json` and help loaded.
3. `config-layer.toml` (Apis, option B) - the import, parity against the pre-import snapshot, the
   `red_import_done` cookie across a restart, permissions at the config boundary, postflight
   (`schema_meta` = 5, counts). **Done** (26 passed, 0 failed, 2026-12-26).

Treat every failure as a bug or a missing automated test before §7 - that is the rule in
`dronefly-bots/checklists/README.md`, and this is the last cheap moment to obey it.

## 3. Careful review (Thursday, thinking-heavy)

Per repo: `git log --oneline origin/main..HEAD` and `git diff --stat origin/main...HEAD`. Use
`git diff -w` where the line-ending pass dominates - most of `dronefly`'s 14k changed lines are
the LF normalization, not logic.

| repo | files | + / - |
|---|---|---|
| dronefly-core | 41 | +6961 / -360 |
| dronefly-discord | 8 | +1086 / -40 |
| dronefly-cli | 11 | +1510 / -39 |
| dronefly-miner | 7 | +567 / -38 |
| dronefly | 61 | +13796 / -11179 |
| dronefly-monorepo | - | scripts, locks, docs |

Re-read these specifically, because they are load-bearing or hard to reverse:

- `dronefly-core/dronefly/core/workspace/db.py` and `controllers/workspace_controller.py` -
  transactions, WAL, the `SchemaVersionError` guard, the schema-5 migration.
- `dronefly-core/dronefly/core/models/workspace.py` - `is_member`, `member_event`, alias writes.
- `dronefly/inatcog/workspace_migrate.py` - the cookie gate and `apply_bundle`'s upsert (it
  **overwrites** newer DB values, so restore-before-import ordering matters).
- `dronefly/inatcog/checks.py` (`_can_manage`), `inatcog/intents.py` + `info.json` (the new
  disclosure and the degradation contract).
- `Red-DiscordBot/DRONEFLY-PATCHES.md` against `_fork_info.DIVERGENCES` - four patches, and
  nothing silently widened.
- `dronefly-bots/bin/backup_redbot`, `bin/check_standby`, and the four checklists.

Decide here: is anything better **dropped** than carried - unfinished CLI writable commands, or
stale items in the "Follow-ups (next)" list of `dronefly-core/docs/core-writable-workspace.md`?

One known testing gap to close in this section: the fork's own suite was last run as
`pytest tests/core` (213 passed); `tests/core/_downloader` was skipped because `pytest-mock` is
not in the shared venv. Run the **full** Red suite, with that dependency, before production
depends on the fork - patch 4 touches `core_commands`, `_events` and `_debuginfo`.

## 4. Merge to main (Thursday)

Order is forced by CI, not preference: every dependent checks out its siblings **at main**.

1. `dronefly-core` → main
2. `dronefly-discord` and `dronefly-cli` (both pin `core==0.7.0.dev1`) → main
3. `dronefly-miner` → main (should already be there from 1a)
4. `dronefly` (pins `discord==0.7.0.dev1`, `miner>=0.7.0.dev1`; CI also checks out the fork at
   `dronefly/3.5`) → main
5. `dronefly-monorepo` → main

Each PR must be green against *merged* mains; a red run in step 2 that is really a missing step-1
merge is the likely failure mode. `dronefly-doc` pins the bot from `git@main` with a frozen lock:
refresh it in this round or accept a stale docs build (decide, cheap either way).

**STOP 1** - production is still on 0.6 and untouched. Safe place to leave it for another day.

## 5. Tag the set

Tag each merged `main` at the same SHA set with `v0.7.0.dev1` (or `v0.7.0` if we decide to call it
a release; see decisions). Record the eight SHAs in this doc - production will be pinned to them,
and `check_standby` compares SHAs.

```bash
for r in dronefly-core dronefly-discord dronefly-cli dronefly-miner dronefly dronefly-monorepo; do
  git -C ../$r tag -a v0.7.0.dev1 -m "0.7.0.dev1" && git -C ../$r push origin v0.7.0.dev1
done
```

## 6. Align the standby (Thursday, before cutover)

Walk "Making the standby ready" in `docs/hosts.md`, at the tag from §5: clone the eight repos, `uv
sync --locked`, install the primary's `red@.service` + `red.env`, retire the pyenv and 2022
user-unit paths, restore practice data, confirm `bin/check_standby` has no repo/env/service/data
failures. Do it **before** the cutover: afterwards the tarballs carry schema-5 databases, and a
standby on 0.5.x code cannot read them - the failover target would be invalid exactly when we
need it.

**STOP 2** - merge + standby aligned, production still on 0.6.

## 7. Production cutover (Thursday)

Window: quiet hours; announce in the support server first. Steps in order - step 2 is the one
that fails silently if skipped.

1. **Pre-flight** (`checklists/config-layer.toml`): snapshot `,user list`, `,inat show
   home/server/events`, `,place list`, `,project list`; then `bin/backup_redbot`; copy the newest
   tarball aside as the rollback artifact.
2. **Fork checkout first**: `git -C /home/redbot/Red-DiscordBot checkout dronefly/3.5` +
   `pull --ff-only` (it is on `3.5.8-fixes @ 8e118733`). Both pyprojects resolve Red **by path**,
   so skipping this makes `uv sync` install **Red 3.5.8** and every `min_bot_version = 3.5.26`
   cog refuse to load - with no error until the bot starts.
3. **Land the refs**: check out the §5 tag in `/home/redbot/{dronefly-monorepo,dronefly,
   dronefly-core,dronefly-discord,dronefly-cli,dronefly-miner}` (currently mixed: monorepo `main`
   `c313490`, bot `red-3.5.26`, core on the feature branch, discord/cli/miner on `main`).
4. **`uv sync --locked`** in the monorepo; confirm `uv run python -c "import redbot;
   print(redbot.__version__)"` -> `3.5.26` and that `,info` will show `(Dronefly fork)`.
5. **Harden the unit** (once): change ExecStart to `uv run --frozen` after the explicit sync, so a
   start cannot re-resolve. `daemon-reload` after editing.
6. **Restart one instance**: `systemctl restart red@Dronefly`; watch for `Red Config migrated to
   workspace DB` (once) or no import (fresh DB), and no CRITICAL. Check `,user <someone>`.
7. **Restart the rest**: Dumbo, Polistes, SeedWasp; spot-check one command each.
8. **Walk the rest of `config-layer.toml`**: parity with the snapshot, second restart does not
   re-import, permissions, events/badge, postflight (`schema_meta` = 5, counts).
9. **First 0.7 backup**: run `bin/backup_redbot`; expect a `checkpointed` line per instance that
   loads inatcog (Dronefly and SeedWasp - not Dumbo or Polistes) and `backed up` for each. In
   the tarball `cogs/INatCog/workspace.db` must exist and its `-wal` must be **0 bytes**
   (`-shm` and the truncated `-wal` still ride along because the running bot keeps them open;
   `pragma integrity_check` on an extracted copy proves the DB is self-contained, so the check
   is not "no `-wal`/`-shm`"); then `check_standby`.

**Rollback**: 0.7 never writes Red Config, so revert = restore the §7.1 tarball + check out the
old refs + restart. Write that sentence into the release note so nobody improvises at 2am.

## 8. Close-out (Thursday) - **done 2026-12-27**

- Backlog: the standby alignment moved to Done; the decay automation, the failover drill and
  the script housekeeping, and a Dumbo/Polistes fork smoke test are Parked; the `react` counts
  and "our own stats module" items added during the cutover stay Parked.
- `docs/hosts.md`: post-cutover state under *After the cutover* - the ref table for both hosts,
  venv, unit, DBs, backup, `check_standby` 49/49.
- `dronefly-core/docs/core-writable-workspace.md`: Steps 1-3 marked live; the follow-ups remain open (Bombus,
  CLI writable commands, badge cache TTL, satellite `member_event` inheritance, the optional
  participant indicator, the stale-dev-env cleanup).
- Release note: `docs/releases/0.7.md` marked ready to post (intents disclosure in
  `,mydata`/help, the fork banner, per-instance DB, the alias-permission edge, the new
  workspace-DB error, and the rollback sentence for the internal notes).
- Housekeeping: **still to do on `bgpc` as `redbot`** - delete `~/bin/backup_redbot.old` and
  `~/bin/dronefly-miner-old.sh`; delete `~/bin/backup_redbot.pre-symlink` after one clean
  night; schedule `bin/check_standby` weekly (cron, e.g.
  `0 6 * * 0 /home/redbot/dronefly-bots/bin/check_standby --quiet >> /home/redbot/logs/check_standby.log 2>&1`).
  Tracked in `dronefly-monorepo/docs/backlog.md` Parked with the rest of the standby decay.

## Decisions needed (mine, if you don't overrule)

Decided 2026-12-27, as recommended; recorded in the update at the top.

1. **Publish to PyPI or stay monorepo-deployed?** Recommend monorepo-only for this cutover:
   `0.7.0.dev1` 404s on all four packages, and `inatcog/info.json` pins it, so `[p]cog install` by
   third parties cannot resolve. That is consistent with "downloader installs unsupported this
   series" - but record it, don't leave it implicit.
   - **Decided: monorepo-deployed.** Nothing is published; `[p]cog install` stays unsupported
     this series. Bump to `0.7.0` and publish when the bots are on 0.7 and stable.
   - **Follow-up 2026-12-27**: the dronefly README/INSTALL now say the cog is
     uninstallable and offer the frozen `legacy-0.6` branch (0.6.dev3) as a working
     install; Downloader installs are planned to return with Red 3.6, whose dependency
     pins match ours. Publishing the 0.7 libraries is wanted independently of that (for
     the discord.py direction). See `dronefly-monorepo/docs/backlog.md` (Parked + Done).
   - **Follow-up 2026-12-28**: the four libraries are published - `0.7.0.dev1` is on PyPI
     for `dronefly-core`, `dronefly-discord`, `dronefly-cli`, `dronefly-miner` - so the
     pinned requirements now resolve. A Downloader install still fails on Red 3.5.26's
     `filelock==3.16.1` until Red 3.6. Plan: `dronefly-monorepo/docs/roadmap.md`.
2. **Version name**: deploy `0.7.0.dev1` (recommended; bump to `0.7.0` when we publish) or promote
   to `0.7.0` now. Either way the tag in §5 matches the pyprojects.
   - **Decided: `0.7.0.dev1`**, and the tag is `v0.7.0.dev1` (§5).
3. **`pyinaturalist` / `pyinaturalist-convert` are `rev = "main"` git sources** in the monorepo
   pyproject. `--locked` deploys pin them, but the next `uv lock` moves them. Recommend pinning the
   commits in the same round as the cutover.
   - **Decided and done**: `pyinaturalist` pinned to `0336b09`; the `pyinaturalist-convert` entry
     was inert and was removed (it resolves from PyPI).
4. **Where Apis/CuckooBee run for §2** (dev workspace + `~synrg` data is the recommendation), and
   whether §2 uses option A or B (B is worth the extra twenty minutes).
   - **Decided and done**: both - A on Apis and CuckooBee, then B (a restored production
     tarball) on Apis for `config-layer.toml`, all as `synrg` under `~synrg`; see §2.

## Explicitly not in scope

`redbot-setup restore` runbook change, pinned cog revisions in backups, the Apis intent alert,
third-party cog retirement (`docs/third-party-cogs.md`), `dronefly-doc` lock refresh. All are in
`dronefly-monorepo/docs/backlog.md` with their reasoning intact.
