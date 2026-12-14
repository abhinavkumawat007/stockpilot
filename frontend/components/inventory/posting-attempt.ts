import { isId } from "@/lib/inventory";

export type PostingAttempt = { content: string; storageKey: string; id: string };

export async function postingAttempt(content: string, scope: string): Promise<PostingAttempt> {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
  const hex = Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("");
  const storageKey = `stockpilot:${scope}:${hex}`;
  let id: string = crypto.randomUUID();
  try {
    const saved = sessionStorage.getItem(storageKey);
    if (saved && isId(saved)) id = saved;
    else sessionStorage.setItem(storageKey, id);
  } catch {
    // The dialog still retains the key when browser storage is unavailable.
  }
  return { content, storageKey, id };
}

export function clearAttempt(attempt: PostingAttempt) {
  try { sessionStorage.removeItem(attempt.storageKey); } catch { /* Browser storage is optional. */ }
}

