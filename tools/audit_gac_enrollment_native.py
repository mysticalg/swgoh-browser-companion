"""Check pinned enrollment request mapping from original file bytes, offline."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


HASH = 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6'


def audit(source):
    import pefile
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASH:
        raise ValueError('Native source build differs; no mapping asserted')
    pe = pefile.PE(data=raw, fast_load=True)
    witnesses = {
        'join_button_status_identity': (0x1B573E3, bytes.fromhex('488b5210')),
        'request_identity_store': (0x1E4A2B6, bytes.fromhex('48897010')),
        'enum_converter_call': (0x1E4A2BE, b'\xe8' + struct.pack('<i', 0x1680610 - (0x1E4A2BE + 5))),
        'converted_enum_store': (0x1E4A2CC, bytes.fromhex('894618')),
        'game_event_tournament_return': (0x16806CB, bytes.fromhex('b80a000000')),
    }
    for name, (rva, expected) in witnesses.items():
        if pe.get_data(rva, len(expected)) != expected:
            raise ValueError('Native mapping differs at ' + name)
    target = struct.unpack('<I', pe.get_data(0x16807A4 + 9 * 4, 4))[0]
    if target != 0x16806CB:
        raise ValueError('Player event 9 no longer maps to game event 10')
    return dict(sourceSha256=HASH,readOnly=True,playerEventArgument=9,wireGameEventType=10,
                wireIdentity='TerritoryTournamentEventStatusDO.EventInstanceID',
                witnesses={name:dict(rva=hex(rva),bytes=expected.hex()) for name,(rva,expected) in witnesses.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    print(json.dumps(audit(parser.parse_args().source), indent=2))
