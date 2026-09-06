export interface CatalogIdentity {
  shipped_label: string;
  canonical_platform: string;
  executor_alias?: string | null;
}

const URL_LIKE_SOURCE_REFERENCE =
  /(?:(?:https?|ftp|file|data|javascript|chrome|about):|(?:^|\s)\/\/|\bwww\.|\blocalhost(?::\d+)?(?:[/:?#]|$)|\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?:[/:?#]|$)|\[[0-9a-f:]+\](?::\d+)?(?:[/:?#]|$)|\b(?:[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})(?::\d+)?(?:[/:?#]|$)|^[a-z]:[\\/]|^(?:\/|\\\\))/i;

export function normalizeSourceReference(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}

export function manualSourceReferenceError(value: string): string | null {
  const normalized = normalizeSourceReference(value);
  if (!normalized) return null;
  if (URL_LIKE_SOURCE_REFERENCE.test(normalized)) {
    return "来源说明只能填写脱敏文字，不能包含私有后台链接或 URL。";
  }
  return null;
}

export function resolveCatalogIdentity<T extends CatalogIdentity>(
  entries: readonly T[],
  candidates: readonly unknown[],
): T | null {
  const normalizedCandidates = candidates
    .map((value) => String(value || "").trim().toLowerCase())
    .filter(Boolean);
  return entries.find((entry) => normalizedCandidates.some((value) => (
    value === entry.shipped_label ||
    value === entry.canonical_platform ||
    value === entry.executor_alias
  ))) ?? null;
}
