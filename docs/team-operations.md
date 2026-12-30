# Team operations: a WireGuard overlay, a containerised primary, and shared admin access

Status: **parked plan, recorded 2026-12-30.** Reviewed read-only against `bgpc`, `hope`
and `atutuwej` the same day (see *What the review found*); **nothing on any host has been
changed for it yet**. The standby's existing team access (SSH plus a sudoers rule for
start/stop/restart) is left as it is, as the operator asked. The verified-state runbook
this plan would change is [`hosts.md`](hosts.md); the parked pointer is in
`dronefly-monorepo/docs/backlog.md`.

## The notes it starts from

Recorded by the operator, 2026-12-30:

- `bgpc` is administered by the operator; nobody outside the household has access.
- The bots run on `bgpc` as the `redbot` account, directly on the host, so anyone given
  access to that account can see running processes they should not be able to see.
- `bgpc` has the specifications to run Docker, so the production bots probably should,
  so that others can be invited onto the admin team.
- `bgpc` is not reachable from outside over SSH. `hope`, at the edge of the network, is;
  the operator hops through it by hand. That is not a path for outside team members.
- WireGuard is already set up on `bgpc`, with one peer: a Windows Server 2025 Datacenter
  Azure VM.
- Goals: team members connect to and control the production instances; they also connect
  to and control the standby instances on `atutuwej` (not dockerised: a lower-spec VM
  hosted by hosting.com and shared with the operator's trail group, WRWEO, `wrweo.ca`);
  and `atutuwej` peers with `bgpc` so an operation like
  `./setup.sh sync --from redbot@<primary>` works.
- Two trusted members of the iNaturalist Discord team already have SSH access to
  `atutuwej`, and sudoers giving them start, stop and restart of the standby bots. That
  stays for now.
- Added the same day: **one account and one set of workspaces per bot**, so each bot can
  run a slightly different environment. The shared `/home/redbot` workspace was
  convenient while one person maintained it by hand; automation makes per-bot separation
  just as convenient and removes the all-or-nothing deploy. The motivating case: the
  2026-12-28 `wikipedia` cog breakage on the Red fork hit every instance at once because
  they all ran the same `/home/redbot/Red-DiscordBot` and venv. Per-bot workspaces would
  have caught it on one bot (Dumbo) and left the rest alone (it would still have reached
  SeedWasp, which shared Dumbo's cog commits, but not the instances held back).
- Added the same day, as a constraint on that separation: **the iNaturalist rate limiter is
  intentionally shared between Dronefly and SeedWasp** - from iNaturalist's point of view the
  two bots draw on one quota - so splitting accounts splits the limiter unless something
  keeps it shared. Four possibilities, left as an open question: (1) arrange separate quota
  pools per bot with iNaturalist (the ideal, and unlikely); (2) change pyinaturalist's
  rate-limit backend (possible, but a major change); (3) keep SQLite but point both bots at
  one shared set of db + lock files, arranging the permissions and location at setup; (4)
  separate only Dumbo and Polistes and leave Dronefly and SeedWasp on one shared "dronefly"
  account - the least radical, matching today's joint rollout and SeedWasp's standing as the
  "beta bot" (a distinction that would be lost anyway when the parked plan to merge SeedWasp
  onto Dronefly happens, since a team-maintained bot is a prerequisite for Discord
  verification).
- Added the same day: an outstanding offer from a Dronefly development team member to
  **colocate the standby and/or main bots at her home facility in BC** (they could be
  containerised there, and the grid is more stable - fewer storm-related outages a year than
  Halifax). The operator's bias is to **keep Halifax as primary** - updates to production are
  then a local deployment, which matters while development and deploys are frequent - and to
  take the offer for the **standby**. Revisit the primary's location when development slows
  and production is more stable. She is not on the operational team today; she would be
  added if this went ahead (and would not need `atutuwej` access, since the standby host
  would change).
- Added the same day, as a correction: **`hope` is not the only way in to `bgpc`.** The
  Bell-supplied FTH hub at the edge can be configured to forward ports, so `bgpc` (and any
  containers on it) can be reached directly; `hope` was mentioned only because it is the
  operator's personal SSH route at the moment. Keep `hope` out of any plan that moves the
  primary to BC - the same forwarding-rule change on the relevant hub would make that work.
- Added the same day: there are **two UPSs, and only one is monitored.** `bgpc` is on the newer
  one (the NUT-monitored CyberPower EC650LCD of the parked UPS-armed auto-failover plan); the
  **Bell FTH hub (with its ONT) and the edge host `hope` are on a separate, old "dumb" APC unit
  with no communications channel**. The failover automation plans only know the modern UPS's
  events. Provisioning an intelligent UPS for that FTH/edge system is part of this operational
  overhaul.
- Added the same day: a **stopgap** the operator has already used, and can reuse until the
  Halifax hardware is upgraded - when physically attending the Halifax systems during a power
  outage, **hotspot `bgpc` through the operator's phone** to get it temporarily operational and
  finish a manual failover. It was enacted on the last failover because the manual steps were
  taking too long; the standby sync work (section 5 and the parked *Standby: automate the
  decay* item) removes that delay, so this is a fallback, not the plan.


## What the review found (verified 2026-12-30, read-only)

| | `bgpc` (primary) | `hope` (edge) | `atutuwej` (standby) |
|---|---|---|---|
| OS | Debian 13 trixie, kernel 6.12.121 | Debian 13 trixie, kernel 6.12.117, 2 cores, 8 GiB | Debian 13 trixie |
| address | 192.168.2.15/24 (LAN) | 192.168.2.10/24 (same LAN) | 209.42.25.123/24 (public) |
| reachable as | `synrg` on the LAN; the Bell-supplied FTH hub can forward ports to it (that is how the overlay gets in) | `synrg@hope.edennet` port 2202 - the operator's personal SSH jump, not part of this plan | `synrg@atutuwej.wrweo.ca` |
| WireGuard | NetworkManager connection `bg-debian`: 10.253.0.51/32, routes 10.253.0.0/24 and 192.168.100.0/24, DNS 192.168.100.109 `~dymaxion.internal`, mtu 1412; one peer (the Azure VM) | `wireguard` not installed, no `/etc/wireguard` | `wireguard` not installed, no `/etc/wireguard` |
| Docker | `docker.io` 26.1.5 + compose 2.26.1 + buildx 0.13.1; **no rootless extras, no podman**; `synrg` is in the `docker` group | none needed | none (not to be dockerised) |
| firewall | **none active** (no ufw/nftables/firewalld); `sshd` listens 0.0.0.0:22 | n/a | n/a |

Production today: `red@Dronefly|Dumbo|Polistes|SeedWasp.service` active on `bgpc`, `User=redbot`
(uid 1002), `ExecStart=... uv run --directory /home/redbot/dronefly-monorepo python -O -m redbot %I
--no-prompt $RED_ARGS_%I`, `EnvironmentFile=/etc/systemd/system/red.env` (`root:redbot` 0640;
`RED_ARGS_SeedWasp=--dev`). Apis and CuckooBee are dev instances run by `synrg` from a console
and are out of scope.

### Findings that change the notes

1. **Docker is not what keeps a team member out of the household's view - accounts are.** The
   `docker` group is root-equivalent (the socket can mount `/` and exec into any container), and
   a host login still sees `/proc` cmdlines (mounted without `hidepid`). What the notes actually
   want is: team members do not get the `redbot` account, do not join `docker`, and secrets sit
   in directories they cannot traverse. Containers then add the real operational benefits
   (reproducible runtime, a per-bot unit to restart, no more host pyenv/uv coupling) without
   pretending to be the access control.
2. **The Discord token is at rest in a world-readable file today, not only in `red.env`.**
   `/home/redbot/.local/share/<Bot>/core/settings.json` is 0644 in a 0755 home (`0/GLOBAL/token`,
   plus `SHARED_API_TOKENS` for eBird); `cogs/INatCog/workspace.db` is 0644 too. Red's JSON driver
   saves by `tmp_path.replace(path)`, so **a `chmod 600` on the file does not stick** - the
   directory has to be `0700` (owner `redbot` today; the bot's own account once section 1 is
   done). That is phase 0, and it is a precondition for any shared access to `bgpc`.
3. **`bgpc`'s existing WireGuard is a different network, but the NAT is not a wall.** The
   `bg-debian` connection is a spoke of the Azure VM's network (10.253.0.0/24 and the
   192.168.100.0/24 LAN behind it) - a separate relationship whose routes must not be handed to
   the team. `bgpc` is behind the home NAT today, but the Bell-supplied FTH hub is ours to
   configure: a UDP port forward to 192.168.2.15 makes `bgpc` directly dialable, with no relay
   host needed. `hope` came up only because it is the operator's personal SSH jump; it is not
   part of this plan.
4. **The hub is a choice, and its site matters more than its name.** With the Bell FTH hub
   forwarding UDP 51820 to `bgpc`, `bgpc` can be the overlay hub itself - simplest, one hop, and
   the same forwarding trick gives any other site ingress (the BC host later; `hope` stays out).
   The cost is that a Halifax outage takes the overlay down with the primary (finding 9), which
   only bites if the standby is reachable *only* through the overlay. A neutral hub (the Azure
   VM, already a peer of `bgpc`) would outlive Halifax, at the price of tying the ops control
   plane to an unrelated Windows box. Recommended: **`bgpc` as hub on a new subnet, separate
   from `bg-debian`, with a UDP forward on the Bell FTH hub**; no `hope`.
5. **Per-bot workspaces change the tooling's shape, not just an address.** The checkouts stay on
   the primary (the image is built from them; `backup_redbot`, `check_standby` and `setup.sh
   sync` all read that layout) but move from the one `/home/redbot` to one home per bot, so
   `setup.sh sync` becomes, per bot, `--from <account>@10.254.0.11 --from-dir /home/<account>`
   (the script already takes `--from-dir`), and `check_standby`'s one-workspace comparison has to
   become per bot. The address itself is the overlay's (`10.254.0.11`), not a "docker address".
   How `redbot` on the standby reaches `redbot@bgpc` today was not verified; that key path is
   part of phase 1.
6. **The standby stays native systemd.** Its `red@.service` (`systemd/red@.service`) and the
   failover runbook are unchanged. Only the primary's implementation of the same unit names
   changes (next section).
7. **Rootless Docker is not installed** (Debian's `docker.io` ships no rootless extras, and there
   is no podman). The plan does not need it: the team never gets the Docker socket.
8. **The iNaturalist rate limiter is ours, and it is per-home, not per-bot.** `dronefly-core`
   owns the paths: `USER_DATA_PATH = user_data_dir() / "dronefly-core"` (platformdirs, so
   `~/.local/share/dronefly-core`), `RATELIMIT_FILE = .../ratelimit.db`, `CACHE_FILE =
   .../api_requests.db`, and it builds the session with `ClientSession(cache_file=CACHE_FILE,
   ratelimit_path=RATELIMIT_FILE, use_lock_file=True)` (`dronefly/core/clients/inat.py`) - a
   `pyrate_limiter` `SQLiteBucket` guarded by `filelock.FileLock(db_path + ".lock")`. Dronefly and
   SeedWasp share that DB today only because they share the `redbot` account and `HOME`
   (`ratelimit.db`, `ratelimit.db.lock`, `ratelimit.db-wal` are all in
   `/home/redbot/.local/share/dronefly-core`, alongside a 9.2 GiB `api_requests.db` cache, also
   shared). The rates are pyinaturalist's defaults: 1/s, 60/min, 10,000/day, burst 5, per host.
   `platformdirs.user_data_dir()` follows `XDG_DATA_HOME`, so the base dir can move with no code
   change - but that also moves `dronefly-miner`'s `user_data_dir("dronefly-miner")` (the `taxa.db`
   dir, which for four bots is one copy rather than four, so not a bad thing), or a scoped
   env/config knob in `dronefly-core` can move just the limiter and cache.
   `requests_ratelimiter`'s bucket factory also supports Redis and Postgres, but pyinaturalist's
   `ClientSession` only wires the SQLite one (`ratelimit_path`/`use_file_lock`), so another
   backend is a pyinaturalist + `dronefly-core` change plus a service to run and keep up.
