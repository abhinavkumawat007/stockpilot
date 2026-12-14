import { createHash, createHmac, createPrivateKey, createPublicKey, sign, type JsonWebKey, randomBytes, randomUUID } from "node:crypto";
import { createServer } from "node:http";

export const siteOrigin = "http://127.0.0.1:3101";
export const authOrigin = "http://127.0.0.1:54321";
export const testKey = "sb_publishable_playwright_fixture_only";

function encode(value: object) {
  return Buffer.from(JSON.stringify(value)).toString("base64url");
}

// Loopback-only Auth fixture for the installed SDK. No project accounts or mail
// are involved. The app still has to exchange the actual PKCE verifier.
export function createProvider(options?: { subject?: string; signingJwk: JsonWebKey }) {
  const user = { id: options?.subject ?? randomUUID(), email: "operator@example.test", role: "authenticated" };
  const state = {
    email: user.email,
    password: "Test!" + randomUUID(),
    callback: "",
    refreshes: 0,
    logouts: 0,
    expireSession() {
      const expired = session(-60);
      access = refresh = "";
      return { ...expired, expires_at: Math.floor(Date.now() / 1000) - 60 };
    },
  };
  let challenge = "";
  let method = "password";
  let code = "";
  let access = "";
  let refresh = "";
  const signingKey = randomBytes(32);

  const asymmetric = options ? createPrivateKey({ key: options.signingJwk, format: "jwk" }) : null;
  const kid = "stockpilot-inventory-test";
  const jwk = asymmetric ? { ...createPublicKey(asymmetric).export({ format: "jwk" }), alg: "ES256", kid, use: "sig" } : null;

  function session(expiresIn = 3600) {
    const now = Math.floor(Date.now() / 1000);
    const claims = {
      sub: user.id,
      email: user.email,
      aud: user.role,
      iss: (asymmetric ? "https://inventory-fixture.example.test" : authOrigin) + "/auth/v1",
      amr: [{ method, timestamp: now }],
      exp: now + expiresIn,
    };
    const token = encode(asymmetric ? { alg: "ES256", typ: "JWT", kid } : { alg: "HS256", typ: "JWT" }) + "." + encode(claims);
    const signature = asymmetric
      ? sign("sha256", Buffer.from(token), { key: asymmetric, dsaEncoding: "ieee-p1363" })
      : createHmac("sha256", signingKey).update(token).digest();
    access = token + "." + signature.toString("base64url");
    refresh = randomUUID();
    return {
      user,
      access_token: access,
      refresh_token: refresh,
      expires_in: expiresIn,
      token_type: "bearer",
    };
  }

  const server = createServer(async (request, response) => {
    const { pathname, searchParams } = new URL(request.url ?? "/", authOrigin);
    const route = request.method + " " + pathname;
    const send = (body: object, status = 200) => {
      response.writeHead(status, { "Content-Type": "application/json" });
      response.end(JSON.stringify(body));
    };
    if (route === "GET /auth/v1/.well-known/jwks.json" && jwk) return send({ keys: [jwk] });
    if (request.headers.apikey !== testKey) return send({}, 401);
    let raw = "";
    for await (const chunk of request) raw += chunk;
    const body: Record<string, string> = raw ? JSON.parse(raw) : {};

    if (route === "POST /auth/v1/signup" || route === "POST /auth/v1/recover") {
      const destination = searchParams.get("redirect_to");
      if (
        destination !== siteOrigin + "/auth/callback" ||
        body.email !== user.email ||
        body.code_challenge_method !== "s256" ||
        !body.code_challenge
      ) {
        return send({}, 400);
      }
      method = pathname.endsWith("/signup") ? "signup" : "recovery";
      if (method === "signup" && body.password !== state.password) return send({}, 400);
      code = randomUUID();
      challenge = body.code_challenge;
      state.callback = destination + "?code=" + code;
      return send(method === "signup" ? user : {});
    }

    if (route === "POST /auth/v1/token") {
      switch (searchParams.get("grant_type")) {
        case "pkce":
          if (
            code && body.auth_code === code &&
            createHash("sha256").update(body.code_verifier ?? "").digest("base64url") === challenge
          ) {
            code = "";
            return send(session());
          }
          break;
        case "password":
          if (body.email === user.email && body.password === state.password) {
            method = "password";
            return send(session(asymmetric ? 3600 : 10)); // Exercise cookie rotation inside the SDK refresh window.
          }
          break;
        case "refresh_token":
          if (refresh && body.refresh_token === refresh) {
            state.refreshes++;
            return send(session());
          }
      }
      return send({ error_code: "invalid_credentials", msg: "Invalid login credentials" }, 400);
    }

    if (!access || request.headers.authorization !== "Bearer " + access) return send({}, 401);
    if (route === "GET /auth/v1/user") return send(user);
    if (route === "PUT /auth/v1/user" && body.password) {
      state.password = body.password;
      return send(user);
    }
    if (route === "POST /auth/v1/logout") {
      access = refresh = "";
      state.logouts++;
      return send({});
    }
    send({}, 404);
  });
  return { server, state };
}
