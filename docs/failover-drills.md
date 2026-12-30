# Failover drills: the scenario matrix for run-throughs and team training

Status: drafted 2026-12-30. The automation this matrix tests (UPS-armed prep, freeze, the
standby's failover action, the soak and the failback) is a parked plan -
`dronefly-monorepo/docs/backlog.md`, *Automatic failover and failback*. The procedure that
exists today is the manual runbook `checklists/failover.toml`; the topology and the
cold-standby decision are `docs/hosts.md`.

Each scenario below says what it is for, how to stage it, what must happen (today by
hand, and once the plan is built) and what the pass looks like. The matrix doubles as the
acceptance list for the automation: a scenario with no automated answer is a work item,
and a scenario that cannot be staged is a missing seam.

## Ground rules

- **One live host per token, always.** Two copies of a bot token fight over the gateway
  session and both look broken. Every failover drill stops the other side first; a drill
  that skips it teaches the wrong reflex.
- **Announce anything longer than a blip** (`README.md`, *Routine restarts and the iNat
  check*). A single-bot move is seconds; a full failover run is the better part of an
  hour today.
- **Record the run.** Walk a drill that uses the runbook with `bin/run_checklist --report`;
  for the other scenarios keep a line each in `reports/failover-drills-<UTC>.md` naming
  the row, the date and what happened. A failed step becomes an automation, a check in
  `bin/check_standby`, or a line in `docs/hosts.md` - the runbook's post-flight rule.
- **What is already trusted in a drill (verified 2026-12-30):** the standby's checkouts,
  venv and workspace DBs follow the primary's every 10 minutes (`bin/publish_standby` ->
  `bin/apply_standby`; `bin/check_standby` 53/53); daily tarballs exist and restore
  (`bin/restore_redbot`); the 04:00 tarball is the fallback, not the continuity.
- **What is not built yet**, so the "when built" text is a specification: the fence, the
  host role markers and boot guard, the split-brain guard, the UPS prep hook, the
  standby's failover action, the soak and the failback.

## The matrix

### S1 - Single-bot move (the standing drill) - doable now

**Stages:** `sudo systemctl stop red@Dumbo` on the primary, `sudo systemctl enable --now
red@Dumbo` on the standby, a command in its guild, then the reverse (stop the standby's
first). This is the *Standby: automate the decay* drill; safe, seconds, do it often.

**Today:** the bot starts on the standby from the bundle state (checkouts, venv,
workspace DB from the last apply). The reverse leaves the standby's copy cold again.

**Pass:** the command answers on the standby; `bin/check_standby` is clean before and
after; no second copy is ever up.

### S2 - Clean failover with prep: the whole runbook, walked by hand - doable now

**Stages:** stop the four units on the primary (`sudo systemctl stop
red@Dronefly red@Dumbo red@Polistes red@SeedWasp`), wait past the failover threshold,
then walk `checklists/failover.toml` on the standby with `bin/run_checklist --report`.
Afterwards fail back by the same steps in reverse (stop the standby's four, start the
primary's, re-run the smoke checks).

**Today:** 35-50 minutes by hand; the runbook is the procedure. This is the drill that
finds the stale steps in the runbook itself.

**When built:** the same outage armed by the prep, decided on the standby, carried and
served in minutes; `check_standby` before it must be clean (pre-flight 2).

**Pass:** a real command answers from the standby; a `check_standby` run is clean on both
sides after the failback; `reports/failover-<UTC>.md` exists and every improvisation in
it became a change.

### S3 - Blip: ONBATT then ONLINE before anything else - doable now

**Stages:** `upscmd -l ec650lcd` shows the battery test; `upscmd ec650lcd
test.battery.start.quick` (or a real mains dip) makes the UPS raise `ONBATT` and then
`ONLINE`; watch `journalctl -t nut-notify` (the hook `/etc/nut/nut-notify.sh` logs).

**Today:** nothing happens: the primary keeps running on battery, the bots never go
down. The hook's `ONBATT` case is the empty stub where the prep goes.

**When built:** the prep arms (fence, role marker -> standby, fresh backup, final
publish) and the `ONLINE` before the threshold disarms it. Nothing else.

**Pass:** no bot outage, no role change left behind, `check_standby` clean.

### S4 - Hard crash with no prep (the case the plan exists for) - doable now

**Stages:** pull the primary's power (or `sudo poweroff -f` it) without letting NUT
signal anything - a dead UPS, a cut cable, a halted box. The standby only sees the
bundle stream stop: the next publish never arrives.

**Today:** the operator notices, confirms the primary is gone (see the runbook's
pre-flight: the bundle's `published_at` age, plus a check from a session that can
actually reach `bgpc`), walks the runbook. The workspace DB is the last bundle's
(minutes-old), not the 04:00 tarball's, because `apply_standby` already put it there.

**When built:** the standby's burn-down of the same two signals (armed by the prep *or*
the silence past the threshold) freezes, carries the last bundle, restores the rest from
the newest tarball, starts an instance and proves it, and sets its role to primary.
Nothing may require the prep to have arrived.

