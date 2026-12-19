export type Sha256Digest = `sha256:${string}`;

/** Hash the exact bytes of an artefact, without decoding or normalizing them. */
export async function digestBytes(bytes: Uint8Array): Promise<Sha256Digest> {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", Uint8Array.from(bytes));
  const hex = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
  return `sha256:${hex}`;
}

/** Compare an artefact with a recorded digest; this does not authenticate the artefact. */
export async function verifyDigest(bytes: Uint8Array, expected: string): Promise<boolean> {
  if (!/^sha256:[0-9a-f]{64}$/.test(expected)) {
    throw new TypeError("Expected sha256: followed by 64 lowercase hexadecimal characters");
  }
  return await digestBytes(bytes) === expected;
}
