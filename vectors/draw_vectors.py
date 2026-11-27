#!/usr/bin/env python3
"""ÐLotto draw derivation (spec §7), standalone, no dependencies.

    python draw_vectors.py              # print vectors as JSON
    python draw_vectors.py check FILE   # verify FILE (e.g. draw.json); exit 1 on mismatch

ChaCha20 is written out here (RFC 8439 block function) so this file is an
implementation independent of the Rust crate dogex uses.
"""
import hashlib
import json
import struct
import sys


def _rotl(v, c):
    return ((v << c) & 0xFFFFFFFF) | (v >> (32 - c))


def _qr(x, a, b, c, d):
    x[a] = (x[a] + x[b]) & 0xFFFFFFFF; x[d] = _rotl(x[d] ^ x[a], 16)
    x[c] = (x[c] + x[d]) & 0xFFFFFFFF; x[b] = _rotl(x[b] ^ x[c], 12)
    x[a] = (x[a] + x[b]) & 0xFFFFFFFF; x[d] = _rotl(x[d] ^ x[a], 8)
    x[c] = (x[c] + x[d]) & 0xFFFFFFFF; x[b] = _rotl(x[b] ^ x[c], 7)


def chacha20_block(key: bytes, counter: int, nonce: bytes) -> bytes:
    state = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]
    state += list(struct.unpack('<8L', key)) + [counter] + list(struct.unpack('<3L', nonce))
    x = state[:]
    for _ in range(10):
        _qr(x, 0, 4, 8, 12); _qr(x, 1, 5, 9, 13); _qr(x, 2, 6, 10, 14); _qr(x, 3, 7, 11, 15)
        _qr(x, 0, 5, 10, 15); _qr(x, 1, 6, 11, 12); _qr(x, 2, 7, 8, 13); _qr(x, 3, 4, 9, 14)
    return struct.pack('<16L', *[(x[i] + state[i]) & 0xFFFFFFFF for i in range(16)])


class Keystream:
    def __init__(self, key: bytes):
        self.key, self.counter, self.buf = key, 0, b''

    def take(self, n: int) -> bytes:
        while len(self.buf) < n:
            self.buf += chacha20_block(self.key, self.counter, b'\x00' * 12)
            self.counter += 1
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def derive_drawn_picks(block_hash_hex: str, round_id: str, grid_size: int, pick_count: int):
    seed = hashlib.sha256(bytes.fromhex(block_hash_hex) + round_id.encode('utf-8')).digest()
    ks = Keystream(seed)
    pool = list(range(1, grid_size + 1))
    for i in range(pick_count):
        j = int.from_bytes(ks.take(8), 'big') % (grid_size - i)
        last = grid_size - 1 - i
        pool[j], pool[last] = pool[last], pool[j]
    return sorted(pool[grid_size - pick_count:])


def _rfc8439_selftest():
    # RFC 8439 §2.3.2 test vector.
    key = bytes(range(32))
    nonce = bytes.fromhex('000000090000004a00000000')
    out = chacha20_block(key, 1, nonce)
    assert out[:16].hex() == '10f1e7e4d13b5915500fdd1fa32071c4', 'ChaCha20 block self-test failed'


ROUND = 'f00dcafe' * 8 + 'i0'
CASES = [
    # (name, block_hash, round_id, grid, picks)
    ('pup-3of10', '00000000a1b2c3d4e5f60718293a4b5c6d7e8f9011223344556677889900aabb', ROUND, 10, 3),
    ('blaze-4of20', '00000000a1b2c3d4e5f60718293a4b5c6d7e8f9011223344556677889900aabb', ROUND, 20, 4),
    ('dogemax-7of52', '1a91e3dace36e2be3bf030a65679fe821aa1d6ef92e7c9902eb318182c355691', ROUND, 52, 7),
    ('dmoon-13of28', '1a91e3dace36e2be3bf030a65679fe821aa1d6ef92e7c9902eb318182c355691', ROUND, 28, 13),
    ('69420-69of420', 'a' * 64, 'round123i0', 420, 69),
    ('same-hash-other-round', 'a' * 64, 'round124i0', 420, 69),
    ('all-zero-hash', '0' * 64, ROUND, 10, 3),
]


def vectors():
    return [
        {'name': n, 'block_hash': h, 'round_id': r, 'grid_size': g, 'pick_count': p,
         'drawn_picks': derive_drawn_picks(h, r, g, p)}
        for n, h, r, g, p in CASES
    ]


if __name__ == '__main__':
    _rfc8439_selftest()
    if len(sys.argv) == 3 and sys.argv[1] == 'check':
        bad = 0
        for v in json.load(open(sys.argv[2], encoding='utf-8'))['vectors']:
            got = derive_drawn_picks(v['block_hash'], v['round_id'], v['grid_size'], v['pick_count'])
            ok = got == v['drawn_picks']
            bad += not ok
            print(('OK   ' if ok else 'FAIL ') + v['name'])
        sys.exit(1 if bad else 0)
    print(json.dumps({'protocol': 'dlotto', 'algorithm': 'spec §7', 'vectors': vectors()}, indent=2))
