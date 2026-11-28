# Vendored lab readers

These are the five readers the recalc needs, copied from the kb vault on
**2026-11-28** so a clone of this repo can reproduce the numbers without the
vault. The vault is the source of truth; these are a pinned, disposable copy.

Source: `~/projects/kb/scripts/lab/` — the vault is not a git repository at its
root, so there is no commit to pin. The hashes below are the pin. If the scripts
move, re-copy from the vault and update this file; do not edit the copies in
place.

| file | sha256 |
| --- | --- |
| `usage.py` | `2593e1f6066ce2af113fa6051428214238b7d74903713108a6c009d67695a905` |
| `cost.py` | `70ad2e7f804038c09831cf5453913df5a1d2838036a53c7fd3b31288cb49572f` |
| `rotation.py` | `ca7bab3febc674579645d0476f36679535aa8543d9e33590916def610d8b4750` |
| `rebuild-pitch.py` | `bfbd8b87c1e1ad14d3529f7ef8fac26c8bdf3ba2b7384ce0871bb715971c0759` |
| `prices.py` | `f45339d76f5a81367fbe9ebcc9fc85c294cec140d2fbc8ebbd4847508e710a23` |
| `tool-inventory.json` | `6235baaa12e98ae8022a3e358d354dc576349c212f79cb077cba8e98847043ab` |
| `fixtures/rebuild/le-sites-measurements.json` | `22c1c42661cf46e7b09e09c81fd16e46441f7b1dce46feb0839f4bcde32bc915` |

The recalc uses these by default (`LAB_DIR=/lab/site/vendor/lab`). To run
against a live vault instead, mount it and set `LAB_DIR=/lab/kb/scripts/lab`.