9. **Whatever host is the hub, the failover path must not depend on the primary's site.** A hub
   on `bgpc` (or on `hope`, which shares its Halifax LAN) goes down with the primary in a Halifax
   outage, taking the overlay with it. That is fine while the standby is publicly reachable
   (today's `atutuwej` is), but a standby behind a home NAT in BC would need its own way in (a
   port forward on its router, or an overlay hub at a neutral site - the Azure VM is already a
   WireGuard peer of `bgpc`), or team members would be locked out of the standby exactly when
   the primary is down. Settle it with the standby's location (section 6).
10. **The edge has its own power, and we cannot see it.** `bgpc`'s UPS is monitored (NUT
    `ec650lcd`); the Bell FTH hub (ONT + hub) and `hope` are on a separate older APC with no
    comms channel. The same building power feeds both, so the primary's `ONBATT` still fires -
    but the edge's runtime and battery health are unknown, and nothing reports when it goes down.
    If the edge drops first, the internet and the overlay hub (on `bgpc`) vanish while the
    primary still has power: from the bots' side that is "primary up, no network", which the
    parked auto-failover plan does not treat as an outage signal today. Provisioning an
    intelligent UPS for the edge (section 7) closes the blind spot; meanwhile the failover path
    must not depend on the edge (finding 9).

