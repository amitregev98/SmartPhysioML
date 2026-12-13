// =====================================================================
// settle.js — wait for a database write, but not forever
// ---------------------------------------------------------------------
// Firestore keeps a write made offline on the device and resolves its promise only when the
// server confirms it, so without a connection the promise would wait forever. settle() waits at
// most `ms` and then reports that the write is pending (kept on the phone, uploaded later).
// =====================================================================

/** Resolves "saved" (confirmed) or "pending" (still waiting after `ms`); rejects if the write fails first. */
export async function settle(promise, ms = 6000) {
  let timer;
  const timeout = new Promise((resolve) => { timer = setTimeout(() => resolve("pending"), ms); });
  try {
    return await Promise.race([promise.then(() => "saved"), timeout]);
  } finally {
    clearTimeout(timer);
  }
}
