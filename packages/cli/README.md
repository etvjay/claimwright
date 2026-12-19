# Claimwright CLI

Scaffold, test, review evidence, and plan Gno.land deployments without cloning
the Claimwright repository. This release requires Node 22+, Python 3.10+, and Git
for the pinned Gno source. The pinned Gno toolchain is a Linux x86-64 build, so the
package installs on any platform but `init --provision` and `doctor` refuse to
provision it elsewhere and name the host they found.

This package is not published yet. To try a locally built tarball:

```sh
npx --yes --package /absolute/path/to/claimwright-0.1.0.tgz -- claimwright patterns
npm install --save-dev /absolute/path/to/claimwright-0.1.0.tgz
npx claimwright init ./agreement --pattern agreement --provision
cd agreement
npx claimwright doctor
npx claimwright test
npx claimwright verify --capsule ./capsule.json
npx claimwright deploy --network onyx
```

Installation does not download the Gno toolchain. `init --provision` or
`doctor --provision` gets
the pinned binaries and source explicitly; existing pins are verified before
use. `init` creates a new, project-scoped test keybase. The deploy command
above only prints a plan. Do not add `--broadcast` without explicit approval.
Before scaffolding, `doctor --provision` can finish provisioning but still
report a missing project and exit 1.

The package runs the same runtime as the checkout's `bin/realm`, and presents
itself as `claimwright` in `--help`, `--version` and `doctor` output. Optional
container pod modes require Docker.

Maintainers: run `npm pack` from this directory to build the tarball.
`sh scripts/smoke.sh` checks the tarball using an already provisioned toolchain
at `REALM_HOME` (or the default `~/.realm`). It makes no public transactions.