**Pass:** the same as S2, without any step that only the prep could provide.

### S5 - Network outage only (primary up, link down): the split-brain case - needs automation

**Stages:** cut the primary's outbound network while it stays powered - the edge UPS
(or the FTH hub) drops, so `bgpc` still runs its bots but nothing reaches Discord and
no bundle goes out. The standby sees silence and cannot tell this from S4; the primary
can reach neither Discord nor the standby.

**Today:** the operator is the guard: a host that still answers locally must not have its
token started elsewhere. The plan's `Decisions` say the primary-up-no-network case is not
an outage signal yet (the edge's power is unmonitored - `docs/team-operations.md` §7).

**When built:** the guard refuses a failover that only silence asks for when the primary
is still reachable some other way (the mutual check / lease), and the primary's boot
guard refuses to start if the standby says it serves. This is the one scenario a drill
cannot cheaply stage on the live pair: stage it on test hosts, or with the lease in a
dry-run mode.

**Pass:** no failover while the primary still answers; if the partition heals with both
sides having decided to serve (the hole the plan names), recovery is a written procedure,
not an improvisation (S12).

### S6 - The primary returns mid-soak - needs automation

**Stages:** while a failover is being served from the standby (S2/S4), restore power to
the primary - the classic storm pattern: the first restoration is followed by another
drop.

**Today:** the operator must not let the primary's units start (they are enabled!) - the
supervisor stops them or keeps them disabled. This is the split-brain that the disabled
units of the armed prep exist to prevent.

**When built:** the primary boots with its units still disabled (prep) or its boot guard
refuses (no boot without a role marker that says it serves); the standby watches the
primary's heartbeats (bundles resume, `upsc` via the manifest shows `OL`) continuously
for the soak; any `ONBATT` or reboot restarts the clock.

**Pass:** the primary's four units never start while the standby serves; the soak
restarts on each drop and only completes after real stability.

### S7 - The standby is not fit to take over - doable now

**Stages:** before a drill, make `check_standby` fail on purpose: stop a bundle tick, or
fill the standby's disk, or hand-corrupt a bundle snapshot (its sha256 then does not
match the manifest).

**Today:** pre-flight 2 catches an unclean audit; `bin/apply_standby` refuses a torn
bundle (sha mismatch) or a schema mismatch and leaves the DBs alone. The failover must
not start from a state the audit failed.

**When built:** the decision function checks the audit (including the bundle age and the
freeze state) and refuses, loudly, instead of half-applying.

**Pass:** the refusal is explicit and the operator is told what to fix; no half-carried
state.

### S8 - No bundle at all / the publish timer is dead - doable now

**Stages:** stop `standby-publish.timer` on the primary (or delete the standby's
`~/standby-sync`) and pretend an outage.

**Today:** `check_standby`'s `bundle` group fails (no manifest / age > 2h);
`apply_standby` refuses with no manifest. The standby's data is then only as old as
the last good bundle.

**When built:** the failover decision must not confuse "no fresh bundle" with "primary
gone"; the audit tells the two apart (a stopped timer on a live primary is a different
failure from a dead primary).

**Pass:** refused, with the age printed and the reason named.

### S9 - Failback, clean and lossy - doable now (by hand); reverse carry needs automation

**Stages:** after a served failover, bring the primary back and fail back: stop the
standby's four first, then start the primary's; compare the primary's workspace DB with
the standby's snapshot (whose permanent rows did the outage change?).

**Today:** by hand from the runbook. The lossy variant - the primary crashed before its
last writes reached the standby's last bundle - needs the standby's snapshot carried back
before the primary starts; today that is a manual copy from the standby (the primary
can fetch it - the direction that works is primary -> standby).

**When built:** the failback does the reverse carry in the same one-way operation, and
only unfreezes after the primary is proven serving and the standby is aligned from it.

**Pass:** the primary's DB equals the snapshot the outage ran on; the standby reports
`aligned`; `check_standby` clean; permanent writes are accepted again.

### S10 - UPS paths: LOWBATT/FSD and the battery-test drill - partly doable now

**Stages:** the `test.battery.start.deep` drill (the UPS should raise `ONBATT`, then
`ONLINE`); a real low-battery shutdown is the low-frequency end. The journal record of
`nut-notify` has `ONBATT`/`ONLINE` (and `COMMBAD`/`COMMOK`) on 2026-10-18, 11-06, 11-07,
11-20 (one of them 1h07m on battery) and 12-09 - but **no `LOWBATT` or `FSD` yet**.

