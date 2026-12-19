/** Inject only at an existing static-asset transport boundary. This does not
 * issue a request, retry, inspect accounts, change credentials or replace URLs.
 * Let response policy decide freshness: force-cache can serve stale mutable
 * bytes even when the response says no-cache/must-revalidate. */
export function createRevalidatingNativeAssetFetch(fetcher = globalThis.fetch) {
  if (typeof fetcher !== 'function') throw TypeError('Existing static fetch function required');
  return (input, init) => {
    const requestCache = typeof Request === 'function' && input instanceof Request ? input.cache : undefined;
    const mode = init?.cache ?? requestCache;
    return fetcher(input, mode === 'force-cache' ? {...init, cache: 'default'} : init);
  };
}
