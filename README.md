# dronefly-bots
Part of the Dronefly Project, developed and maintained by the Dronefly Project team.

Operations for the Dronefly bots: Red configurations, release checklists, backups, and host runbooks.

**Status: the code is pre-production; the bots are not.** The Dronefly repos have no
feature-complete release yet and no users beyond the project maintainers (no support
requests, and virtually no issues from anyone else), so commits go straight to `main` with
no PR step and changes may be disruptive. But the bots have many end users, and
"production" in this README means those bots running on the primary host, not a stable
release. Reach, as reported by
the operator on 2026-12-25:

| bot | servers | members | 0.7 scope |
|---|---|---|---|
| Dronefly | 71 | 8,355 | the focus; the only bot that has been through Discord's privileged-intents approval |
| SeedWasp | 54 | 5,481 | in scope, same cogs as Dronefly; merging it onto Dronefly is deferred until well after 0.7 and needs a bot that is *verified* by Discord |
| Polistes | 7 | 5,679 | best effort only |
| Dumbo | 7 | 4,524 | best effort only |
| Apis, CuckooBee | - | - | the project's own dev instances; almost no other use |

Back up before touching a live instance (`bin/backup_redbot`) and prove a release on Apis
or CuckooBee first.

**Two Discord gates, which are not the same thing** (the operator's account, 2026-12-25):

- **Verification** is Discord's bot verification: the bot must be team-maintained, and a
  verified bot can be on more than 100 servers. **None of our bots is verified.**
- **Privileged-intents approval** is triggered separately, by a bot reaching **10,000 or
  more users**, and **cannot be undone once triggered**. Dronefly and CuckooBee both crossed
  that line historically (neither may be over it now); Dronefly went through the review and
  CuckooBee deliberately did not apply. Every other bot is kept well below it on purpose,
  by watching these counts and limiting invites, so do not promote or publicly list them.

## Release checklists

Manual checks for what the automated suites cannot reach (real `settings.json`,
real guild permissions, real iNat responses, restarts). Run the one that matches
the release's blast radius:

```bash
bin/run_checklist checklists/config-layer.toml          # config/workspace changes
bin/run_checklist checklists/menus.toml                 # menu controls, persistence, reload
bin/run_checklist checklists/smoke.toml                 # routine dev releases
bin/run_checklist checklists/intents.toml               # optional privileged intents (needs CuckooBee)
bin/run_checklist checklists/cogs.toml                  # third-party cogs on the Red fork
bin/run_checklist --print checklists/config-layer.toml  # markdown, for a tracker
```

`bin/check_cogs <Instance>` is the automated half of `cogs.toml`: it imports every
Downloader-installed cog against the running fork and prints each cog's repo and exact commit.

Results are written to `reports/<name>-<UTC>.md` (gitignored; pass `--report` to
keep one). See [checklists/README.md](checklists/README.md) for the ground rules
and the "automate this next" backlog.

[docs/live-harness.md](docs/live-harness.md) is the parked plan for a bot-token driver
harness over the live gateway steps the checklists cannot lower into the suites.

## Hosting

Two hosts, and only one of them runs bots:

- **primary** - `bgpc` (Halifax). Runs all four instances from
  `/home/redbot/dronefly-monorepo` under `red@.service`, publishes daily backups to
  `hope.edennet` and the standby (`backup-redbot.timer` -> `bin/backup_redbot`, 04:00),
  and its `standby-publish.timer` runs `bin/publish_standby`
  every 10 minutes: the refs manifest plus each bot's checkpointed `workspace.db` go to
  `~/standby-sync` and are rsynced to the standby.
- **standby** - `atutuwej.wrweo.ca`. Cold: receives the tarballs and the bundle, runs
  nothing; its `standby-apply.timer` runs `bin/apply_standby` to put its checkouts, venv
  and workspace DBs on the bundle. Its readiness is measured, not assumed:

```bash
bin/check_standby                       # read-only audit, non-zero on any gap
bin/run_checklist checklists/failover.toml   # the runbook, if the primary is gone
```

The scheduled host jobs are systemd timers from `systemd/` (`docs/hosts.md`,
*Scheduled host jobs*): `dronefly-miner.timer` refreshes `taxa.db` daily on the primary
(its `ExecStartPost=` then runs `bin/refresh_taxa_db_copies`, which refreshes each
`inatcog` instance's `taxa-<Instance>.db` copy from the new master so running bots cut
over), `taxa-push.timer` pushes the built database and mirrors those copies on the
standby there (`bin/push_taxa_db`; the standby only stores it - its CPU and disk cannot
run a build), `check-standby.timer` audits the standby weekly on the primary,
`backup-redbot.timer` runs the 04:00 backup there, and `check-intents.timer` (dev host,
user unit) runs `bin/check_intents` daily against the Apis log. No crontab entries
remain on the bot hosts.

Shared team maintenance - the WireGuard overlay, one account and workspace per bot, the
containerised primary, and team access - is a parked plan:
[docs/team-operations.md](docs/team-operations.md).

On `bgpc`, `~/bin/backup_redbot` and `~/bin/restore_redbot` are **symlinks into this
checkout** (`~/dronefly-bots/bin/`), so `git -C ~/dronefly-bots pull` is the whole
deployment for them (the systemd units call the checkout scripts directly; the symlinks
are for manual runs); `~/bin/publish_standby` on `bgpc` and `~/bin/apply_standby` on the
standby are installed the same way, and their systemd user units are symlinked from
`systemd/` (`docs/hosts.md`, *The standby sync bundle*). Do not copy them into `~/bin` by
hand: that is how the installed backup script silently drifted ahead of the repo in
December 2026.

The standby sync pair has a suite beside the scripts, using the real workspace schema
from `dronefly.core.workspace.db`:

```bash
uv run --project ../dronefly-monorepo pytest -q tests     # from this checkout
```

### Routine restarts and the iNat check

Restarting production is quick enough to do unannounced: `systemctl restart red@<Bot>`
on the primary, or the bot's own `,restart` (exit 26, straight back, so it picks up new
code). The blip is seconds.

