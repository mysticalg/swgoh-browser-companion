"""Native linking belongs on Windows; hosted services use imported saved sessions."""
import os
from runtime_config import server_mode

if os.name == 'nt' and not server_mode():
    from session_reader import Reader
else:
    class Reader:
        def __init__(self):
            raise RuntimeError('Link the official game on your Windows companion, then securely import that saved account into this private service.')
