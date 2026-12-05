"""Only the loopback UI and the owner's published Pages origin may use the bridge."""
ORIGINS={'http://127.0.0.1:5185','https://mysticalg.github.io'}
def trusted(origin):return origin in ORIGINS
