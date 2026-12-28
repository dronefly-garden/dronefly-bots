# Plan: shed third-party Red cogs

Status: **compatibility testing in place** (2026-12-25); retirement work still parked.
This is a downstream consequence of running our own Red fork; it is not part of the
current release. The fork-compatibility half is now automated and checklisted (see
*Fork-compatibility risk*); the shedding itself has not started.

## Why

We now run `dronefly-garden/Red-DiscordBot@dronefly/3.5` so we are no longer bound to Red's
`==` pins or its Python floor. That freedom has a cost: **we also stop tracking
whatever Red 3.6 does to keep third-party cogs working**, and our fork already
moves parts of the runtime underneath them (Python 3.11-3.14 support, aiohttp
3.14, lifted `<3.10` cap, rich 15, textual 8). Every third-party cog is now an untested dependency of
ours, installed by Downloader into a directory Red's backup excludes
(`CogManager/cogs`) - so it is also the part of the deployment we cannot restore
without reinstalling.

Goal: **as few third-party cog dependencies as possible**, so that "Dronefly on
Red" has a small, known surface and the eventual move to Bombus/d.py is simpler.

## Scope: which bots, and how much effort

(Reach figures are the operator's, reported 2026-12-25; re-ask before quoting them.)

| bot | reach | place in this plan |
|---|---|---|
| Dronefly | 71 servers, 8,355 members; the only bot that has been through privileged-intents approval | the focus: every third-party cog it loads is in scope |
| SeedWasp | 54 servers, 5,481 members | in scope, same cogs as Dronefly; merging it onto Dronefly is deferred until well after 0.7 and needs a bot that is *verified* by Discord (none of ours is) |
| Dumbo | 7 servers, 4,524 members | **best effort only** for 0.7. A possible home for tasks moved off Dronefly/SeedWasp later, but moving one there is real work on a bot with real users, not a free option |
| Polistes | 7 servers, 5,679 members | same: best effort only for 0.7 |
| Apis, CuckooBee | the project maintainers, plus the occasional demo to Red cog developers | test beds, not deployments to preserve; their config is years of accumulated cruft |

Cogs that exist only on Dumbo or Polistes (aiart, converters, defender, lockdown, ...) are
**not** part of the shedding plan. They are checked for fork compatibility (`check_cogs`
imports them all) because breakage there reaches thousands of people, but not redesigned.

## Decision tree (apply in this order)

For each loaded third-party cog:

1. **Can we simply stop using it** - nobody uses it, or it is broken? → drop.
2. **Can it live on a different instance?** (e.g. Dumbo, the general-purpose bot).
   Very few Dronefly/SeedWasp servers need it → sunset it with an announcement and
   a discontinuation date. Dumbo and Polistes only get best-effort work for 0.7, so this
   branch is for after the release unless the move is trivial.
3. **Can a core Red cog replace it?** (e.g. the modlog bolt-ons we barely watch on
   Dronefly-enabled bots) → swap to core, then drop the third-party one.
4. **Can we inline it into Dronefly**, or ship our own d.py/Red-compatible cog we
   keep using while we work towards independence from Red? → own it.
5. **Last resort: fork the cog and carry a patch.** Only for a cog we still need, that
   broke on the fork, and that none of 1-4 can replace. A forked cog is a repo we then
   own: pin it by commit, record the upstream issue/PR if one exists, keep the patch as
   small as `Red-DiscordBot/DRONEFLY-PATCHES.md` keeps ours (rebase, do not merge; drop it
   when upstream fixes it), and give it a row in *Forked cogs* below. `wikipedia` is the
   first one (2026-12-28, see below); `fifo` used to be one (our Red 3.5 PR branch of
   Fox-V3) until upstream merged the PR in 2023, which is the outcome to aim for - send
   the fix upstream.

Anything that survives all five is a deliberate, documented exception.

## Inventory: loaded on Dronefly (per `dronefly-bots/README.md`)

| cog | repo | what we use it for | tentative disposition |
|---|---|---|---|
| **tags** | Seina-cogs (docs say phen-cogs) | `,tags`; documented for participants as custom commands | **inline** - strongly attached. Long term: depend on TagScript alone and use it in our own commands (cleaner once we are on pure d.py/Bombus). Cover command chains in the same work; that also retires `retrigger` |
| **welcome** | Trusty-cogs | `,help welcomeset`; arrival messages | **keep if it stays working** - mild attachment; first candidate to check against the fork |
| rss | aikaterna-cogs | journal/project Atom feeds | **move to Dumbo** + sunset notice |
| rssnotifier | JackCogs | ping a role when a feed updates | **move to Dumbo** + sunset notice (pairs with rss) |
| modlog | core | - | already core; keep |
| extendedmodlog | Trusty-cogs | shunt command logging to a mods-only channel | **drop or replace with core modlog** - we barely watch it |
| botstatus | Dav-Cogs | `,botstatus playing online ...` | **inline** - our own status handling |
| commandstats | Flare-Cogs | `,cmd` usage counts (owner only) | **inline** - collect our own command stats; see the `dronefly-monorepo/docs/backlog.md` entry on a stats module of our own |
| serverstats | Trusty-cogs | counts reaction-button events our cog emits | **inline** - same stats story as commandstats |
| say | Laggrons-Dumb-Cogs | `,say #chan text`; installed from the `v3` branch | **inline or move to Dumbo** - trivial to own |
| fifo | Fox-V3 | scheduled `,ebird hybrids` runs per channel/location; installed from upstream `master` (our Red 3.5 PR was merged in 2023) | **sunset with ebirdcog** - see *ebird retirement instance* below |
| retrigger | Trusty-cogs | experimental `,tbird` = `,t` + `,xcsp` | **inline with tags** - it is auxiliary to `tags`: `,tbird` is a command chain (`t` then `xcsp` on the same taxon query). Native TagScript support in Dronefly (the `tags` inlining) can handle command chains too, retiring both cogs at once (noted 2026-12-27) |
| embedutils | AAA3A-cogs (docs say phen-cogs) | stored global embeds for `bonapkey`, `mapkey`: `embed list True` / `embed post True <name>` in the installed cog | **inline or drop** - we generate embeds already; fix the docs' syntax either way |
| timezone | aikaterna-cogs | `,time me` / `,time compare` | **move to Dumbo** or inline if used on Dronefly servers |

Every other cog on Dronefly is core Red and out of scope for this plan. The
*installed* repo list is wider than this (AAA3A, Seina, vex, ...): configured
repos are not evidence of use, so prune repos that own no loaded cog.

## Forked cogs

| cog | upstream | fork branch | patch | upstream status |
|---|---|---|---|---|
| `wikipedia` (Dumbo, SeedWasp) | [PhasecoreX/PCXCogs](https://github.com/PhasecoreX/PCXCogs) | [synrg/PCXCogs `dronefly/3.5`](https://github.com/synrg/PCXCogs/tree/dronefly/3.5) | User-Agent must include a contact URL for Wikimedia; see the fork's `DRONEFLY-PATCHES.md` | not sent as a PR; report in PhasecoreX's support channel |

`wikipedia` broke on the Red fork without any change to the cog: aiohttp 3.14.5 sets
ALPN `http/1.1` in its default SSL context, and Wikimedia's CDN then blocks the cog's
`Red-DiscordBot/<version>` User-Agent (no contact information, against the Wikimedia
User-Agent policy) with an HTML 403 robot-policy page. The cog calls `res.json()` on it
and raises `ContentTypeError`. The patch adds the project URL to the User-Agent. The
breakage is being reported in PhasecoreX's support channel rather than sent as a PR,
since a compliant User-Agent has to carry the operator's contact information. Dumbo
and SeedWasp run the same interpreter and venv, so both are affected; install
`wikipedia` from the fork's `dronefly/3.5` branch until the fix is upstream. `remindme`
needs no patch and stays on upstream PCXCogs. Downloader refuses to install a cog name
from a second repo while it is installed from the first (`name_already_used`), so
uninstall `wikipedia` from upstream PCXCogs before installing it from the fork, or move
both cogs to the fork and drop the upstream repo.

## ebird retirement instance

`fifo` exists **only** to schedule `,ebird hybrids` for the ebird use case, and
`ebirdcog` is explicitly discontinued (kept frozen in this repo, no new work).
Rather than inlining a dead cog, retire the pair together:

- Stand up a **small vanilla Red instance** that runs only the frozen `ebirdcog`
  (and the minimum needed to schedule it), with none of the Dronefly stack.
- Migrate the one server that still uses it, then drop `fifo` from
  Dronefly/SeedWasp/Dumbo (`firstmessage`, also Fox-V3, stays on Dumbo).
- Motivational note: that server's owner is the reason Dronefly exists at all, so
  the commitment is to *keep the service running*, not to keep a scheduling cog in
  the main bots. Consider whether even `fifo` is needed there (a plain Red task or
  cron may do), which would remove the last third-party cog from that path.

## Fork-compatibility risk (do this before trusting the fork in production)

Our fork changes the runtime under these cogs, so each **loaded** third-party cog
needs a smoke test on the fork:

- Python range: fork is `>=3.11,<3.15` (upstream's 3.6 range, backported). A cog that
  pins old Pythons or an old aiohttp will break.
- aiohttp 3.14: anything importing aiohttp internals (rather than `ClientSession`)
  is a candidate to break. `red-lavalink`/`aiohttp-json-rpc` still work in Red's
  own suite.
- Downloader cogs are **not** in Red's backup (`create_backup` excludes
  `CogManager/cogs`), so a restore needs reinstalling them - pin their commits in
  the `dronefly-bots` README when we next touch this.

Minimum bar before enabling a cog on Dronefly after a fork rebase: it loads, its
commands respond, and its background tasks (feeds, status loops) run for a day.

### How to test (two halves)

- **Automated: `dronefly-bots/bin/check_cogs <Instance> [--resolve 3.12 3.13 3.14]`.** Run
  it with the monorepo interpreter so the cogs import against the fork. Per cog it prints
  the repo and **exact commit** (the pin Red's backup does not keep), checks the
  `info.json` limits against the fork and Python, imports the module (lib folder on
  `sys.path` *after* Red's packages, as Red does it), flags uses of Red internals the
  fork's upstream PRs changed (a watch list, never a failure), and with `--resolve`
  checks the cog's requirements resolve on newer Pythons. Exit 1 on any real failure.
- **Manual: `dronefly-bots/checklists/cogs.toml`** (`bin/run_checklist`). Loads together,
  a command responds, listeners and loops survive a restart and a soak day. Failures are
  triaged with the decision tree above, not repaired in place.

### Results, 2026-12-25 (fork `ed393aea`, Python 3.11.15)

The automated half only at this date; the manual checklist was walked on 2026-12-27 (below).

| instance | cogs | import | metadata | requirements resolve on 3.12 / 3.13 / 3.14 |
|---|---|---|---|---|
| Apis | botstatus, commandstats, embedutils, retrigger, serverstats, tags | all ok | all admit the fork | ok for the four that declare requirements |
| CuckooBee | the above + calculator, extendedmodlog, fifo, sync | all ok | all admit the fork | ok |

**Update 2026-12-27: the instances were aligned to the repo heads.** Dronefly, SeedWasp, Apis
and CuckooBee all went through `[p]repo update` + `[p]cog update` (and a reload) that day, so
they now share every cog commit: Trusty-cogs `596f3c9c`, AAA3A-cogs `49a6021a`, SeedWasp's
PCXCogs `7454bd2d`, everything else unchanged (it was already at head). Apis re-checked at
those commits (`check_cogs Apis --resolve 3.12 3.13 3.14`): **all cogs ok**, six cogs,
requirements resolve on 3.12-3.14, same two `watch:` hits on `serverstats`. That makes the
table above a record of the pre-alignment commits.

**The manual half was walked on Apis later that day** (2026-12-27, with the seven missing
cogs installed at Dronefly's commits, report `dronefly-bots/reports/cogs-20261227T114827Z.md`):
**18 passed, 2 failed, 2 skipped** - accepted as soft, not release-critical. The two failures
were `stats.action` (reaction-button presses not counted in commandstats, on Dronefly too - the
open item above) and the optional `status.stored` (Apis has no stored embeds; production's
`bonapkey`/`mapkey` are untouched by this). Skipped: `retrigger.cuckoobee` (no production bot
lacks Message Content) and the 24 h soak (Apis is a dev instance; the `latest.log` greps stand
in for it before the cutover). Nothing in the third-party cogs needed a decision-tree branch:
no cog was dropped, moved, replaced or forked as a result of the run.

Nothing is broken by what the fork changes, as far as a process can tell. Findings worth
acting on:

- **serverstats is the cog to watch.** It formats `bot.uptime` directly (now a
  timezone-aware datetime, upstream #6744) and reads the private `_cog_mgr`
  (`CORE_PATH`, `install_path()`, `user_defined_paths()`), which Red 3.6's cog-manager
  refactor (#6693, which we skip) rewrites. Fine on this fork; it will break on a move to
  Red 3.6. A reason to inline it, as already planned.
- **Production was checked too.** Its instance data is readable from the primary, so
  `check_cogs` was run against Dronefly (14 cogs), SeedWasp (15), Dumbo (24), Polistes
  (11) and Pickerel (1) with `REDBOT_CONFIG=/home/redbot/.config/Red-DiscordBot/config.json`:
  every cog imports on the fork and every requirement resolves on 3.12-3.14. That includes
  `welcome`, `rss`, `rssnotifier`, `say` and `timezone`, which neither dev instance has.
  It is an import check only, at production's own commits, and says nothing about
  behaviour: those five still need the manual `cogs.toml` run before a cutover.
- **The Downloader lib is stale but inert.** Every instance's lib holds old copies
  (CuckooBee's has `discord.py 2.2.3`, `aiohttp 3.8-3.9`, `numpy 1.24`, ...) next to what
  Red runs; on the dev instances that is cruft from years of development, not a design. Red
  appends that folder to `sys.path` after its own packages, so Red's copies win. A first
  draft of the checker put the folder *first* and every cog failed with `cannot import name
  'AppCommandContext'`, which is exactly what would happen if anything ever reorders
  `sys.path`. `[p]cog reinstallreqs` rebuilds the folder; do it once the fork is deployed,
  and note Red clears the folder whenever the Python minor version changes.
- **The docs describe a different `embedutils`.** The README and participants guide say
  `,embed global list` / `,embed show` (Phen's cog); the installed cog is AAA3A's, where
  it is `,embed list True` / `,embed post True <name>`. Either the docs or the cog needs
  to change before `bonapkey` and `mapkey` are relied on. Likewise `tags` is installed
  from Seina-cogs, not phen-cogs as the README says.
- **The `dronefly-bots` README now records every cog commit** (2026-12-25, from Downloader's
  own records), replacing the old list, which was wrong in several places: `fifo` and
  `say` are no longer installed from a PR branch and `dpy2.0` (upstream merged the fifo
  PR in 2023; `say` is on `v3`), `tags` and `roleutils` come from Seina-cogs,
  `embedutils`/`calculator`/`dictionary`/`seen` from AAA3A-cogs, `slowmode` is gone, and
  Dumbo and Polistes load cogs the README did not list at all.
- **The instances disagreed with each other; four were aligned on 2026-12-27.** Trusty-cogs was
  `6a74d625` on Dronefly against `d4b5b231` on SeedWasp, Dumbo and Polistes, so a pass on one
  did not cover another's `retrigger`/`serverstats`. Dronefly was the one that was behind, as an
  administrative miss; the 12-27 pass moved Dronefly, SeedWasp, Apis and CuckooBee to the heads
  together (see the update above). Dumbo and Polistes were not part of it and still carry
  `d4b5b231`/`a7e2518e`. Nothing is pinned in Downloader on any instance, so `[p]cog update`
  moves them all again: re-read the `dronefly-bots` README table before relying on a commit.
  The dev instances' commits are never a reference for anything on their own - **Dronefly's are
  the ones that matter**.
- **Installed is not loaded.** `say` on SeedWasp and `wdict` on Dumbo are installed but
  switched off, as are four cogs on CuckooBee; `check_cogs` now says so. On CuckooBee that,
  and its records for repos no longer configured (`Trusty-cogs-dpy2`, `fluffycogs-dpy2`,
  `Quaggagriff`), is leftover cruft, not configuration to preserve or test.

## Early next steps (when unparked)

1. Use `commandstats` (or Red's own logs) to quantify per-cog usage before
   deciding - "nobody uses it" should be data, not vibes.
2. ~~Write the compatibility matrix above by loading each cog on the fork locally~~
   Automated half done for all seven instances (above). Still to do: run `cogs.toml` on
   Apis - its pre-flight installs `extendedmodlog`, `fifo`, `rss`, `rssnotifier`, `say`,
   `timezone` and `welcome` at Dronefly's commits so the manual run covers them - and record
   each failure's disposition. Dronefly and SeedWasp's cogs come first; Dumbo's and Polistes'
   are best effort.
3. Announce the rss/rssnotifier sunset before moving them, then move.
4. Stand up the ebird retirement instance and migrate that server (see above), then
   drop `fifo` from the main bots.
5. Only then start inlining (tags/TagScript last - it is the most valuable and the
   most entangled with the participant docs). Do `retrigger` in the same step: native
   TagScript support is where command chains (`[p]tbird` = `[p]t` + `[p]xcsp`) belong, so the
   two cogs can go together.

## Guardrail

Do not add a new third-party cog to Dronefly/SeedWasp. If a capability is needed,
prefer core Red, then our own cog, then Dumbo.
