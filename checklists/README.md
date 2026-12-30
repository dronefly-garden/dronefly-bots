# Manual release checklists

Small, opinionated checklists for the things our test suites *cannot* reach, run
by a human against a live bot.

## Why these exist

The suites cover domain logic: settings precedence, alias CRUD, profile
formatting, `member_event` derivation, TOML/JSON round-trips, menu state
snapshots and session hooks, the migration cookie, per-instance isolation and DB
path wiring — all against synthetic fixtures.

The long-term plan is to keep pushing behaviour down into those layers so the
manual surface shrinks. Until then, a human has to confirm the seams:

- the **real `settings.json`** of a real instance (not a fixture),
- **real guild roles, permissions and Discord membership**,
- **real iNat responses** (the member badge),
- **surviving a real process restart**,
- **upgrade/cutover behaviour** against a populated DB.

That is the admission test for a step. If automation can prove it, it does not
belong here.

## Which checklist when

| checklist | when | time |
|---|---|---|
| `config-layer.toml` | any release touching `inatcog` store/workspace, `dronefly-core` workspace, or the Red `settings.json` import | 30-40 min |
| `menus.toml` | any release touching command menus, `inatcog/menu_sessions.py`, `dronefly-discord/menus.py`, or the workspace `menu_sessions` table | 15-25 min + optional soak |
| `smoke.toml` | routine dev releases that do not touch the config layer | 5-10 min |
| `intents.toml` | any release touching `inatcog/info.json`, `inatcog/intents.py`, or the autoobs / dot_taxon / user-list notices | 10 min |
| `cogs.toml` | after any Red fork rebase or Python/aiohttp bump, and before enabling a third-party cog on Dronefly; start with `bin/check_cogs <Instance>` | 20-30 min + a day of soak |
| `failover.toml` | the primary host is gone and the bots must run on the standby | 35-50 min |

The full set is not expected for every dev release. Pick by blast radius.

## Running one

```bash
bin/run_checklist checklists/config-layer.toml        # interactive walk
bin/run_checklist --print checklists/config-layer.toml  # markdown, for an issue
bin/run_checklist --only migration --only events checklists/config-layer.toml
```

While walking you answer `p`/`f`/`s` for pass/fail/skip, `n` to attach a note,
`q` to stop. A report is written to `reports/<name>-<UTC>.md` — attach it to the
release or paste the summary into the PR. Exit status is non-zero if anything
failed, so it can gate a release in a script.

`--print` (or piping, i.e. non-tty stdin) emits the checklist as markdown
instead, which is handy for pasting into a tracker.

## Ground rules

