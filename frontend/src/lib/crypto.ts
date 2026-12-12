/**
 * Simple client-side encryption utilities for API key storage.
 * Uses SubtleCrypto (Web Crypto API) with AES-GCM.
 */

const SALT = new TextEncoder().encode("fluxcv-encryption-salt");
const ENCRYPTION_PREFIX = "enc:v1:";

async function deriveKey(password: string): Promise<CryptoKey> {
  const keyMaterial = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(password),
    "PBKDF2",
    false,
    ["deriveKey"]
  );
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt: SALT, iterations: 100000, hash: "SHA-256" },
    keyMaterial,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"]
  );
}

function getEncryptionPassword(): string {
  // Use a fixed password derived from the app origin for client-side only protection
  // This is not meant to be highly secure — just obfuscation for localStorage
  return "fluxcv-client-encryption-key";
}

export async function encryptString(plaintext: string): Promise<string> {
  if (!plaintext) return "";
  try {
    const key = await deriveKey(getEncryptionPassword());
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const encoded = new TextEncoder().encode(plaintext);
    const ciphertext = await crypto.subtle.encrypt(
      { name: "AES-GCM", iv },
      key,
      encoded
    );
    const combined = new Uint8Array(iv.length + ciphertext.byteLength);
    combined.set(iv);
    combined.set(new Uint8Array(ciphertext), iv.length);
    return ENCRYPTION_PREFIX + btoa(String.fromCharCode(...combined));
  } catch {
    // Fallback: return as-is if encryption fails (e.g. non-secure context)
    return plaintext;
  }
}

export async function decryptString(ciphertext: string): Promise<string> {
  if (!ciphertext) return "";
  try {
    const key = await deriveKey(getEncryptionPassword());
    const data = Uint8Array.from(atob(ciphertext.slice(ENCRYPTION_PREFIX.length)), (c) =>
      c.charCodeAt(0)
    );
    const iv = data.slice(0, 12);
    const encrypted = data.slice(12);
    const decrypted = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv },
      key,
      encrypted
    );
    return new TextDecoder().decode(decrypted);
  } catch {
    return "";
  }
}

export function isEncrypted(value: string): boolean {
  return value.startsWith(ENCRYPTION_PREFIX);
}

export function maskString(value: string): string {
  if (!value || value.length <= 8) return "********";
  return value.slice(0, 4) + "****" + value.slice(-4);
}
