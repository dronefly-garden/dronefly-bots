# Plan: shed third-party Red cogs

Status: **compatibility testing in place** (2026-12-25; auxiliary-bot pass 2026-12-29);
retirement work still parked.
This is a downstream consequence of running our own Red fork; it is not part of the
current release. The fork-compatibility half is now automated and checklisted (see
*Fork-compatibility risk*); the shedding itself has not started. The parked
`dronefly-monorepo/docs/inatcog-split.md` proposes folding `welcome` into our own
membership/events cog rather than keeping it as a loose third-party dependency. The
parked `dronefly-monorepo/docs/tags-retirement.md` is the detailed replacement and
retirement plan for `tags` and `retrigger`.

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
   when upstream fixes it), and give it a row in *Forked cogs* below. There is no forked
   cog today: `wikipedia` was one briefly on 2026-12-28 (upstream fixed it the same day,
   see below), and `fifo` used to be one (our Red 3.5 PR branch of Fox-V3) until upstream
   merged the PR in 2023, which is the outcome to aim for - send the fix upstream.

Anything that survives all five is a deliberate, documented exception.

## Inventory: loaded on Dronefly (per `dronefly-bots/README.md`)

| cog | repo | what we use it for | tentative disposition |
|---|---|---|---|
| **tags** | Seina-cogs (docs say phen-cogs) | `,tags`; documented for participants as custom commands | **inline/retire into first-party resources** - strongly attached, but the long list is poorly discoverable and maintained by hand. Long term: replace useful links with native source-first resource discovery and autocomplete rather than depend on TagScript; detailed plan in `dronefly-monorepo/docs/tags-retirement.md`. Cover command chains in the same work; that also retires `retrigger` |
| **welcome** | Trusty-cogs | `,help welcomeset`; arrival/departure messages | **fold into our membership/events cog** - the parked `dronefly-monorepo/docs/inatcog-split.md` puts member arrival/departure signaling in that cog alongside member management, instead of depending on a third-party cog that not every bot operator has and that strictly requires Guild Members. See *Privileged-intent dependencies* below |
| rss | aikaterna-cogs | journal/project Atom feeds | **move to Dumbo** + sunset notice |
| rssnotifier | JackCogs | ping a role when a feed updates | **move to Dumbo** + sunset notice (pairs with rss) |
| modlog | core | - | already core; keep |
| extendedmodlog | Trusty-cogs | shunt command logging to a mods-only channel | **drop or replace with core modlog** - we barely watch it. Optional Members/Message Content; see below |
| botstatus | Dav-Cogs | `,botstatus playing online ...` | **inline** - our own status handling |
| commandstats | Flare-Cogs | `,cmd` usage counts (owner only) | **inline** - collect our own command stats; see the `dronefly-monorepo/docs/backlog.md` entry on a stats module of our own |
| serverstats | Trusty-cogs | counts message/reaction events (our menu actions are no longer reactions) | **inline** - same stats story as commandstats. Optional Members/Presences; see below |
| say | Laggrons-Dumb-Cogs | `,say #chan text`; installed from the `v3` branch | **inline or move to Dumbo** - trivial to own |
| fifo | Fox-V3 | scheduled `,ebird hybrids` runs per channel/location; installed from upstream `master` (our Red 3.5 PR was merged in 2023) | **sunset with ebirdcog** - see *ebird retirement instance* below |
| retrigger | Trusty-cogs | experimental `,tbird` = `,t` + `,xcsp` | **inline/retire with tags** - it is auxiliary to `tags`: `,tbird` is a command chain (`t` then `xcsp` on the same taxon query). Native first-party commands/resources replace command chains, retiring both cogs at once; detailed plan in `dronefly-monorepo/docs/tags-retirement.md` (noted 2026-12-27). **Requires Guild Members + Message Content** to load; see below |
| embedutils | AAA3A-cogs (docs say phen-cogs) | stored global embeds for `bonapkey`, `mapkey`: `embed list True` / `embed post True <name>` in the installed cog | **inline or drop** - we generate embeds already; fix the docs' syntax either way. Optional Message Content for copying/editing messages; see below |
| timezone | aikaterna-cogs | `,time me` / `,time compare` | **move to Dumbo** or inline if used on Dronefly servers |

Every other cog on Dronefly is core Red and out of scope for this plan. The
*installed* repo list is wider than this (AAA3A, Seina, ...): configured repos are not
evidence of use, so prune repos that own no loaded cog. `vex-cogs`, which owned no
installed cog, was pruned from Dronefly and SeedWasp on 2026-12-29.

## Privileged-intent dependencies of the loaded cogs (reviewed 2026-12-29)

