# The container gate

MILESTONES Phase 2 asks for one thing in a sentence: *a fresh clone on a clean machine or
container reproduces one acceptance and one rejection; `doctor` output archived; no step
depends on the author's environment.* The in-repo rebuild read (`collect.py --rebuild`) proves
a fresh clone on **this** host. This directory proves the other half, in a container.

```sh
sh eval/container/reproduce.sh   # builds the image, runs the gate, rewrites the read
sh eval/container/check.sh       # offline: is the archived read still about this toolkit?
```

`reproduce.sh` is the expensive half and needs docker and network once. It:

1. builds `debian:bookworm-slim` with only `python3`, `git`, and CA certificates;
2. refuses to run if `realm/`, `bin/`, or `setup.py` are dirty, because the read names a commit;
3. clones the repository **inside** the container, so the host's `.tools`, `~/.realm`, keybase,
   and `__pycache__` cannot take part;
4. runs `realm doctor` with an empty `HOME` (expects exit 3), provisions the pinned toolchain
   from the release and the pinned commit, and scaffolds `agreement` and `service-agreement`;
5. runs `realm test` in both, which must read `GATES 4/4`, and `realm doctor` in both (exit 0);
6. reads the chain cases out of the project's build record: one accepted fulfillment and one
   rejection naming `unauthorized fulfiller`, with the state read back after each;
7. writes `eval/reads/container-gate.txt` with the commit, exit, image id, and the transcript.

`check.sh` is what criterion RB3 cites, and it is cheap enough for `collect.py`. It fails when
the archived commit is not in the repository, when the archive did not exit 0, when any required
line is missing, or when `realm/`, `bin/`, or `setup.py` changed between the archived commit and
HEAD. A toolkit change therefore costs the point until someone runs the gate again, and a stale
archive cannot pass quietly.

## What this gate does not prove

- One base image (Debian bookworm, amd64). macOS and arm64 hosts are untested here.
- The chain is the toolkit's disposable local node, not a public network.
- `realm init` downloads the pinned toolchain from the same URLs every time; a hostile mirror is
  a supply-chain question this gate does not answer, only the digest check does.