What the operator *does* announce is the other kind: operations known for certain to
take the bots offline for longer - those get a notice first, because the check below
cannot cover a gap people saw coming.

It is still the one moment a bot can fail to answer someone, so the habit is to check
for just that, on the iNaturalist Discord server where the bots are most used:

1. **Mark the bot conversations read** on the iNat server before restarting, so what is
   new since is visible afterwards.
2. **Restart from the Dronefly support server**: `,restart` (Dronefly) and `w,restart`
   (SeedWasp - its prefix is `w,`). The quick smoke test on the way back is `,t my
   birds` and `w,t my birds`.
3. **Check back on the iNat server** for anyone who tried a command during the blip and
   looked confused when it went unanswered. The restart was unannounced, so they have no
   way to know it was just a blip - a follow-up from the operator is the point of this
   step.

The other servers are not checked: the bots are in dozens of them, the blip is short, and
the operator has never heard anyone complain about one - if someone does, they know where
to find us (the support server). Even stacked (a deploy of both bots, the catch-up to a
new set), the whole procedure is a couple of minutes.

### Development instances (Apis, CuckooBee)

`bin/apis.sh` and `bin/cuckoobee.sh` run the two development instances in a console, not under
systemd. Both are one-line wrappers around `bin/run_dev_bot <Instance>`, which restarts Red when
it exits with its restart code (26) and prints where the instance logs. Like the backup scripts,
install them as symlinks so a `git pull` is the whole deployment:

```bash
ln -sf ~/work/dronefly-bots/bin/apis.sh ~/bin/apis.sh
ln -sf ~/work/dronefly-bots/bin/cuckoobee.sh ~/bin/cuckoobee.sh
```

Because of the wrapper, the owner commands work with no shell: `,restart` brings the bot straight
back (Red exits with 26 and the loop relaunches it, so a freshly pulled release is picked up), and
`,shutdown` ends the loop for good (exit code 0), after which you start it again with the script.