Walked the installed `info.json` metadata and `setup()` checks for every cog loaded on
Dronefly and SeedWasp (the `Loaded packages` lines in their latest logs include
`retrigger` and `welcome` on both, so both instances currently have the intents those
cogs require). This is separate from `inatcog`'s optional-intent contract: third-party
cogs may *require* intents, which is a reason to retire or inline them on the shed path.

| cog | requirement | what it means for us |
|---|---|---|
| **retrigger** (Trusty-cogs `596f3c9c`, both bots) | **strict: `members` + `message_content`** | Its `info.json` marks both as `required_privileged_intents` ("restrict Triggers from acting on members with certain roles"; "scan messages with regex to perform the triggers"), and its `setup()` raises `CogLoadError` if either is absent. It cannot load on a bot without both privileged intents. Experimental `,tbird`; already slated to retire with the `tags` inlining. |
| **welcome** (Trusty-cogs `596f3c9c`, both bots) | **strict: `members`** | `info.json` requires `members` to see new-member joins and `setup()` raises `CogLoadError` without it. Welcome/goodbye messages will not load on a no-Members-intent instance. Do not keep it as a separate dependency: the parked `inatcog-split.md` folds member arrival/departure signaling into our membership/events cog, which already owns the Guild Members requirement and member-management policies. That keeps the signal our members see under our own member model and makes it available wherever that cog is installed rather than only where a third-party cog happens to be. |
| extendedmodlog (Trusty-cogs `596f3c9c`, both bots) | optional: `members`, `message_content` | Metadata recommends both for member join/leave/role events and message-edit content. We use it for command logging (`on_command`); without Message Content, message-command content/logging can degrade. No load failure. Already slated to drop/replace with core modlog. |
| embedutils (AAA3A-cogs `49a6021a` Dronefly / `fdd894de` SeedWasp) | optional: `message_content` | Only for copying/editing/downloading the content and embeds of an existing message. Our stored `embed list True` / `embed post True` usage of `bonapkey`/`mapkey` does not need that path. |
| serverstats (Trusty-cogs `596f3c9c`, both bots) | optional: `members`, `presences` | `members` affects `whois` shared-guild/member details; `,botstats` counts `len(bot.users)`, so with Guild Members off its member total would be partial. `presences` only affects status/activity commands. We use `,botstats`; no load failure. |
| inatcog (our cog, loaded from the checkout) | optional: `message_content` (autoobs/dot_taxon), `members` (membership lists/status) | The intended optional-feature contract: settings still save, the feature does not run, and the missing-intent notice is shown. `on_raw_message_delete` and `on_raw_bulk_message_delete` are menu-session cleanup under the non-privileged `guild_messages` intent and need neither. |

No privileged-intent requirement is declared or observed for: `botstatus`, `commandstats`,
`ebirdcog`, `fifo`, `rss`, `rssnotifier`, `tags`, `timezone`, `wikipedia` (SeedWasp only),
`say` (installed but not loaded on either), or the core Red cogs `downloader`, `cleanup`,
`modlog` and `permissions`. Core `permissions` still resolves member names through the
guild member cache (IDs/mentions work; a partial cache limits name lookup if Guild Members
is off), which is a Red-core lookup detail rather than a declared privileged requirement.

**Implication:** if we ever run an instance without privileged intents, `retrigger` will
fail to load as-is (and `serverstats`/`extendedmodlog`/`embedutils` degrade where their
optional paths are used); retiring or inlining those cogs belongs to this shedding plan,
not to an `inatcog` intent cleanup. `welcome` is not a long-term third-party blocker: the
parked `dronefly-monorepo/docs/inatcog-split.md` folds its member arrival/departure
signaling into our own membership/events cog (base cog without privileged intents, that
membership/events cog, auto-responders cog), so the signal stays under our member
management policies instead of a loose dependency on a third-party cog.

## Forked cogs

None today. `wikipedia` was forked briefly on 2026-12-28 (in `synrg/PCXCogs`, branch
`dronefly/3.5`) and dropped the same day when upstream fixed it:

`wikipedia` broke on the Red fork without any change to the cog: aiohttp 3.14.5 sets
ALPN `http/1.1` in its default SSL context, and Wikimedia's CDN then blocks the cog's
`Red-DiscordBot/<version>` User-Agent (no contact information, against the Wikimedia
User-Agent policy) with an HTML 403 robot-policy page. The cog calls `res.json()` on it
and raises `ContentTypeError`. The fork's patch added a contact URL to the User-Agent,
and the breakage was reported in PhasecoreX's support channel; upstream released its
own fix as `f0601eb` ("[Wikipedia] Prepare for redbot 3.6", version 3.1.2, with the
cog repo URL in the User-Agent), so Dumbo and SeedWasp uninstalled the fork version and
went back to upstream PCXCogs. The `dronefly/3.5` branch was deleted; `synrg/PCXCogs`
now only mirrors upstream.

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