- **Test on Apis** (or your own test instance - substitute its name in the shell
  paths and its command prefix), in a guild you can break, and take a backup first.
  The exception is `intents.toml`: privileged intents are approved per Discord
  *application*, so the degraded paths need an application that does not have them.
  That is **CuckooBee**, and it is permanent rather than a choice: it historically
  crossed the 10,000-user line (through Red's support server), which triggers Discord's
  privileged-intent review, and that review was deliberately never applied for. Its
  `Guild Members` and `Message Content` stay off, so the absent-intent paths get live
  coverage for free. Apis, the small release-check instance, has both.
- **Apis and CuckooBee are console instances, not systemd units.** They run from
  `bin/apis.sh` and `bin/cuckoobee.sh` and log to
  `~/.local/share/Red-DiscordBot/data/<Instance>/core/logs/latest.log` (this run only;
  `previous.log` is the run before), so their steps grep those files, never `journalctl`.
  Only `failover.toml` uses `journalctl`, because production runs under `red@.service`.
  The startup banner is console-only and is not in the logs; check the fork from the
  environment instead (see `smoke.fork`).
- **CuckooBee only hears messages that mention it.** With no Message Content intent,
  Discord delivers message text to it only in a DM or when the message mentions it, so in a
  server every CuckooBee command is `@CuckooBee <command>` (its `c.` prefix works only in a
  DM), even for the bot's owner. Never mention it in a step that must prove it ignores
  ordinary messages.
- **Restart and shutdown are Discord commands on those instances.** The wrapper relaunches
  Red on `,restart` (exit 26) and stops for good on `,shutdown`, so a restart step is
  `discord: ,restart` (typed with the instance's prefix; on CuckooBee, `@CuckooBee restart`,
  see below) and never needs a shell. Use
  `,shutdown` only when the step needs the bot *down* (editing its DB, for example), then
  start it again with its script.
- **Snapshot before, compare after.** Every parity step compares against the
  output captured in pre-flight; without the snapshot the step is meaningless.
- **Permission steps clear the granting setting first, and say who the account
  is.** A stray `manage_places_role` (or `manage_projects_role` /
  `manage_users_role`) left in a dev instance's DB grants the permission to
  anyone holding that role, independently of membership; and with no role set,
  `known_in` users are trusted for places/projects by design (never users).
  Before testing denial, clear the associated role settings (`,inat set
  manage_places_role none`, ...) and state whether the test account is an
  admin/owner, a full member, known in this server, or a role holder. That
  combination is what made `permissions.denied` fail on Apis on 2026-12-26.
- **`f` means stop and report.** A failed config-layer step is a data-integrity
  signal, not a cosmetic one.
- **If a step fails, add the automated test that would have caught it** — then
  delete or narrow the step. Checklists are a backlog for automation, not a
  permanent tax.
- **If a step was skipped for two releases because it never catches anything,
  delete it.**

## What to automate next (in rough value order)

1. **Real `settings.json` fixtures.** Capture (and scrub ids from) the
   production INatCog `settings.json` for each instance and replay it through
   `build_from_red_settings_json` + `apply_bundle`. That turns the parity step
   into an assertion.
2. **Command-handler harness.** Invoke command callbacks directly with a fake
   `commands.Context` (`cog.user_add.callback(cog, ctx, …)`) to cover dispatch.
   The capability policy and its resolvers are unit-tested in
   `dronefly-core` (`permissions_test.py`), and the bot's `_can_manage` role,
   member, known-in and stale-role cases in `inatcog/tests/test_checks.py`;
   what stays manual is live guild role wiring and the real `known_in`
   membership path.
3. **Recorded iNat authority.** Use canned project/observed-by responses
   (pytest-recording or a stub `INatAPI`) so `is_member()` and the badge embed
   become unit-testable end to end.
4. **Restart persistence.** Open, close and reopen the same DB file around a
   write; that is the mechanical part of "survives a restart". The live process,
   gateway and message side stays in `menus.toml` and `smoke.toml`.
5. **Failure paths.** `SchemaVersionError` and the `CheckFailure` surface are
   already unit-tested; wire them into the harness so the optional section 6
   steps can be retired.
6. **Intents.** Already as automated as it can get: `inatcog/tests/test_intents.py`
   covers the notice wording, the startup warnings and the help notes, and
   `test_info_json.py` validates the declaration with Red's own validator. What
   stays manual in `intents.toml` is gateway behaviour (message text never
   arriving, a partial member cache) and the `,mydata 3rdparty` rendering -
   none of which can be faked in-process.
7. **Live gateway harness.** A separate bot-token driver bot that types prefix commands
   in a test guild, reads the target bot's replies and components via the gateway, and
   restarts the console instances - the layer above this list, for the seams lowering
   cannot reach (`smoke.toml`, absent-intent silence, command-driven `config-layer.toml`
   steps, menu posting and restart persistence). It replaces checklist steps rather than
   moving logic into the suites; not for component clicks (covered in-process) and not
   user-account automation. Parked plan: `../docs/live-harness.md`.

## Writing a new checklist

TOML, parsed with stdlib `tomllib` (Python 3.11+). Structure:

```toml
name = "short-id"          # report filename
title = "..."
bot = "Apis"
estimate = "..."
release = "when to run this"
why = """Why these steps cannot be automated."""

[[preflight]]
title = "..."
command = "shell: ..."     # or "discord: ,user ..."
expect = "..."

[[section]]
id = "unique-section-id"   # used by --only
title = "1. ..."
why = """Optional rationale for the section."""

[[section.step]]
id = "unique.step-id"
title = "What the human should conclude"
setup = "Optional precondition"
command = "discord: ,command args"
expect = "The observable result to verify before ticking the box"
why_manual = "Why automation cannot cover this"
optional = true            # optional steps are labelled but still recorded
cleanup = "How to undo the change the step made"
```

Keep steps outcome-shaped ("badge disappears after removal"), not
mechanism-shaped ("click the thing"). If a step needs more than one sentence of
setup, it is probably two steps or a missing automated test.