Their logs are Red's per-instance files, not the journal, so the optional-privileged-intent
warning is checked from them: `bin/check_intents` (exit 0 clear, 1 warning, 2 no log) reads
`~/.local/share/Red-DiscordBot/data/<Instance>/core/logs/{latest,previous}.log`, and
`check-intents.timer` runs it daily (docs/hosts.md, *Scheduled host jobs*).

They log to Red's own per-instance files, **not the journal**, so the checklists read
`~/.local/share/Red-DiscordBot/data/<Instance>/core/logs/latest.log` (this run only; Red rotates
it to `previous.log` on each start). The startup banner (`Red version`, `Ahead of upstream`) is
printed to the console only and never reaches those files.

`docs/hosts.md` records the verified state of both hosts,
the gaps a failover has to close, and how to keep the standby current.

## Project GitHub webhooks

Every Dronefly repository - plus the `Red-DiscordBot` fork - reports pushes, issues, pull
requests and workflow results to `#github-updates` in the support server through one
GitHub webhook, and `dronefly` and `dronefly-doc` also carry Read the Docs' trigger
webhook. [docs/github-webhooks.md](docs/github-webhooks.md) records the canonical event
set, the per-repository hooks and how to change them.

## Bot configurations

The cog lists below were checked against each instance's own `core/settings.json` (what it
loads) and `cogs/Downloader/settings.json` (what is installed, and at which commit) on
2026-12-25. The commits are in [Cog repos and commits](#cog-repos-and-commits). Anything
installed but **not loaded** is called out, because the two are easy to confuse.

Four instances run under `red@.service` on the primary: Dronefly, SeedWasp, Dumbo and
Polistes. Pickerel is configured but its service is disabled. Apis and CuckooBee are
development instances run from a console.

### Dronefly

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public:** no. Invites are on request only; the default answer to a request is
  permission to invite SeedWasp instead (see below), and only for a small server.
- **Purpose:** use naturalist-related infosystems: iNaturalist, eBird, etc.
- **Prefixes:** `,`

#### cogs

- **botstatus** repo: Dav-Cogs https://github.com/Dav-Git/Dav-Cogs
    - to persistently set the bot status: `,botstatus playing online ,help for help`
- **cleanup** core (requires Manage Messages permission)
- **commandstats** repo: Flare-Cogs https://github.com/flaree/Flare-Cogs
    - `,cmd` for usage counts (owner only)
    - `inatcog` dispatches `commandstats_action` events for automatic observer/taxon displays
      (autoobs and `.taxon.`); menu interactions are Discord components, not counted reactions
- **downloader** core
- **ebirdcog** repo: Dronefly https://github.com/dronefly-garden/dronefly
    - discontinued, kept frozen
- **embedutils** repo: AAA3A-cogs https://github.com/AAA3A-AAA3A/AAA3A-cogs
    - `,embed list True` lists the global stored embeds; `,embed post True <name>` posts one
    - `bonapkey` and `mapkey` are global stored embeds holding the keys for bonap and iNat
      maps; the `,bonapkey` and `,mapkey` commands are global tags that run
      `embed post True bonapkey` and `embed post True mapkey`
    - this replaced Phen's embedutils (`,embed global list`, `,embed show`)
- **extendedmodlog** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
    - shunt command logging to a specific mods-only channel
- **fifo** repo: Fox-V3 https://github.com/Bobloy/Fox-V3
    - installed from upstream `master`. It used to be my PR supporting Red 3.5, which upstream
      merged in June 2023 (Bobloy/Fox-V3#211), so the PR branch is no longer needed
    - on selected servers to schedule detailed `,ebird hybrids` command execution in a specific channel for a specific location
- **inatcog** repo: Dronefly https://github.com/dronefly-garden/dronefly
    - loaded from the checkout at `/home/redbot/dronefly`, which is one of Red's cog paths; it
      is not installed by Downloader
    - configured by:
        - admins: `,inat set`
        - member managers: `,user add`
        - any user registered by a member manager: `,place add`, `,project add`
        - any registered user (self-registered *or* mod-registered): `,user set`
- **modlog** core
- **permissions** core
- **retrigger** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
    - experimental retrigger `,tbird` executes both the `,t` command and `,xcsp` on the same taxon query
- **rss** repo: aikaterna-cogs https://github.com/aikaterna/aikaterna-cogs
    - can be used to subscribe to user and project journals
    - e.g.
        - `,rss add benarmstrong #bot-testing https://www.inaturalist.org/journal/benarmstrong.atom`
        - `,rss add fly-guide #bot-testing https://www.inaturalist.org/projects/flies-of-the-us-and-canada/journal.atom`
    - `,rss list` to list configuration
- **rssnotifier** repo: JackCogs https://github.com/Jackenmen/JackCogs
    - can be used to ping a specific role when a feed is updated, e.g.
        - `,rssnotifier addroles fly-guide #bot-testing FliNat`
- **say** repo: Laggrons-Dumb-Cogs https://github.com/laggron42/Laggrons-Dumb-Cogs
    - installed from the `v3` branch (not `dpy2.0`, as this README used to say)
    - can be used to make Dronefly "speak" in another channel, e.g.
        - `,say #chat Feed me.`
- **serverstats** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
    - bot and server statistics, e.g. `,botstats`
- **tags** repo: Seina-cogs https://github.com/japandotorg/Seina-Cogs
    - `,tags` to show all tags
    - see: https://dronefly.readthedocs.io/en/latest/guide_for_participants.html#dronefly-custom-commands
- **timezone** repo: aikaterna-cogs https://github.com/aikaterna/aikaterna-cogs
    - `,time me` to show or set your time zone; `,time compare <user>` to compare with theirs
- **welcome** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
    - see `,help welcomeset` for help setting up

The `vex-cogs` repo, which was configured but owned no installed cog, was removed from
Dronefly and SeedWasp on 2026-12-29.

**Privileged-intent dependencies of these cogs** are recorded in
[docs/third-party-cogs.md](docs/third-party-cogs.md): `retrigger` requires Guild Members +
Message Content and `welcome` requires Guild Members to load; `extendedmodlog`,
`embedutils` and `serverstats` use them optionally. `inatcog`'s own intents remain optional
(see its notices and `checklists/intents.toml`).

### SeedWasp

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public:** no
- **Purpose:** the second Dronefly bot (54 servers, 5,481 members). It began as the test
  instance for the Red 3.5 / discord.py 2.0 migration and now carries the same cogs as
  Dronefly for the servers that invited it. Merging it onto Dronefly is deferred until well
  after 0.7 and needs a bot that is verified by Discord first (none of ours is); invites are
  limited so it stays well below 10,000 users, the point at which the irreversible
  privileged-intents review is triggered. It is where new servers go: when someone asks to add
  Dronefly, the default is permission to invite SeedWasp only, and only for a small server,
  checked by hand against per-server stats logged to a mods-only channel in the Dronefly
  support server. That policy and gradual attrition from Dronefly keep both server counts low
  enough that a merge is not urgent.
- **Prefixes:** `w,`

See https://github.com/dronefly-garden/dronefly-bots/issues/1 for the history of bringing SeedWasp to a state where it uses everything that Dronefly does, with all of it supported on discord.py 2.0.

#### cogs

- the same cogs from the same repos as Dronefly, with these differences:
    - **say** is installed but **not loaded**
    - additionally **wikipedia** repo: PCXCogs https://github.com/PhasecoreX/PCXCogs (a perk for
      servers that have invited this instance instead of Dronefly; see Dumbo's cogs for details)
    - the shared repos are at Dronefly's commits since the 2026-12-27 alignment, except that
      `embedutils` has moved to AAA3A-cogs `fdd894de` (2026-12-29) and `ebirdcog` to Dronefly
      `ae1064ef`; its `wikipedia` is PCXCogs `f0601ebf` (see the table below)

### Dumbo

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public:** no
- **Purpose:** general
- **Prefixes:** `-`

#### cogs

- cogs shared with Dronefly or SeedWasp, from the same repos at the same commits (since the
  2026-12-27 alignment; `embedutils` moved to AAA3A-cogs `fdd894de` on 2026-12-29):
  `botstatus cleanup commandstats downloader embedutils extendedmodlog`
  `fifo modlog permissions retrigger say serverstats tags timezone`
- plus additional cogs listed below
- **aiart** repo: kaogurai-cogs https://github.com/kaogurai/cogs
    - whole cog is disabled by default
    - currently in evaluation on one server, on which many commands are disabled because they didn't produce useful results, or else produced largely nsfw images
- **calculator** repo: AAA3A-cogs https://github.com/AAA3A-AAA3A/AAA3A-cogs
    - `-calculate` (alias `-calc`) to perform basic math calculations
    - replaced `simplecalculator` from phen-cogs
- **converters** repo: predacogs https://github.com/PredaaA/predacogs
    - numerous conversions provided via `-conv` command, e.g.
        - `-conv c f 0` to convert 0C to 32F
        - `-conv c f 32` to convert 32F to 0C
- **dictionary** repo: AAA3A-cogs https://github.com/AAA3A-AAA3A/AAA3A-cogs
    - `-dictionary` (alias `-define`) command providing basic dictionary lookup
    - replaced `dictionary` from aikaterna-cogs
- **editor** repo: Toxic-Cogs https://github.com/NeuroAssassin/Toxic-Cogs
    - `-editmessage` command to edit a message the bot sent
- **firstmessage** repo: Fox-V3 https://github.com/Bobloy/Fox-V3
    - installed from upstream `master`; my Red 3.5 PR was merged in 2023
- **general** core
    - various toy or useful commands
    - `-help General` for a list of all commands
- **randimals** repo: tmerc-cogs https://github.com/tmercswims/tmerc-cogs
    - various random animal images
    - `-help Randimals` for a list of all commands
- **remindme** repo: PCXCogs https://github.com/PhasecoreX/PCXCogs
    - `-remindme` to send user a reminder relative to the current time
- **seen** repo: aikaterna-cogs https://github.com/aikaterna/aikaterna-cogs
    - `-seen <user>` to report when they were last seen in chat
- **starboard** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
- **timestamps** repo: kreusada-cogs https://github.com/Kreusada/Kreusada-Cogs
    - `-timestamp` (alias `-timestamps`) to produce a Discord timestamp
- **trivia** core
    - set up on `#trivia` channel in iNat Discord server; instructions are pinned
- **weather** — discontinued and uninstalled 2026-12-29. It was a Trusty-cogs cog
  (`-weather`, alias `-we`, for openweathermap.org) whose API key had stopped working
  some time before; nobody used it, so it was dropped rather than repaired.
- **wikipedia** repo: PCXCogs https://github.com/PhasecoreX/PCXCogs
    - `-wiki` to perform Wikipedia.org lookups
- **wdict** repo: SyntheticBee-cogs https://github.com/synrg/SyntheticBee-cogs
    - installed but **not loaded**

### Pickerel

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public: no**
- **Purpose:** audio
- **Prefixes:** `$`
- **Service:** configured, but `red@Pickerel.service` is disabled and not running

#### cogs

- **audio** core
- **botstatus** repo: Dav-Cogs https://github.com/Dav-Git/Dav-Cogs
    - at `049790c3`, not the `2ad84c8d` the other bots run
- **downloader** core
- **permissions** core

### Polistes

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public: no**
- **Purpose:** admin
- **Prefixes:** `;`

#### cogs

- apart from the standard cogs the other bots also have (`cleanup`, `downloader`, `modlog`,
  `permissions`), the special-purpose admin bot cogs below
- **admin** core
    - various commands for server administration
    - `;help Admin` to list them all
- **defender** repo: x26-Cogs https://github.com/Twentysix26/x26-Cogs
    - automod features and advanced moderation tools for staff and trusted users
- **deleter** repo: Toxic-Cogs https://github.com/NeuroAssassin/Toxic-Cogs
    - `;deleter channel` to set a channel's automatic message deletion period
    - automatically deletes old messages in modlog channels and trivia so the server doesn't accumulate a large number of transient messages with low or negative value to retain
    - each channel has the retention period stated in the channel description
- **editor** repo: Toxic-Cogs https://github.com/NeuroAssassin/Toxic-Cogs
- **extendedmodlog** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
- **lockdown** repo: palmtree5-cogs https://github.com/palmtree5/palmtree5-cogs (branch `redv3-rewrites`)
    - `;lockdown` to implement server lockdown - see Mod guide document for details (private Google doc)
- **mod** core
    - various commands for server moderation, including `;slowmode`
    - `;help Mod` to list them all
- **retrigger** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
- **roletools** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
    - make roles sticky, create dropdown and button menus
    - `;help RoleTools` to list all commands
- **roleutils** repo: Seina-cogs https://github.com/japandotorg/Seina-Cogs
    - commands to create reaction role menus, etc.
    - on iNat server, `roletools` cog is now preferred
    - `;help RoleUtils` to list all commands
- **seen** repo: AAA3A-cogs https://github.com/AAA3A-AAA3A/AAA3A-cogs
- **serverstats** repo: Trusty-cogs https://github.com/TrustyJAID/Trusty-cogs/
- **tags** repo: Seina-cogs https://github.com/japandotorg/Seina-Cogs
- **warnings** core
    - `;warn` to warn a user
    - other commands to view & maintain a warnings list, as well as perform automatic actions
    - `;help Warnings` to list them all
- the `slowmode` cog from palmtree5-cogs (`;toggleslow`) is **no longer installed**: core `mod`
  now provides `;slowmode`

### Apis

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public:** no
- **Purpose:** release checks. A development instance with almost no use by anyone but the
  operator; its config was probably copied from CuckooBee at some point and manually aligned
  with it.
- **Prefixes:** `a.`
- **Run from:** a console via `bin/apis.sh`, not systemd (see above)

- A small instance running `inatcog` and whatever else a release needs to check, present
  only on the Dronefly support & dev server. Staying small is the point: below 10,000 users
  the optional privileged intents (`Guild Members`, `Message Content`) are available without
  the privileged-intent review, which is irreversible once triggered.
- The release checklists in [checklists/](checklists/) target it: `config-layer.toml`,
  `menus.toml`, `smoke.toml`, `cogs.toml` and the enabled half of `intents.toml`.

#### cogs

- loaded: **botstatus**, **commandstats**, **embedutils**, **retrigger**, **serverstats**
  and **tags** (the same repos as Dronefly), plus core `downloader`, `mod` and `permissions`,
  and `inatcog` and `ebirdcog`
- since the `cogs.toml` pre-flight on 2026-12-27 it also has the rest of Dronefly's third-party
  cogs - **extendedmodlog**, **fifo**, **rss**, **rssnotifier**, **say**, **timezone** and
  **welcome** - installed and loaded, from four extra repos (`aikaterna-cogs`, `Fox-V3`,
  `JackCogs`, `Laggrons-Dumb-Cogs`). The checklist's cleanup step was deliberately not run:
  **Apis is left ready for further tests** with the full Dronefly cog set
- its Downloader commits match Dronefly's since the 2026-12-27 alignment; see the table below

### CuckooBee

- **Operator:** `@SyntheticBee` on Discord (GitHub: @synrg)
- **Public: no**
- **Purpose:** development. The project's dev bot, and the only dev instance for most of its
  history; occasionally shown to the Red and Red cog developer communities, and otherwise used
  by nobody else.
- **Prefixes:** `c.` (DMs only: with no Message Content intent, in a server it hears only
  messages that mention it, e.g. `@CuckooBee ping`)
- **Run from:** a console via `bin/cuckoobee.sh`, not systemd

#### cogs

- loaded: the same six as Apis (**botstatus**, **commandstats**, **embedutils**, **retrigger**,
  **serverstats**, **tags**), plus core `downloader`, `mod` and `permissions`, `inatcog`
  and `ebirdcog`
- installed but **not loaded**: **calculator**, **extendedmodlog**, **fifo** and **sync**.
  This is **cruft from years of development, not deliberate configuration**: the Downloader
  records for `extendedmodlog` (`Trusty-cogs-dpy2`), `sync` (`fluffycogs-dpy2`) and `ebirdcog`
  (`Quaggagriff`) name repos that are no longer configured, and `ebirdcog` is loaded from the
  cog path anyway. Do not treat any of it as a design or a reference
- misc. others as needed to do development for each of the bots above
- its application **cannot** have the optional privileged intents (`Guild Members`,
  `Message Content`): it historically crossed the 10,000-user line (through Red's support
  server), which triggered Discord's privileged-intent review, and that review was
  deliberately not applied for. That makes it the permanent live test bed for
  `inatcog`'s graceful degradation when the intents are absent - see
  [checklists/intents.toml](checklists/intents.toml).

## Cog repos and commits

Red's backup holds no cog code (`create_backup` excludes `CogManager/cogs` and `RepoManager/repos`
and records only each repo's url and branch), so **this table is the only record of what is
installed.** Nothing is pinned in Downloader on any instance, so `[p]cog update` moves them all.
To restore a cog at a known commit: `[p]repo add <name> <url> <branch>`, then
`[p]cog installversion <repo> <commit> <cog>`.

It is generated from Downloader's own records. Regenerate it with:

```bash
REDBOT_CONFIG=/home/redbot/.config/Red-DiscordBot/config.json \
  uv run --project ~/work/dronefly-monorepo python bin/check_cogs <Instance> | grep '<-'
```

| repo (branch) | cogs | Dronefly | SeedWasp | Dumbo | Polistes | Pickerel | Apis | CuckooBee |
|---|---|---|---|---|---|---|---|---|
| [AAA3A-cogs](https://github.com/AAA3A-AAA3A/AAA3A-cogs) (`main`) | embedutils, calculator, dictionary, seen | `49a6021a` | `fdd894de` | `fdd894de` | `49a6021a` | | `49a6021a` | `49a6021a` |
| [aikaterna-cogs](https://github.com/aikaterna/aikaterna-cogs) (`v3`) | rss, timezone, seen | `fb5f7c3a` | `fb5f7c3a` | `fb5f7c3a` | | | `fb5f7c3a` | |
| [Dav-Cogs](https://github.com/Dav-Git/Dav-Cogs) (`master`) | botstatus | `2ad84c8d` | `2ad84c8d` | `2ad84c8d` | | `049790c3` | `2ad84c8d` | `2ad84c8d` |
| [Dronefly](https://github.com/dronefly-garden/dronefly) (`main`) | ebirdcog | `c40bda53` | `ae1064ef` | | | | | |
| [Flare-Cogs](https://github.com/flaree/Flare-Cogs) (`master`) | commandstats | `d51525d3` | `d51525d3` | `d51525d3` | | | `d51525d3` | `d51525d3` |
| [Fox-V3](https://github.com/Bobloy/Fox-V3) (`master`) | fifo, firstmessage | `93165023` | `93165023` | `93165023` | | | `93165023` | `93165023` (not loaded) |
| [JackCogs](https://github.com/Jackenmen/JackCogs) (`v3`) | rssnotifier | `61a5fff6` | `61a5fff6` | | | | `61a5fff6` | |
| [Laggrons-Dumb-Cogs](https://github.com/laggron42/Laggrons-Dumb-Cogs) (`v3`) | say | `acdc1778` | `acdc1778` (not loaded) | `acdc1778` | | | `acdc1778` | |
| [PCXCogs](https://github.com/PhasecoreX/PCXCogs) (`master`) | wikipedia, remindme | | `f0601ebf` | `f0601ebf` | | | | |
| [Seina-cogs](https://github.com/japandotorg/Seina-Cogs) (`main`) | tags, roleutils | `75e15516` | `75e15516` | `75e15516` | `75e15516` | | `75e15516` | `75e15516` |
| [Trusty-cogs](https://github.com/TrustyJAID/Trusty-cogs/) (`master`) | extendedmodlog, retrigger, serverstats, welcome, roletools, starboard | `596f3c9c` | `596f3c9c` | `596f3c9c` | `596f3c9c` | | `596f3c9c` | `596f3c9c` (`retrigger` still `3fcb26a2`) |
| [Toxic-Cogs](https://github.com/NeuroAssassin/Toxic-Cogs) (`master`) | editor, deleter | | | `6ad4ec4a` | `6ad4ec4a` | | | |
| [x26-Cogs](https://github.com/Twentysix26/x26-Cogs) (`master`) | defender | | | | `aa6b8bb7` | | | |
| [palmtree5-cogs](https://github.com/palmtree5/palmtree5-cogs) (`redv3-rewrites`) | lockdown | | | | `9830fc31` | | | |
| [kaogurai-cogs](https://github.com/kaogurai/cogs) (`master`) | aiart | | | `deefe187` | | | | |
| [kreusada-cogs](https://github.com/Kreusada/Kreusada-Cogs) (`master`) | timestamps | | | `41ef0e40` | | | | |
| [predacogs](https://github.com/PredaaA/predacogs) (`master`) | converters | | | `6ecdb8ac` | | | | |
| [tmerc-cogs](https://github.com/tmercswims/tmerc-cogs) (`v3`) | randimals | | | `b3a9ab5e` | | | | |
| [SyntheticBee-cogs](https://github.com/synrg/SyntheticBee-cogs) (`main`) | wdict (not loaded) | | | `d82514ea` | | | | |

Apis and CuckooBee are the project's own instances (see their sections), and their
Downloader records carry years of cruft that is deliberately left out of the table: on
CuckooBee, `extendedmodlog` from `Trusty-cogs-dpy2` (`3d61b256`), `sync` from
`fluffycogs-dpy2` (`669c2a5a`) and `ebirdcog` from `Quaggagriff`, none of which is a
configured repo any more. `inatcog` is the one cog that does not go through Downloader: it loads
from the cog path (`/home/redbot/dronefly` in production). `ebirdcog` is also on that path, but
Dronefly and SeedWasp have it installed through Downloader from the `Dronefly` repo, which is
why it appears in the table at that repo's commit. **Dronefly's column is the reference**; the
dev columns just show what was last updated there.

The commits are current as of 2026-12-29: the 2026-12-27 pass aligned all six instances to
the repo heads (`[p]repo update` + `[p]cog update`; nothing is pinned, so any later update
moves them again) -
Dumbo and Polistes in a later pass that day, after their 0.7 restarts reported out-of-date
cogs (their rows were on the 2026-11-03 records: Trusty-cogs `d4b5b231`, AAA3A-cogs `a7e2518e`,
PCXCogs `abc3c496`). CuckooBee's `retrigger` is older still - the `Trusty-cogs-dpy2` record
`3fcb26a2` noted above.
On 2026-12-28 Dumbo and SeedWasp briefly moved `wikipedia` to a fork (`PCXCogs-synrg`,
branch `dronefly/3.5`) after the cog broke on the Red fork (see
`docs/third-party-cogs.md`); upstream fixed it the same day (`f0601eb`), so both
instances are back on upstream PCXCogs at `f0601ebf` and the fork branch is deleted.
On 2026-12-29 Dumbo and SeedWasp moved `AAA3A-cogs` to `fdd894de` and SeedWasp's
`ebirdcog` to `ae1064ef` (Dronefly was left where it was); Dumbo's `weather` was
uninstalled the same day, as it had been discontinued. The `vex-cogs` repo, which owned no
installed cog, was removed from Dronefly and SeedWasp on 2026-12-29.