### Auxiliary-bot runtime pass, 2026-12-29 (Dumbo, Polistes)

The 0.7 QA and the manual `cogs.toml` walk cover Dronefly's cog set (on Apis) and
SeedWasp's; Dumbo and Polistes carry a wider, partly different set that was never
exercised. On 2026-12-29 the automated half and a live probe of every outbound API those
extra cogs use were run against the fork (`ed393aea`, Python 3.11.15, aiohttp 3.14.5):

- `check_cogs Dumbo --resolve 3.12 3.13 3.14` (23 installed, 22 loaded; `wdict` idle) and
  the same for Polistes (11) are **all ok**: every cog imports, metadata admits the fork
  and the requirements resolve. Watch-list hits are the known ones only - `serverstats` on
  both (timezone-aware `bot.uptime`; private `_cog_mgr`) and `utcnow` in `defender` and
  `roleutils` (Python 3.12+ deprecation, fine on 3.11).
- Import checks cannot see wikipedia's failure mode (an HTTP API rejecting the aiohttp
  default `Python/3.11 aiohttp/3.14.5` User-Agent and returning HTML, so `res.json()`
  raises `ContentTypeError`). Probing the extra cogs' endpoints live with the same aiohttp
  found no new break of that kind, and these pre-existing upstream ones:

| cog (bot) | what was found | disposition |
|---|---|---|
| **dictionary** (Dumbo) | `api.dictionaryapi.dev` returns HTML intermittently - the wikipedia failure shape. Three uncaught `ContentTypeError`s in the logs (2026-08-21, 2026-10-02, 2026-11-08); the endpoint answers JSON today | watch; report upstream, do not fork for it |
| **aiart** (Dumbo) | both backends are dead upstream: `api.luan.tools` has no DNS and `waifus-api.nemusona.com` fails TLS verification (curl and aiohttp alike; the same `nemu` error is in the logs from 2025-09-15). `danbooru` answers Cloudflare 403 HTML to aiohttp, which the cog handles by status. No config on Dumbo (disabled by default) | drop when convenient (decision-tree step 1) |
| **randimals** (Dumbo) | `-cat`/`-koala` come back 404 from `cdn.some-random-api.com`; `-duck`'s URL is `http://` and the cog's `HEAD` gets a 301 with no `content-length`. Both end in the cog's own "unable to get ... picture", not an exception; the other seven animals work | leave (graceful) |
| **defender** (Polistes) | its only outbound call is the Perspective API with a per-guild token, and `cogs/Defender/settings.json` is `{}` so that path is inactive. Its pinned deps (`emoji~=1.6.3`, `pydantic~=2.7.2`, `regex==2022.4.24`) still resolve | leave |
| **roletools, roleutils, starboard, calculator, converters, firstmessage, remindme, seen, timestamps, deleter, editor, lockdown** | no outbound HTTP; import ok; no runtime errors in the logs (one 2025-12-03 `roletools select` validation error from Discord's option-length limit) | leave |
| **extendedmodlog** (shared; symptom on Polistes) | 1,271 `on_guild_role_update` 429s from Discord's audit-log endpoint since 2025-11-15, last on 2026-12-26 - rate limiting during bulk role changes, not a fork break | leave (log noise) |
| **weather** (Dumbo) | discontinued and uninstalled 2026-12-29: its openweathermap.org API key had stopped working some time before and nobody used it. Removed from the README inventory | dropped |

Not a cog failure: `,cmd` (commandstats, at the same commit on Dronefly and Dumbo) raised
`discord.errors.Forbidden: 403 Forbidden (error code: 50013): Missing Permissions` on
Dumbo when sending the menu embed (2026-12-29 04:43:51). The Dronefly server revokes the
usual send/embed permissions from `@everyone` and grants them through the admin-assigned
`Member` role (the same setup as the iNaturalist server); every bot had the role except
Dumbo, which was missing it. The role was added to Dumbo on 2026-12-29 and the other bots
were checked; `,cmd` works once a bot holds `Member`.

Still not covered: the manual `cogs.toml` walk (a command per cog, listeners/loops over a
restart and a soak day) has not been run on Dumbo or Polistes; best-effort scope leaves
it parked in `dronefly-monorepo/docs/backlog.md`.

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
   first-party commands/resources replace command chains (`[p]tbird` = `[p]t` + `[p]xcsp`),
   so the two cogs can go together; use `dronefly-monorepo/docs/tags-retirement.md` as
   the detailed source-first replacement plan. `welcome` retires by folding member
   arrival/departure signaling into our membership/events cog when the parked
   `inatcog-split.md` is picked up.

## Guardrail

Do not add a new third-party cog to Dronefly/SeedWasp. If a capability is needed,
prefer core Red, then our own cog, then Dumbo.
