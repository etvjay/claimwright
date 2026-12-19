# Local walkthrough

Use a fresh, disposable directory and an absolute path to a trusted local Claimwright
tarball. These commands do not use a public signing key or send a public transaction.

```sh
npm init -y
npm install --no-audit --no-fund --save-dev /absolute/path/to/claimwright-0.1.0.tgz
npx --no -- claimwright patterns
npx --no -- claimwright patterns show agreement
```

## Refusal: missing toolchain

From the npm workspace, point the CLI at an absent toolchain home for this command only:

```sh
REALM_HOME="$PWD/empty-toolchain" npx --no -- claimwright init ./blocked --pattern agreement
```

Expect exit 3, `toolchain is not provisioned`, and no `./blocked` or `./empty-toolchain`
directory. Stop if you get a different result. Don't create those directories to work around
the refusal. If the normal toolchain home is also missing the pin, ask before provisioning.

## Working example: scaffold to unsigned plan

Use the already provisioned toolchain, or, if the user approved downloading the pin, append
`--provision` to `init`. Run the commands in order and stop if one fails:

```sh
npx --no -- claimwright init ./agreement --pattern agreement
cd agreement
npx --no -- claimwright doctor
npx --no -- claimwright test
npx --no -- claimwright verify --capsule ./capsule.json
npx --no -- claimwright deploy --network onyx --json
```

Expect `GATES 4/4` including acceptance and the unauthorized fulfiller refusal. The verify
output includes a `sha256:` manifest digest. The Onyx JSON plan has six steps for this starter,
`chainid` set to `onyx-1`, `broadcast` set to `false`, and an empty `transactions` array.

## Debugging: reproduce a local failure

Only in the disposable agreement scaffold above, introduce a syntax error. The second command
should exit 1 and write a bundle. Run replay **before** changing the source again:

```sh
printf '\nthis is not valid Gno\n' >> agreement.gno
npx --no -- claimwright test
npx --no -- claimwright replay last
```

Expect `reproduced: true` in the replay JSON. Leave the intentional failure in the throwaway
scaffold; do not apply it to anyone's working project. If the source is edited before replay,
the CLI refuses with exit 3 and `sources changed since the bundle was written`. Run a fresh test
after an intentional edit rather than trying to replay stale evidence.
