"""Pure staged cache policy for verified static release bytes. No I/O or hooks.

Caller must first resolve an allowlisted regular static file inside the published
root and verify its bytes against the trusted release inventory. This is not an
account/API handler, filesystem resolver, compressor or nginx configuration.
"""
from dataclasses import dataclass
import re
from urllib.parse import unquote, urlsplit

_SHA = re.compile(r'^[a-f0-9]{64}$')
_ENCODINGS = frozenset(('identity', 'gzip', 'br', 'zstd'))
_PRIVATE = re.compile(r'^(?:api|__.*|private|sessions?|credentials?|accounts?|logs?|history|telemetry|exports?|migration|browser-settings|user-data)(?:[._-]|$)', re.I)
_PRIVATE_FILES = frozenset(('scene-preferences.json', 'browser-preferences.json', 'browser-settings.json', 'statistics.json'))
_NO_STORE = 'private, no-store'


@dataclass(frozen=True)
class NativeAssetCachePolicy:
    cache_control: str
    reason: str
    etag: str | None = None
    vary: str | None = None

    def headers(self):
        result = {'Cache-Control': self.cache_control}
        if self.etag:
            result['ETag'] = self.etag
        if self.vary:
            result['Vary'] = self.vary
        return result

    def not_modified(self, if_none_match, *, method='GET'):
        """Safe GET/HEAD weak comparison; never confirms an API or a write.

        Caller has already established that this verified static entity exists.
        Last-Modified alone is intentionally not used: same-second updates can
        change bytes without changing a timestamp precise only to seconds.
        """
        if not self.etag or method not in ('GET', 'HEAD') or not isinstance(if_none_match, str) or len(if_none_match) > 4096:
            return False
        target = self.etag.removeprefix('W/')
        return any(token.strip() == '*' or token.strip().removeprefix('W/') == target for token in if_none_match.split(','))


def _relative(path, app_prefix):
    if not isinstance(path, str) or len(path) > 2048 or not isinstance(app_prefix, str) or not re.fullmatch(r'/[a-z0-9-]+/', app_prefix):
        return None
    try:
        parsed = urlsplit(path)
        if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
            return None
        value = unquote(parsed.path, errors='strict')
    except (ValueError, UnicodeError):
        return None
    if '\\' in value or '%' in value or '//' in value or any(ord(c) < 32 or ord(c) == 127 for c in value) or not value.startswith(app_prefix):
        return None
    relative = value[len(app_prefix):]
    if any(part in ('.', '..') for part in relative.split('/')):
        return None
    return relative


def native_asset_cache_policy(path, *, content_sha256=None, published_sha256=None,
                              verified_static=False, immutable_release=False,
                              immutable_namespace=False,
                              client_revalidates=False,
                              content_encoding='identity', representation_sha256=None,
                              app_prefix='/starwars/', enabled=True):
    """Select no-store, mandatory revalidation, or private immutable caching.

    Hash-named URLs require matching bytes AND the trusted published full SHA.
    Non-hash names remain revalidated even if packaged in today's immutable
    build: the stable alias may select a different release tomorrow. Optional
    immutable_release applies ONLY below /releases/<40..64 hex>/ or
    /native-assets/<64 hex>/; owner must guarantee those trees never overwrite.
    immutable_namespace is an owner-only assertion that this exact published
    assets namespace rejects every old-path byte change; it never grants a
    mutable character-models alias or generic manifest immutable freshness.
    Encoded-representation SHA yields a strong ETag. Otherwise use a weak source
    SHA validator, safe when nginx dynamically compresses the same source bytes.
    Mutable paths require owner-proved default/no-cache client semantics:
    browser force-cache can bypass response no-cache and reuse stale bytes.
    """
    deny = lambda reason: NativeAssetCachePolicy(_NO_STORE, reason)
    if enabled is not True:
        return deny('policy-disabled')
    relative = _relative(path, app_prefix)
    if relative is None:
        return deny('invalid-or-query-path')
    if any(_PRIVATE.match(part) or part.lower() in _PRIVATE_FILES or part.startswith('.') for part in relative.split('/') if part):
        return deny('private-or-api-path')
    release = re.match(r'^(?:releases/[a-f0-9]{40,64}|native-assets/[a-f0-9]{64})/(.+)$', relative)
    public_relative = release[1] if release else relative
    if public_relative not in ('', 'index.html') and not public_relative.startswith(('assets/', 'character-models/')):
        return deny('not-published-static-namespace')
    if verified_static is not True or not isinstance(content_sha256, str) or not _SHA.fullmatch(content_sha256) or published_sha256 != content_sha256:
        return deny('unverified-published-bytes')
    if content_encoding not in _ENCODINGS or representation_sha256 is not None and (not isinstance(representation_sha256, str) or not _SHA.fullmatch(representation_sha256)):
        return deny('invalid-representation-proof')
    etag = ('"' + content_encoding + '-sha256-' + representation_sha256 + '"') if representation_sha256 else 'W/"sha256-' + content_sha256 + '"'
    filename = public_relative.rsplit('/', 1)[-1]
    hashes = re.findall(r'(?:^|[-.])([a-f0-9]{16,64})(?=(?:\.[A-Za-z0-9]+)+$)', filename)
    hash_addressed = any(content_sha256.startswith(value) for value in hashes)
    # Mutable HTML entrypoints are never granted an immutable alias policy.
    namespace = immutable_namespace is True and public_relative.startswith('assets/') and filename not in ('manifest.json', 'index.html')
    immutable = public_relative not in ('', 'index.html') and (hash_addressed or namespace or release is not None and immutable_release is True)
    if not immutable and client_revalidates is not True:
        return deny('mutable-client-revalidation-unproved')
    control = 'private, max-age=31536000, immutable' if immutable else 'private, no-cache, max-age=0, must-revalidate'
    return NativeAssetCachePolicy(control, 'verified-content-addressed' if hash_addressed else 'verified-published-immutable-namespace' if namespace else 'verified-versioned-release' if immutable else 'mutable-static-revalidate', etag, 'Accept-Encoding')