## Target design

### 1. One account and one workspace per bot

Production is four independent bots that happen to share a VM. Today they share a Unix account
(`redbot`) and one workspace (`/home/redbot`: the nine checkouts, the monorepo venv, and the four
instance data dirs under `~/.local/share/<Bot>`), so any change to the workspace - a Red fork
bump, a dependency pin, `inatcog` - lands on all four at the same moment. That is the property
the `wikipedia` incident exposed.

Target shape: **one Unix account and one workspace per production instance.**

| bot | account (proposed) | home / workspace | instance data |
|---|---|---|---|
| Dronefly | `dronefly` | `/home/dronefly` (`dronefly-monorepo`, `dronefly`, ..., `Red-DiscordBot`) | `/home/dronefly/.local/share/Dronefly` |
| SeedWasp | `seedwasp` | `/home/seedwasp` | `/home/seedwasp/.local/share/SeedWasp` |
| Dumbo | `dumbo` | `/home/dumbo` | `/home/dumbo/.local/share/Dumbo` |
| Polistes | `polistes` | `/home/polistes` | `/home/polistes/.local/share/Polistes` |

The exact account names are an open question; the shape is not. `setup.sh` already takes
`--monorepo DIR` (siblings live beside it) and `--from-dir`, so a per-bot workspace is something
it can create and drive without new concepts.

