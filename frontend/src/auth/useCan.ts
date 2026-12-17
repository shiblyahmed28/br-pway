/**
 * Hides or shows UI by permission. React is never the security boundary: the API rejects the call anyway.
 * FUTURE(1.4): read the effective permissions from /me/ (per scope). Until then nothing is permitted.
 */
export function useCan(): (permission: string, warehouseId?: string) => boolean {
  return () => false;
}
