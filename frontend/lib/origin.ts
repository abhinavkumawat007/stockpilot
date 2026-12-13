export function isLoopback(host: string) {
  return /^(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(host);
}

// Only local development origins may use plain HTTP.
export function parseOrigin(value?: string | null) {
  if (!value || !URL.canParse(value)) return null;
  const url = new URL(value);
  if (
    url.username || url.password || url.pathname !== "/" || url.search || url.hash ||
    (url.protocol !== "https:" && !(url.protocol === "http:" && isLoopback(url.host)))
  ) return null;
  return url;
}
