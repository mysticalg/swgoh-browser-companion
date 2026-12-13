"""Only the loopback UI and the owner's published Pages origin may use the bridge."""
ORIGINS={'http://127.0.0.1:5185','https://mysticalg.github.io'}
def trusted(origin):
 from runtime_config import server_mode,private_origin
 if server_mode():return origin==private_origin()
 return origin in ORIGINS
