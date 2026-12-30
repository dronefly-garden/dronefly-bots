# The standby overlay: WireGuard with the standby as hub (decided 2026-12-30)

`bgpc` sits behind the Bell Giga Hub, which forwards a port to one host only - not per
source IP - and the operator does not want to spend `bgpc` (or a Bell rule) on a host
firewall to gate what a forward would expose. The standby is already public
(`209.42.25.123`), already key-only SSH with `fail2ban`, and hosting UDP is one more
socket: **so the overlay's listening end is `atutuwej`**, and `bgpc` dials out.

- **atutuwej = hub**: `wg-quick@dronefly0`, UDP 51820 on the public IP. No port forward
  anywhere (it is the server); no `hope`.
- **bgpc = spoke**: a WireGuard profile *outbound* to `209.42.25.123:51820` with
  `PersistentKeepalive = 25` - NAT-friendly, so when `bgpc` comes back the tunnel comes
  up by itself, and `bgpc` needs no inbound port and no firewall.
- **Everything that needs standby -> primary then goes over `10.254.0.11`**: the failover
  soak's live poll (`ssh`, `upsc ec650lcd`, boot id), `setup.sh sync --from`, and the
  runbook's "is the primary really gone" check.

This revises the parked `docs/team-operations.md` plan's overlay shape (its §2 and its
Phase 1): same subnet (`10.254.0.0/24`), interface name (`dronefly0`) and addresses
(`bgpc` 10.254.0.11, `atutuwej` 10.254.0.12), but the hub moved to `atutuwej`. That
also puts the overlay at the standby's site: a Halifax outage no longer takes the
overlay down with the primary (team-operations finding 9). Team members, when the time
comes, peer with the hub on `atutuwej` the same way.

## The shape

| address | node | notes |
|---|---|---|
| 10.254.0.12 | `atutuwej` | **hub**; UDP 51820 on the public IP; `wg-quick@dronefly0`; `net.ipv4.ip_forward=1` only when team peers are added |
| 10.254.0.11 | `bgpc` | spoke; outbound to `209.42.25.123:51820`; `AllowedIPs = 10.254.0.0/24`; `PersistentKeepalive = 25` |
| 10.254.0.20-29 | operator devices | later, peers of the hub |
| 10.254.0.30-59 | team members | later, peers of the hub (`/32` each; roster with the operator) |

The rules from `team-operations.md` §2 still apply: only `10.254.0.0/24` is routed (never
`0.0.0.0/0`); per-device keys, never in this repo; the overlay is not a back door into
the household LAN (from an overlay peer, `ping 192.168.2.1` must fail); `sshd` on `bgpc`
learns who may come from `10.254.0.0/24` when team peers are added (`Match Address` +
`AllowGroups dronefly-ops`; nothing to change for the standby link alone).

## Install

Keys are generated on each host and never leave it.

On `atutuwej` (as `synrg`, with `sudo`; `wireguard-tools` is a candidate in trixie):

    sudo apt-get install -y wireguard-tools
    sudo -i
    umask 077
    cd /etc/wireguard
    wg genkey > atutuwej.key
    wg pubkey < atutuwej.key > atutuwej.pub

On `bgpc` (as `synrg`, with `sudo`; `wireguard-tools` and the module are already there,
from `bg-debian`):

    sudo -i
    umask 077
    cd /etc/wireguard
    wg genkey > bgpc.key
    wg pubkey < bgpc.key > bgpc.pub

Then the hub config on `atutuwej` - `/etc/wireguard/dronefly0.conf` (mode 0600):

    [Interface]
    Address = 10.254.0.12/32
    ListenPort = 51820
    PrivateKey = <atutuwej.key>

    [Peer]
    # bgpc
    PublicKey = <bgpc.pub>
    AllowedIPs = 10.254.0.11/32

    systemctl enable --now wg-quick@dronefly0

And the spoke on `bgpc` - either a `wg-quick` config `/etc/wireguard/dronefly0.conf`
(mode 0600), the same shape as above:

    [Interface]
    Address = 10.254.0.11/32
    PrivateKey = <bgpc.key>

    [Peer]
    # atutuwej hub
    PublicKey = <atutuwej.pub>
    Endpoint = 209.42.25.123:51820
    AllowedIPs = 10.254.0.0/24
    PersistentKeepalive = 25

    systemctl enable --now wg-quick@dronefly0

or, matching the box's existing `bg-debian` convention, a NetworkManager connection
named `dronefly0` (same keys/endpoint/allowed-ips/keepalive; IPv4 manual `10.254.0.11/32`
with `never-default`, IPv6 disabled). Pick one - do not run both on the same interface.
`bgpc`'s existing `/etc/wireguard` is not mine to read; clear out anything stale there
first if it conflicts.

## Firewall and exposure on `atutuwej`

Present state (2026-12-30): no host firewall is active on either host (`ufw` inactive,
`nftables` inactive; `fail2ban` active on `atutuwej`); `sshd` is key-only
(`PermitRootLogin no`, `PasswordAuthentication no`); open on `atutuwej` besides SSH are
apache's 80/443 (wrweo.ca, blufftrail.ca) and the WRWEO DNS on UDP/TCP 53 on
`209.42.25.123`.

- **The new socket is quiet by design.** WireGuard does not answer unauthenticated
  packets - no handshake, no error, no reply - so an open UDP 51820 is not a scan or
  spoofing target; the cryptographic handshake is the access control. Opening it alone
  is a small step.
- **A source-IP allowlist is optional and brittle.** If wanted (home WAN, operator phone
  hotspot, maybe `hope`), restrict UDP 51820 to those sources in `nftables` (a named
  set you edit when the Bell address moves) - but the household IP is dynamic, and a
  stale rule fails the tunnel in a way that looks exactly like an outage. Leaving 51820
  open is defensible; the keys are the lock.
- **Do not switch on a default-deny host firewall on `atutuwej` casually**: it is the
  shared WRWEO VM (apache, DNS on 53, whatever else the trail group runs there). If one
  is wanted, add explicit rules first, read `nft list ruleset` before and after, and
  change the policy in a separate, deliberate step.
- **Nothing to change on the Bell hub.** The tunnel is outbound from `bgpc`.

## Verify

1. `wg show` on both hosts: a handshake under two minutes old and bytes moving on the
   peer's line (on the hub, bgpc's line shows the WAN address of the household).
2. From `atutuwej`: `ping -c1 10.254.0.11`; from `bgpc`: `ping -c1 10.254.0.12`.
3. Not a back door: from `atutuwej`, `ip route get 192.168.2.1` must leave by `eth0`, not
   `dronefly0` (the same check from a team peer is `ping 192.168.2.1` failing).
4. The link the failover plan needs. On `atutuwej` as `redbot`, make sure it has a key
   (`ls ~/.ssh/id_ed25519.pub`, else `ssh-keygen -t ed25519 -N '' -f
   ~/.ssh/id_ed25519`), append that public key to `/home/redbot/.ssh/authorized_keys` on
   `bgpc`, then from `atutuwej`: `ssh-keyscan 10.254.0.11 >> ~/.ssh/known_hosts` and
   `ssh -o BatchMode=yes redbot@10.254.0.11 true`.
5. With that, the old sync acceptance works: on the standby,
   `./setup.sh sync --from redbot@10.254.0.11 --dry-run`; and the failover pre-flight can
   again be a live `ssh -o ConnectTimeout=5 redbot@10.254.0.11 true` (the bundle age
   stays the check when the overlay is down).