- **Why the separation is now cheap.** The manual convenience was "run `setup.sh update` once".
  The automation is a per-bot deploy command - a new `dronefly-bots/bin/deploy_bot <Bot>`:
  update that bot's workspace to the chosen refs (`setup.sh --monorepo
  /home/<account>/dronefly-monorepo update`, or pin a checkout), build its image from it, restart
  its unit. Four bots is four calls, or one loop over the bots named. That makes staging possible:
  Dumbo first, soak, then SeedWasp, Dronefly, Polistes - so the next fork bump catches a
  `wikipedia` on one bot instead of four.
- **Per-bot accounts are the isolation the notes wanted.** One uid per bot, homes `0700`: the
  bot's container (running as that uid) cannot read another bot's workspace, data or token, and
  there is no shared `redbot` account to hand a team member. Container `user:` is per service,
  not one fixed 1002.
- **What it costs, stated plainly.**
  - Four copies of the checkouts and four venvs (a few GiB; `bgpc` has the room) and four images
    (shared base layers). Disk is the cheap part.
  - The tooling that assumes one `/home/redbot` has to learn the per-bot shape: `check_standby`
    (compares one workspace today), `backup_redbot` (one account's `config.json` discovers all
    four instances; per-bot accounts mean one backup set per account, which the script's existing
    per-account sets already allow, or a single runner that iterates the four), `hosts.md`,
    `failover.toml`, and `setup.sh sync`'s source (finding 5). Small changes to loops, but they
    are part of this plan, not surprises.
  - The developer's own workspace (`/home/synrg/work`, the sibling checkouts, the dev instances
    Apis/CuckooBee on `synrg`) is untouched: per-bot is a production layout, not a dev layout.
  - The `.clinerules` "there is exactly one environment" rule becomes "one environment per
    deployment": each production venv/image is built `--locked` from the same `uv.lock` and can
    differ only in which commits its checkouts are on.
  - `dronefly-bots` (compose file, `bin/deploy_bot`, checklists) stays one shared checkout; each
    bot's workspace also carries its own `dronefly-bots` copy, because `setup.sh`'s workspace
    shape includes it.

#### Constraint: the iNaturalist rate limiter has to stay shared

The split must not silently split the quota: today Dronefly and SeedWasp draw on one local
limiter because they share a home (finding 8). The four options, left open:

1. **Separate quota pools per bot, agreed with iNaturalist.** The ideal and the least code, but it
   needs their buy-in and a way to count two bots separately - unknown whether they would.
2. **A different rate-limit backend** (Redis or Postgres via `requests_ratelimiter`'s bucket
   factory, or a small shared service). Technically possible, the largest change (pyinaturalist
   and `dronefly-core` plus a service that has to be up whenever a bot is), and it moves the state
   out of SQLite into something new to operate.
3. **Keep SQLite and share the files.** Both bots point `dronefly-core`'s data dir at one
   group-writable location (e.g. `/var/lib/dronefly/inat/dronefly-core`), so they keep one
   `ratelimit.db` + `.lock` (and, if wanted, one `api_requests.db` - the cache is 9.2 GiB, so
   sharing it is cheaper on disk and on API calls too). Needs the two accounts in a shared group,
   a `2770` directory with default ACLs or a umask (SQLite creates `-wal`/`-shm` as the calling
   user; `filelock` needs the lock file writable by both), and it works in containers on the same
   host because `flock` is on the same filesystem across uids.
4. **Leave Dronefly and SeedWasp on one account/workspace** and split only Dumbo and Polistes -
   the least radical, and what the joint rollout and the "beta bot" story assume today. The
   beta-bot pairing is temporary anyway (the parked SeedWasp merge ends it), so this is a
   "not yet" rather than a design.

Until this is decided, **Dronefly and SeedWasp are not split**: phase 2 does Dumbo and Polistes
first. Option 3 is the only one that keeps per-bot workspaces *and* the shared quota with no new
dependency; option 4 is the cheapest if splitting the two main bots is not worth it yet.

### 2. The ops overlay: a WireGuard subnet with the standby as hub (revised 2026-12-30)

A new, self-contained overlay, `dronefly0` on every host, **`10.254.0.0/24`** - deliberately not
the `10.253.0.0/24` + `192.168.100.0/24` that `bg-debian` routes. The Azure link keeps its own
peers and DNS, and nothing about the ops overlay is reachable from it. `hope` is not a peer: it
was only the operator's personal SSH jump (finding 4).

**Revised 2026-12-30: the hub is the standby, not `bgpc`.** The Bell Giga Hub forwards a port
to one host only (not per source IP), and the operator does not want a host firewall on `bgpc`
to gate what a forward would expose. `atutuwej` is already public, key-only SSH with
`fail2ban`, so the listening end is `atutuwej` (UDP 51820) and `bgpc` dials out with
`PersistentKeepalive` - no Bell forward, no inbound on `bgpc`. The table below is the current
shape; configs and firewall posture are in [`standby-overlay.md`](standby-overlay.md). The hub
being at the standby's site also answers finding 9's Halifax concern.

| address | node | notes |
|---|---|---|
| 10.254.0.11 | `bgpc` | spoke (revised 2026-12-30); a second NetworkManager connection named `dronefly0` (like `bg-debian`; leave that one alone) dialling `209.42.25.123:51820` with `PersistentKeepalive = 25`; no inbound port, no FTH forward |
| 10.254.0.12 | `atutuwej` | **hub** (revised 2026-12-30); `wg-quick@dronefly0`, UDP 51820 on the public IP; `net.ipv4.ip_forward=1` when team peers are added |
| 10.254.0.13 | standby in BC (if the BC offer is taken) | same role as `atutuwej`; its ingress is the BC hub's forwarding rule, or see finding 9 |
| 10.254.0.20-29 | operator devices | one per device |
| 10.254.0.30-59 | team members | one block per person (`/32` peers recorded in the hub config on `atutuwej`; the roster and public keys live with the operator, not in this repo) |

Rules the configuration must keep:

- **Only the overlay subnet is routed.** Spokes: `AllowedIPs = 10.254.0.0/24` (never
  `0.0.0.0/0`). Hub: each peer's `/32` only. The overlay must not become a back door into the
  household LAN: from a team device `ping 192.168.2.1` must fail.
- **`PersistentKeepalive = 25`** on the spokes behind NAT (team devices; `atutuwej` is public
  but it costs nothing to set there too), so the hub can reach them through their NAT.
- **Per-device keys**; private keys are generated on the device and never leave it; the hub config
  on `atutuwej` is the single access list (removing a peer cuts that device off everywhere).
- **No traffic filtering in WireGuard** - it is an L3 pipe. Each host still controls who may log
  in (below); there is no relay host to administer.
- **The hub's site is the standby's site (revised 2026-12-30).** With the hub on `atutuwej`,
  a Halifax outage does not take the overlay down with the primary - finding 9's concern is
  answered for this shape. If the standby later moves to the BC offer, the hub moves with it.
- With the overlay up, `bgpc`'s `sshd` (currently 0.0.0.0:22, no firewall) becomes reachable from
  the overlay. `sshd` must therefore learn who may come from `10.254.0.0/24`; a
  `Match Address 10.254.0.0/24` block plus `AllowGroups dronefly-ops` is the smallest change, and
  `sshd -T` verifies it.

`atutuwej`'s `redbot` (or `<account>@bgpc` per bot, once workspaces are split) needs a key
authorised on `bgpc` over the overlay; the acceptance check on the standby is
`./setup.sh sync --from <account>@10.254.0.11 --from-dir /home/<account> --python 3.11.10 --dry-run`.

### 3. Production in Docker on `bgpc`

One image, one container per bot, built from that bot's own workspace, started through the same
`red@<Bot>.service` names the standby uses.

**Image.** `dronefly-bots/docker/Dockerfile`, built per bot by `bin/deploy_bot <Bot>` (a
`bin/build_image <Bot>` step). The build is staged from `git archive HEAD` of that bot's
checkouts (a dirty worktree cannot leak into the image; no `.git`, no `.venv`), laid out at the
same absolute paths as on the host - `/home/<account>/dronefly-monorepo`, `.../dronefly`, `...
/dronefly-core`, `.../dronefly-discord`, `.../dronefly-cli`, `.../dronefly-miner`,
`.../dronefly-doc`, `.../dronefly-bots`, `.../Red-DiscordBot` - so every absolute path in Red's
JSON and in `inatcog`'s cog path (`/home/<account>/dronefly`) stays valid inside the container.
The image is `python:3.11-slim` (pin the digest; production's interpreter is pyenv 3.11.10) with
uv pinned to the workspace's version; `uv sync --locked --no-dev` in that bot's monorepo creates
its `/home/<account>/dronefly-monorepo/.venv` from the same `uv.lock` the host venv uses. The
image runs as that bot's uid/gid with `HOME=/home/<account>`; OCI labels record each checkout's
commit, so "what is running" is answerable from the image. No build at run time:
`docker compose ... --no-build`.

**Compose** (`dronefly-bots/docker/compose.yaml`, the one shared copy): services named after the
instances (`Dronefly`, `Dumbo`, `Polistes`, `SeedWasp`), each:

- `image: dronefly-bot:<bot>` (plus a dated tag per build; rollback is retag + restart),
  `container_name: <Bot>`, `user: "<uid>:<gid>"` (that bot's account), `working_dir:
  /home/<account>/dronefly-monorepo`
- `command: [".venv/bin/python", "-O", "-m", "redbot", "<Bot>", "--no-prompt"]`, plus `--dev`
  for SeedWasp (the `RED_ARGS_SeedWasp=--dev` line from `red.env`)
- `env_file: /etc/systemd/system/red.env` (read by root when the unit starts the compose client;
  `INAT_*` and the rest reach the container unchanged; container env is visible only to
  root/docker-group). With `redbot` gone this file becomes `root:root 0600`.
- volumes, all at the **same absolute path** inside and outside, so Red's config and the
  host-side tools need no fork:

  | host path | mode | why |
  |---|---|---|
  | `/home/<account>/.local/share/<Bot>` | rw | instance data: `workspace.db` (+ `-wal`/`-shm`), `core/settings.json`, `cogs/` (Downloader cogs), `core/logs/` |
  | `/home/<account>/.config/Red-DiscordBot` | ro | `config.json` (paths only) |
  | `/home/<account>/.local/share/dronefly-core` | rw | `ratelimit.db` + `.lock` and the `api_requests.db` cache (finding 8); one shared source for Dronefly and SeedWasp if option 3 is chosen |
  | `/home/<account>/.local/share/pyinaturalist` | rw | the data pyinaturalist still writes there (legacy cache, taxon aggregates) |
  | `/home/<account>/.local/share/dronefly-miner` | ro | `taxa.db`, read by the cog; the miner stays on the host; one shared file mounted at each account's path is enough - do not duplicate it per bot |

- `restart: on-failure` - the Docker equivalent of the unit's `Restart=on-abnormal` plus
  `RestartForceExitStatus=26`: `,restart` (exit 26) comes back, `,shutdown` (exit 0) stays down
- `logging: driver: journald` - bounded, read as `journalctl CONTAINER_NAME=<Bot>`; Red's own
  `core/logs/latest.log` keeps rotating inside the data dir
- **no published ports** (the bots only dial out), `stop_grace_period` matching the current
  `TimeoutStopSec=10`

**Units.** On `bgpc`, `/etc/systemd/system/red@.service` becomes the wrapper from the new
`systemd/red-docker@.service`, installed under the same name: `Type=oneshot`,
`RemainAfterExit=yes`, `After=/Requires=docker.service`, `ExecStart=/usr/bin/docker compose -f
<shared ops checkout>/docker/compose.yaml up -d --no-build %I`, `ExecStop=... stop %I`. The
template needs no per-bot logic - the per-bot uid, home, image and mounts are in the compose
file. The four `red@<Bot>.service` instances stay enabled exactly as they are, so the verb is
identical on both hosts - `sudo systemctl restart red@Dronefly` means the container on the
primary and the native unit on the standby - and the team's existing instructions do not fork.
`systemctl restart` after a rebuild recreates the container because `dronefly-bot:<bot>` now
points at a new image id. The native unit stays in the repo as `systemd/red@.service` (the
standby's).

**What does not move.**

- Each bot's workspace checkout and host venv stays in `/home/<account>`: they are the build
  source, the `setup.sh sync` source on the primary, and what `backup_redbot`, `check_cogs` and
  `check_standby`'s probes run.
- `bin/backup_redbot` keeps its logic (discover instances from `config.json`, checkpoint each
  `workspace.db` from the host sqlite3 while the container holds it open, `redbot-setup backup`
  from the host venv); what changes is who runs it (section 1: one set per bot account, or a
  runner iterating the four accounts).
- Failover to the standby is unchanged: native `red@.service`, and `failover.toml`'s
  `start.unit` expectation still holds there. **The per-bot staging is lost in a failover**
  unless the standby also moves to per-bot workspaces (open question).

**Deploy on the primary** (operator today; see the open question on team deploy rights):
`bin/deploy_bot <Bot>` - update that bot's workspace to the chosen refs, build its image,
`systemctl restart red@<Bot>`. Staging is the point: deploy one bot, soak, then the rest.
**Rollback:** before the unit changes, retag the previous image and restart; after it, `systemctl
stop red@<Bot>`, restore the native `systemd/red@.service`, `systemctl daemon-reload`,
`systemctl start red@<Bot>`. Data is untouched: same paths, same Red version.

**One-time cutover per bot:** two copies of a token must never run at once, so stop the native
unit, start the container, verify the bot answers and the log is flowing, then go on; start with
`Polistes` or `Dumbo` and finish with `Dronefly` and `SeedWasp`. Pickerel is left out (disabled
audio bot); Apis/CuckooBee stay as `synrg`'s console instances.

### 4. Team access to `bgpc`: accounts, not the Docker socket

The two iNaturalist Discord team members already have SSH access and a sudoers rule for
`systemctl start|stop|restart red@<Bot>` on `atutuwej`. `bgpc` gets the same shape and no more.

- **Per-person accounts, key-only, overlay only.** One Unix account per person (created when the
  overlay is up), in the `dronefly-ops` group; not `redbot`, not in `docker`, not in `sudo`.
  `sshd` on `bgpc` gets a `Match Address 10.254.0.0/24` block admitting only that group (and the
  operator's own account if wanted), so an ops account cannot log in from the LAN and the
  household accounts keep their LAN access; `sshd -T` verifies it, `PasswordAuthentication` stays
  off.
- **The verbs are the standby's verbs.** Sudoers drop-in for the group:
  `%dronefly-ops ALL=(root) NOPASSWD: /usr/bin/systemctl start red@*, /usr/bin/systemctl stop
  red@*, /usr/bin/systemctl restart red@*, /usr/bin/systemctl status red@*` (unit-name wildcards,
  no shell). No `docker`. A `deploy` verb (`bin/deploy_bot`) is the natural
  next step and belongs behind a root-owned wrapper, never a script in a user-writable directory;
  for now deploy stays with the operator (open question).
- **Logs.** With `core/` `0700` the Red file logs stop being readable to anyone but the bot
  account (phase 0), so the journal is the team's log source on both hosts - `journalctl
  CONTAINER_NAME=<Bot>` on the primary, `journalctl -u red@<Bot>` on the standby - and the team
  accounts need `systemd-journal` on both. On `bgpc` that is read access to the whole host journal
  (there is no per-unit scoping for group members); acceptable for two trusted admins, or a narrow
  `journalctl` sudoers rule can replace it.
- **What a team account cannot read.** With phase 0 in place: no bot token (it lives in
  `core/settings.json` inside a `0700` dir, and `red.env` is root-only), no bot workspace or
  instance data, no Docker socket, no `redbot`/`synrg` login. What remains is the exposure of any
  shell on a household machine: world-readable files elsewhere and `/proc` cmdlines. `hidepid=2`
  on `/proc` closes the second (systemd 257 here has no `proc-hidepid.service`; the fstab option
  or a small remount unit is the mechanism - verify before relying on it) and it changes `ps` for
  every non-root user on `bgpc`, the operator's included. The stricter option is no host shell at
  all (forced-command accounts running only a small ops helper); a shell with `hidepid=2` is the
  recommended shape.
- **The roster and keys live with the operator**, not in this repo. Onboarding: (1) add the
  device's WireGuard public key to the hub config on `atutuwej`, (2) add the SSH public key to the
  person's account on `bgpc` (and its `dronefly-ops` membership), (3) test from the device over
  the overlay. Offboarding: remove the WireGuard peer (cuts the overlay everywhere), delete the
  account and keys on `bgpc`, and remove the existing standby access on `atutuwej`.

### 5. The standby (`atutuwej`)

- Stays **native systemd** (no Docker), and its existing team SSH + sudoers stays as the operator
  asked. Additions: the `dronefly0` peer, and the per-bot question below.
- **Sync.** The standby's account ssh's to the primary over the overlay:
  `./setup.sh sync --from <account>@10.254.0.11 --from-dir /home/<account> --python 3.11.10`, per
  bot. `check_standby` can keep its `synrg@atutuwej.wrweo.ca` path or move to
  `--remote synrg@10.254.0.12`.
- **Per-bot workspaces on the standby** (open question). Option A: leave `/home/redbot` as the
  one workspace it is today - a failover lands all four bots on that one environment and the
  staged per-bot refs are lost. Option B: four workspaces (no Docker needed: per-bot dirs and
  per-bot `red@<Bot>.service` units running `uv run --directory /home/<account>/dronefly-monorepo
  ...`), sync per bot, `check_standby` compares per bot - a failover then reproduces each bot's
  refs. B is the consistent end state and cheap on a host that runs nothing, but it doubles the
  standby's disk and is part of the `check_standby`/`hosts.md` rework. Recommended: B, after the
  primary's per-bot layout is proven; until then the standby mirrors one workspace and the
  "standby tracks production's actual refs" decision becomes per-bot only under B.
- `atutuwej` is shared with WRWEO: the only change there is the `dronefly0` interface (allow
  22/tcp from the overlay, nothing else inbound), plus per-bot workspaces if option B is taken.
  The public SSH the team already uses stays as it is.

### 6. Where the standby lives: `atutuwej` or the BC offer

- **The offer.** A Dronefly development team member offers colocation of the standby and/or the
  main bots at her home facility in BC: the hosts could be containerised there, and the grid is
  more stable (fewer storm-related outages a year than Halifax). She is not on the operational
  team today; she would be added if this went ahead, and would not need `atutuwej` access.
- **The operator's bias (stated 2026-12-30):** keep `bgpc` in Halifax as the primary - production
  updates stay a local deployment, which matters at the current pace of development - and take
  the offer for the **standby**. Revisit the primary's location when development slows and the
  bots are more stable.
- **What moves if the standby goes to BC** (which is why the standby's shape should wait on this
  decision):
  - the standby host in `hosts.md`, `check_standby --remote` and its default, the second
    `backup_redbot` mirror, and the far end of `setup.sh sync`;
  - the team's `atutuwej` access goes away (the WRWEO arrangement stays for other things);
  - the standby could be containerised like the primary - same image, same compose, same
    `red@<Bot>` units - which removes today's asymmetry (native standby, containerised primary)
    and makes the per-bot standby (section 5, option B) natural;
  - the host's owner is a team member, and the host holds backup tarballs and restored instance
    data, tokens included: full-disk encryption and the same "no shared accounts" hygiene as
    `bgpc` (section 4) apply, and her access scope (host the standby, or also control
    production?) is an open question;
  - the failover path must not depend on the primary's site (finding 9): either the BC host has
    its own ingress (a port forward on its router, as `atutuwej` is today), or the overlay hub
    moves to a neutral site such as the Azure VM. If BC hosting becomes primary later, the same
    forwarding arrangement at the BC hub is what makes it reachable; `hope` stays out.
- **Until it is decided**, nothing in this plan depends on which host it is: the overlay peer and
  the sync target are the same shape either way. The phase 1 hub choice should be revisited
  against finding 9 if the standby moves off the public internet.

### 7. Power: the edge needs an intelligent UPS

- **Today** there are two UPSs: `bgpc`'s newer, NUT-monitored CyberPower EC650LCD (the
  `ec650lcd` of the parked UPS-armed auto-failover plan), and a separate, older dumb APC under
  the Bell FTH hub (with its ONT) and the edge host `hope`, with no comms channel. The
  auto-failover plan therefore consumes only the primary's events (finding 10).
- **Why it matters:** the ONT + hub + `hope` are the primary's internet path, and with the
  overlay hub on `atutuwej` (revised 2026-12-30) the overlay itself survives a Halifax
  outage, but `bgpc` vanishes from it when its edge drops. When that UPS drops, the bots
  lose Discord and iNat while `bgpc` still has power, and nothing can report it; the
  "primary up, no network" case is invisible to the prep today.
- **Target:** an **intelligent, NUT-compatible UPS for the FTH/edge system** (`hope` + ONT +
  hub), sized for those loads, replacing the dumb APC when funds allow. Its `ONBATT`/`LOWBATT`/
  `ONLINE` can then feed alerts and the auto-failover prep, and its runtime becomes a known
  number instead of a guess.
- **Stopgap until then (used on the last failover):** when the Halifax systems are physically
  attended during an outage, hotspot `bgpc` through the operator's phone to get it temporarily
  operational and conclude the manual failover. The last failover needed it because the manual
  steps were taking too long; the standby sync in section 5 (and the parked *Standby: automate
  the decay* work) removes that delay, so the stopgap is a fallback rather than the plan.
- This is a hardware purchase (the operator's call, parked with the auto-failover plan), not a
  software phase; see open question 11.

## Access matrix (target)

| | operator (`synrg`) | team (`dronefly-ops`) |
|---|---|---|
| `bgpc` login | LAN (today); overlay if wanted | own account, key-only, overlay only |
| `bgpc` root / Docker socket | yes (`docker` group) | **no** |
| production control | everything | `sudo systemctl start/stop/restart/status red@<Bot>` - the standby's verbs |
| production logs | yes | journal (`systemd-journal`): `journalctl CONTAINER_NAME=<Bot>` / `-u red@<Bot>` |
| bot tokens, bot data, workspaces | yes (per-bot `0700` homes) | **no** |
| deploy (`bin/deploy_bot`) | yes | open question (wrapper) |
| standby access | yes | yes - existing SSH + sudoers, unchanged |
| overlay | own devices; hub config on `atutuwej` | own devices |
| WireGuard config | hub config on `atutuwej` | no |

## Order of work

- **Phase 0 - permissions (no new access; safe now).** On `bgpc`: `chmod 700` each instance's
  `core/` and `cogs/INatCog/` directories (owned by `redbot`; verify a fresh throwaway account
  cannot read `core/settings.json` or `workspace.db`, and that Red keeps writing). Tighten
  `red.env` to `root:root 0600` when `redbot` stops being needed. Record: the token, not only the
  process list, was the exposure.
- **Phase 1 - overlay (revised 2026-12-30: the hub is `atutuwej`).** Install `wireguard-tools`
  and `wg-quick@dronefly0` on `atutuwej` as the hub (UDP 51820 on the public IP); a `dronefly0`
  connection on `bgpc` as the speaking spoke (`endpoint 209.42.25.123:51820`,
  `PersistentKeepalive = 25`); no Bell FTH forward, no `hope`. Configs and the firewall
  posture: [`standby-overlay.md`](standby-overlay.md). Check: handshakes, the
  `ping 192.168.2.1` failure, `ssh redbot@10.254.0.11` from the standby, and
  `./setup.sh sync ... --dry-run`. Then one operator device peer; if the standby moves to the
  BC offer, re-home the hub there.
- **Phase 2 - per-bot accounts and workspaces on the primary.** Split **Dumbo and Polistes**
  first: create their accounts/homes and move (or re-init, then restore) each bot's workspace +
  instance data; run each under the existing native unit (`--monorepo`), verify data and
  commands. **Dronefly and SeedWasp wait for the rate-limiter decision** (section 1): either
  their two accounts share `dronefly-core`'s data dir (option 3) or they stay on one shared
  account (option 4). This is the step that changes `check_standby`, `backup_redbot`, `hosts.md`
  and the failover notes; land those changes with it. Doing this before Docker keeps one variable
  per step: the workspace migration is provable with the environment everyone already knows.
- **Phase 3 - Docker on the primary.** Build the images from the four workspaces, install the
  wrapper unit, move bots one at a time (Polistes/Dumbo first), verify logs, commands, backup and
  `check_standby`; keep the native unit file for rollback.
- **Phase 4 - team access on `bgpc`.** Accounts, `sshd` Match, sudoers, `systemd-journal`,
  `hidepid` if chosen; walk one team member through onboarding from their device; test the
  negatives (token unreadable, `docker` denied, household LAN unreachable, standby unchanged).
- **Phase 5 - deploy automation and standby shape.** `bin/deploy_bot`, the deploy-rights
  decision, per-bot standby (option B), `check_standby` per bot, docs.
- **Hardware, when funded (section 7).** Replace the edge's dumb APC with an intelligent UPS and
  teach the auto-failover prep to consume its events; until then the failover path keeps its
  independence from the edge (finding 9).

## Open questions (operator decisions)

1. **The hub**: `bgpc` itself (UDP 51820 forwarded on the Bell FTH hub - recommended), `hope`,
   or a neutral site (the Azure VM) so the overlay outlives a Halifax outage?
2. **Account names** (`dronefly`, `seedwasp`, `dumbo`, `polistes`?) - and is `redbot` retired on
   `bgpc` entirely?
3. **Team deploy rights**: run/restart only (recommended first), or also `bin/deploy_bot` behind
   a root-owned wrapper?
4. **Host shell on `bgpc`**: shell with `hidepid=2` (recommended), or forced-command accounts
   with an ops helper?
5. **Standby workspaces**: A, one workspace (failover loses the staging); or B, per-bot
   workspaces (recommended, later)?
6. **`systemd-journal` on `bgpc`** (whole-host journal read for the team) acceptable, or a narrow
   `journalctl` sudoers rule?
7. **`backup_redbot` per-bot shape**: one backup set per bot account, or one runner iterating the
   accounts?
8. **Unit names**: keep `red@<Bot>.service` on both hosts (recommended - one verb for the team),
   or name the primary's wrapper `dronefly-bot@.service`?
9. **The iNaturalist rate limiter** (finding 8, the *Constraint* in section 1): option 1 (separate
   quota pools from iNaturalist), 2 (Redis/Postgres backend), 3 (one shared SQLite dir for
   Dronefly and SeedWasp), or 4 (leave those two on one account)? And under 3, does the shared
   dir also hold the `api_requests.db` cache and the `taxa.db`?
10. **Where the standby lives** (section 6): stay on `atutuwej`, or take the BC colocation offer
    for the standby (Halifax primary for now either way)? If BC: is the host containerised like
    the primary, how is it reached when the primary's site is down - a port forward there or a
    neutral hub - and what is the host owner's access scope on the ops team?
11. **Edge UPS** (section 7): which intelligent UPS (and when, when funds allow) for the
    FTH/edge system, and should the auto-failover prep also consume its events - i.e. treat
    "primary has power but no network" as an outage signal?

## Follow-ups this creates

- `dronefly-bots/docs/hosts.md` (primary topology/service, an access section);
  `checklists/failover.toml` (per-bot refs, the containerised primary);
  `bin/check_standby` (per-bot comparison, container checks on the primary); the README's
  Hosting section; `.clinerules` (the "one environment" rule becomes per deployment; the
  `redbot`/`/home/redbot` references).
- The auto-failover plan's `systemctl disable red@<Bot>` still applies unchanged on both hosts;
  its backlog entry now points here for the edge's unmonitored UPS (section 7).
- If Pickerel is ever revived, its image needs the audio extras (ffmpeg and friends).
- Apis and CuckooBee (dev, `synrg`) stay console processes; nothing here changes them.
