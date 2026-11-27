# Putting a game into the lab

The game runs in the lab's cluster ([my-homelab](https://github.com/zxibizz/my-homelab) `k8s/`, applied by Flux from
`main`) and is public at `https://<app>.games.bubas.cc`. Pipes (2026-11-27) went this way:

1. Tag `v0.1.0` in the game: GitHub Actions builds `ghcr.io/zxibizz/<app>-game:0.1.0`. Check that it pulls without a
   login (a public repository makes a public package).
2. A free address in `10.99.30.100–199` (the cluster's pool): not in any `lbipam.cilium.io/ips` of `k8s/`, and
   `kubectl get svc -A` agrees.
3. `my-homelab`: `k8s/apps/<app>-game/<app>-game.yaml` from `k8s-app.yaml` (`__APP__`, `__TITLE__`, `__IP__`,
   `__VERSION__`; the repository comments in Russian), the two blocks of `flux-images.yaml` at the end of
   `k8s/flux/images.yaml`, `flux-sync.yaml` at the end of `k8s/flux/homelab-sync.yaml`; `k8s/check.sh` → OK; push.
4. Apply the two Flux files once (`kubectl apply -f k8s/flux/homelab-sync.yaml -f k8s/flux/images.yaml`) and ask
   Flux to reconcile instead of waiting for its interval.
5. Caddy on OPNsense: a subdomain `<app>.games.bubas.cc` of the domain `*.games.bubas.cc` (no DynDns: the DNS is the
   shared `CNAME *.games` in Cloudflare) and a handle `reverse_proxy <ip>:8080`; reconfigure restarts Caddy (~15 s).
6. Check: `https://<app>.games.bubas.cc/healthz` from the LAN and from outside, the page in a browser.
7. The external probe in `k8s/apps/monitoring/probes/homelab_probes.py` (`EXTERNAL`), once the site answers.
8. The docs ([my-homelab-docs](https://github.com/zxibizz/my-homelab-docs)): `services/<app>-game.md`, the tables in
   `services/caddy.md`, `services/cilium.md`, `README.md`, `CHANGELOG.md`.