**Today:** editing `upsmon.conf`/the hook needs root; the hook `/etc/nut/nut-notify.sh`
is the NUT event handler (`NOTIFYTYPE` in `ONBATT`/`ONLINE`/`LOWBATT`...).

**When built:** the same hook starts the prep with a dry-run switch so the battery test
does not fail over; and a `LOWBATT`/`FSD` path that finishes what remains and lets the
primary go down.

**Pass:** a battery test produces the arm, then the disarm, with no failover; the
`LOWBATT` path (if staged) is the armed prep `S6` without the return.

### S11 - Automation failure modes - needs automation

**Stages:** think of every moving part failing mid-run: the prep script crashes between
two steps; the timer is not running (the redbot user manager down - no
`/run/user/<uid>`); an ssh key is missing; rsync fails with the link flapping; a bundle
tick is missed. Also the mundane one: a re-publish lands while the standby is serving.

**When built:** every step is idempotent and every refusal is loud (fail closed, notice
the operator); the state lives in the role marker, fence and bundle, not in a script's
memory. The standby's timer must stand down while it serves as the primary.

**Pass:** each injected failure leaves a state the next run or the operator can pick up
from: no half-frozen host without a notice, no half-carried DB, no silent stop.

### S12 - Partition heals with two hosts claiming to be primary - needs automation

**Stages:** only after S5 has been staged: a partition in which both hosts decided to
serve (the plan's hole: the primary never saw the prep, the standby timed out). Heal the
partition.

**When built:** recovery is written: stop one side's four units (decided by which DB is
the one to keep - show the snapshots), unfreeze, re-align the standby from the primary
with the bundle, `check_standby` clean, roles set back.

**Pass:** one host serves; the other is cold and aligned; nothing is merged silently.

### S13 - Operator access from away from the desk: the phone and the laptop - doable now

**Why it is a scenario:** an outage is exactly when the operator is least likely to be at
their desk; the phone is the out-of-band tool. A failover that only works from the desk's
ssh session is not one you can run from a cell network at 03:00.

**Stages:** from the **phone** (on a cell network, not household wifi) and from the
**laptop** (on a public hotspot), over ssh, and - once the overlay exists - as WireGuard
peers of the hub (`atutuwej`): `ssh synrg@atutuwej.wrweo.ca`, then
`~/dronefly-bots/bin/check_standby`, read `~/standby-sync/deployed.json`, and
`sudo systemctl status red@Dronefly` on the standby. Use the regular phone client,
**Termius**; the legacy **JuiceSSH Pro** is a fallback, not the plan.

**Today:** at the last outage the phone had **no** ssh keypair authorized on `atutuwej`
(wrweo) - the laptop and `bgpc` did. Each phone client carries its own ssh identity, so
authorize Termius's key on `atutuwej` (in `~/.ssh/authorized_keys` of the account) and
confirm the same hosts and keys work there; JuiceSSH Pro is no longer actively supported,
so whatever is still used only there (it has features Termius lacks, e.g. swiping to
type) should move to Termius and the old client be retired. The laptop's key is already
authorized. When the overlay is up, both devices also get WireGuard keys of their own
(overlay addresses 10.254.0.20-29) - per device, never copied from the desk.

**When built:** the phone and laptop are overlay peers of the hub, so they reach `bgpc`
over the tunnel (`10.254.0.11`) too; device peer keys are added to `atutuwej`'s hub
config.

**Pass:** both devices reach `atutuwej` and run the audit and the standby status over a
non-household network; the phone's authorized key is Termius's, and nothing the
run-through needs is only in JuiceSSH.

## Team training: what an operations team member should be able to do

The two trusted members of the iNaturalist Discord team already have SSH + `sudoers` for
start/stop/restart of the standby units; that is the access the training needs.

1. **Run the audit and read it.** `~/dronefly-bots/bin/check_standby` on the standby
   (or from the primary), the `bundle`/`repos`/`env` groups and the exit code.
2. **Know the one rule**: never two live copies of the same token; the standby's units
   are enabled-but-stopped when cold. Stop first, start second.
3. **Walk the manual failover** (`checklists/failover.toml`, `bin/run_checklist`) on a
   drill (S1 or S2): pre-flight, restore, env, start one, prove it, publish.
4. **Read the bundle**: `~/standby-sync/deployed.json` - what production ran, when it was
   published, and how its age (and the pre-flight) tell "primary gone" from "primary is
   up".
5. **Escalate**: the operator (the support server), and what to write down (the drill
   report, the post-flight).

Training sessions walk S1 and S2 first; the rest of the matrix is read through so the
team knows which way the automation is meant to go and what a refusal looks like.
