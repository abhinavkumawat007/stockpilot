import { generateKeyPairSync, randomUUID } from "node:crypto";
import { writeFileSync } from "node:fs";
import { join } from "node:path";

const target = process.argv[2];
const { privateKey, publicKey } = generateKeyPairSync("ec", { namedCurve: "prime256v1" });
writeFileSync(join(target, "private.jwk"), JSON.stringify(privateKey.export({ format: "jwk" })), { mode: 0o600 });
writeFileSync(join(target, "public.jwk"), JSON.stringify({
  ...publicKey.export({ format: "jwk" }), kid: "stockpilot-inventory-test", alg: "ES256", use: "sig",
}));
writeFileSync(join(target, "zero-subject"), randomUUID());
