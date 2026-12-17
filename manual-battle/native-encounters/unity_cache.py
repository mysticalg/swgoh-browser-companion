"""Bounded serial UnityFS byte audit. No object/schema fidelity is claimed.
Supports the installed unencrypted UnityFS block encodings without dependencies.
"""
import lzma
import struct
import hashlib
from extractor import MAX_BYTES, sha, read_bounded


def lz4(raw, size):
    out = bytearray()
    pos = 0
    while pos < len(raw):
        token = raw[pos]
        pos += 1
        length = token >> 4
        if length == 15:
            while True:
                if pos >= len(raw):
                    raise ValueError('Truncated LZ4 literal length')
                extra = raw[pos]; pos += 1; length += extra
                if extra != 255:
                    break
        if pos + length > len(raw) or len(out) + length > size:
            raise ValueError('Invalid LZ4 literal bound')
        out.extend(raw[pos:pos + length]); pos += length
        if pos == len(raw):
            break
        if pos + 2 > len(raw):
            raise ValueError('Truncated LZ4 match')
        distance = int.from_bytes(raw[pos:pos + 2], 'little'); pos += 2
        if distance == 0 or distance > len(out):
            raise ValueError('Invalid LZ4 match distance')
        length = (token & 15) + 4
        if (token & 15) == 15:
            while True:
                if pos >= len(raw):
                    raise ValueError('Truncated LZ4 match length')
                extra = raw[pos]; pos += 1; length += extra
                if extra != 255:
                    break
        if len(out) + length > size:
            raise ValueError('Invalid LZ4 output bound')
        pattern = bytes(out[-distance:])
        out.extend((pattern * ((length + distance - 1) // distance))[:length])
    if len(out) != size:
        raise ValueError('LZ4 output size mismatch')
    return bytes(out)


def decompress(raw, flags, size):
    if size > MAX_BYTES:
        raise ValueError('Unity block exceeds decode bound')
    compression = flags & 0x3f
    if compression == 0:
        result = raw
    elif compression in (2, 3):
        result = lz4(raw, size)
    elif compression == 1:
        result = lzma.LZMADecompressor().decompress(raw, max_length=size + 1)
    else:
        raise ValueError('Unsupported UnityFS compression')
    if len(result) != size:
        raise ValueError('UnityFS decompressed size mismatch')
    return result


def bundle_files(raw):
    pos = 0

    def string():
        nonlocal pos
        end = raw.find(b'\0', pos, pos + 1024)
        if end < 0:
            raise ValueError('Invalid UnityFS header string')
        result = raw[pos:end].decode('utf8'); pos = end + 1
        return result

    if string() != 'UnityFS':
        raise ValueError('Not a UnityFS bundle')
    version = struct.unpack_from('>I', raw, pos)[0]; pos += 4
    string(); string()
    length, compressed, size, flags = struct.unpack_from('>QIII', raw, pos); pos += 20
    if length != len(raw) or version not in (6, 7, 8):
        raise ValueError('Unsupported UnityFS header')
    if version >= 7:
        pos = (pos + 15) & ~15
    at = length - compressed if flags & 0x80 else pos
    if at < pos or at + compressed > len(raw):
        raise ValueError('Invalid UnityFS block info range')
    info = decompress(raw[at:at + compressed], flags, size)
    if len(info) < 20:
        raise ValueError('Invalid UnityFS block info')
    count = struct.unpack_from('>I', info, 16)[0]
    if count > 4096 or 20 + count * 10 + 4 > len(info):
        raise ValueError('Invalid UnityFS block count')
    blocks = [struct.unpack_from('>IIH', info, 20 + i * 10) for i in range(count)]
    if sum(row[0] for row in blocks) > MAX_BYTES:
        raise ValueError('UnityFS total decode exceeds bound')
    ip = 20 + count * 10
    nodes = struct.unpack_from('>I', info, ip)[0]; ip += 4
    if nodes > 128:
        raise ValueError('UnityFS file count exceeds bound')
    entries = []
    for _ in range(nodes):
        if ip + 20 > len(info):
            raise ValueError('Truncated UnityFS directory')
        offset, size, node_flags = struct.unpack_from('>QQI', info, ip); ip += 20
        end = info.find(b'\0', ip)
        if end < 0:
            raise ValueError('Unterminated UnityFS file name')
        name = info[ip:end].decode('utf8'); ip = end + 1
        entries.append((offset, size, name))
    data_start = pos if flags & 0x80 else pos + compressed
    if flags & 0x200:
        data_start = (data_start + 15) & ~15
    data = bytearray()
    for size, packed, block_flags in blocks:
        if data_start + packed > len(raw) or (flags & 0x80 and data_start + packed > at):
            raise ValueError('Truncated UnityFS data block')
        data.extend(decompress(raw[data_start:data_start + packed], block_flags, size)); data_start += packed
    result = []
    for offset, size, name in entries:
        if offset + size > len(data):
            raise ValueError('UnityFS file outside block data')
        result.append((name, bytes(data[offset:offset + size])))
    return result


def audit_bundle(path, relative_path):
    raw = read_bounded(path)
    files = bundle_files(raw)
    markers = (b'PVE_', b'C01L', b'C01D', b'C01H', b'unitDefId', b'UnitDefId', b'unit_def_id', b'CampaignNodeEncounter')
    return {'path': relative_path, 'sha256': sha(raw), 'bytes': len(raw),
            'files': [{'name': name, 'sha256': sha(data), 'bytes': len(data),
                       'markerCounts': {m.decode(): data.count(m) for m in markers if m in data}}
                      for name, data in files],
            'scope': 'Decompressed byte-marker audit only, not a complete Unity object/typetree interpretation.'}


def audit_serialized_file(path, relative_path):
    """Streaming marker audit of installed uncompressed serialized assets."""
    markers = (b'PVE_', b'C01L', b'C01D', b'C01H', b'unitDefId', b'UnitDefId', b'unit_def_id', b'CampaignNodeEncounter')
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError('Installed serialized asset exceeds audit bound')
    digest = hashlib.sha256()
    counts = {marker.decode(): 0 for marker in markers}
    tail = b''
    examples = []
    consumed = 0
    alphabet = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_:.-'
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
            window = tail + chunk
            for marker in markers:
                offset = 0
                while (index := window.find(marker, offset)) >= 0:
                    if index + len(marker) > len(tail):
                        counts[marker.decode()] += 1
                        if len(examples) < 16:
                            left, right = index, index + len(marker)
                            while left > max(0, index - 128) and window[left - 1] in alphabet:
                                left -= 1
                            while right < min(len(window), index + 128) and window[right] in alphabet:
                                right += 1
                            examples.append({'marker': marker.decode(), 'byteOffset': consumed - len(tail) + index,
                                             'asciiToken': window[left:right].decode('ascii')})
                    offset = index + 1
            tail = window[-max(map(len, markers)) + 1:]
            consumed += len(chunk)
    return {'path': relative_path, 'sha256': digest.hexdigest(), 'bytes': path.stat().st_size,
            'markerCounts': {key: value for key, value in counts.items() if value},
            'markerExamples': examples,
            'scope': 'Streaming byte-marker audit only, not object deserialization or proof of all possible encodings.'}
