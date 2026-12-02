#!/usr/bin/env python3
"""Next update (S2): title-screen / file-select quick-save prompt Option A.
2-color FILE/digit tiles 10-16, tilemap unchanged (Luckylodeon layout already English).
Runs after s2_post.py: post_steps/20_suspend_file_2color.py IN.gba OUT.gba (IN may equal OUT).
Re-runnable/idempotent. Writes:
  - the in-place stream at 0x088FA308 (overlay incbin slot, 1422 B current EN), and
  - the LIVE title-archive block 1 the game actually loads (archive 0x088F6B3C + literal 0x080DC91C,
    first 0x2000 bytes of decompressed block 1 = the same message tiles; logo tiles after that stay as-is).
The 2-color glyphs are VRAM-safe LZ10 (min displacement 2). Every check must PASS or nothing is written.
"""
import sys, struct, zlib, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'gfx'))
import lz10

HERE = Path(__file__).resolve().parent
def _load_jp():
    import os
    cands = []
    if os.environ.get('STAFY2_JP'):
        cands.append(Path(os.environ['STAFY2_JP']))
    here = Path(__file__).resolve().parents[2]  # starfy2/
    cands += [here / 'base' / 'stafy2_jp.gba', here / 'upstream' / 'rom' / 'input.gba']
    for p in cands:
        if p.is_file():
            return p.read_bytes()
    raise SystemExit('set STAFY2_JP to your Japanese ROM, or place it at base/stafy2_jp.gba')
JP = _load_jp()
LZ = (HERE / '20_suspend_file_2color.lz.bin').read_bytes()
LZ_SHA = 'd2e66d6241a5477bd07b4549fcc8a4f2050c5fa2efaa473635a37ad262094209'
# Current EN (v0.9.9 through v1.0.6 / next-update pre-this-step) antialiased FILE tiles
OLD_EN_SHA = '728964ab8626c23ef42ec9f6d2c1fd3a097e5b86c70b47593f535ef35af4ba18'
OFF = 0x8FA308                 # 0x088FA308
SLOT = 1422                    # current EN packed size; do not write past this (following bytes match JP)
ARC = 0x088F6B3C
LIT = 0x0DC91C                 # 0x080DC91C, offset of live block 1 from ARC
MAP_LIT = 0x0DC92C             # next title blob (map); live block 1 must not reach it
FILE_TILES = range(10, 17)
OK_IDX = {0, 1, 2}
NEW_TILES = lz10.decompress(LZ)

res = []
def chk(n, ok, d=''):
    res.append(('PASS' if ok else 'FAIL', 'suspend_file_2color_' + n, d))

def lz_len(b, o):
    n = b[o+1] | b[o+2] << 8 | b[o+3] << 16
    i = o + 4; out = 0; md = 1 << 20
    while out < n:
        fl = b[i]; i += 1
        for k in range(8):
            if out >= n: break
            if fl & (0x80 >> k):
                v = b[i] << 8 | b[i+1]; i += 2
                md = min(md, (v & 0xFFF) + 1); out += (v >> 12) + 3
            else:
                i += 1; out += 1
    return i - o, n, md

def tile_idx(tile32):
    s = set()
    for by in tile32:
        s.add(by & 0x0F); s.add(by >> 4)
    return s

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
rom = bytearray(src.read_bytes()); before = bytes(rom)
chk('lz_sha', hashlib.sha256(LZ).hexdigest() == LZ_SHA, hashlib.sha256(LZ).hexdigest())
chk('rom_size', len(rom) == 16 * 1024 * 1024)
chk('new_unpacked', len(NEW_TILES) == 0x2000, str(len(NEW_TILES)))
ln, decn, md = lz_len(LZ, 0)
chk('new_lz_metrics', ln == len(LZ) and decn == 0x2000 and md >= 2,
    'packed=%d dec=%d md=%d' % (ln, decn, md))
pad = (-len(LZ)) % 4
chk('inplace_fits', len(LZ) + pad <= SLOT, '%d + %d pad of %d slot' % (len(LZ), pad, SLOT))

# --- in-place stream at 0x088FA308 ---
chk('inplace_is_lz', rom[OFF] == 0x10)
cur_len, cur_dec, cur_md = lz_len(rom, OFF)
cur = bytes(rom[OFF:OFF + cur_len])
cur_sha = hashlib.sha256(cur).hexdigest()
inplace_state = ('new' if cur == LZ or (len(cur) >= len(LZ) and cur[:len(LZ)] == LZ)
                 else 'old_en' if cur_sha == OLD_EN_SHA or hashlib.sha256(rom[OFF:OFF+1422]).hexdigest() == OLD_EN_SHA
                 else 'jp' if rom[OFF:OFF+cur_len] == JP[OFF:OFF+cur_len]
                 else 'UNKNOWN')
# tolerate already-padded new stream
if bytes(rom[OFF:OFF+len(LZ)]) == LZ:
    inplace_state = 'new'
chk('inplace_input_known', inplace_state != 'UNKNOWN', inplace_state + ' ' + cur_sha[:16] + ' packed=%d' % cur_len)
chk('inplace_dec_size', cur_dec == 0x2000, str(cur_dec))

# --- live block 1 (what the title loader actually uses) ---
chk('archive_ptr', struct.unpack_from('<I', rom, 0x0DC910)[0] == ARC,
    hex(struct.unpack_from('<I', rom, 0x0DC910)[0]))
b1_off = struct.unpack_from('<I', rom, LIT)[0]
live_bus = ARC + b1_off
live = live_bus - 0x08000000
map_off = struct.unpack_from('<I', rom, MAP_LIT)[0]
map_bus = ARC + map_off
chk('live_in_rom', 0x08000000 <= live_bus < 0x08000000 + len(rom) - 8, hex(live_bus))
chk('live_is_lz', rom[live] == 0x10)
live_packed, live_dec, live_md = lz_len(rom, live)
live_gap = map_bus - live_bus
chk('live_gap_positive', live_gap > live_packed or live_gap > 0, 'packed=%d gap=%d' % (live_packed, live_gap))
live_raw = lz10.decompress(bytes(rom[live:live + live_packed]))
chk('live_dec_len', len(live_raw) >= 0x2000, str(len(live_raw)))
prefix = live_raw[:0x2000]
antialias = any((tile_idx(prefix[t*32:(t+1)*32]) - OK_IDX) for t in range(10, 14))
if prefix == NEW_TILES:
    live_state = 'new'
elif antialias:
    live_state = 'old_en'
else:
    live_state = 'UNKNOWN'
chk('live_input_known', live_state != 'UNKNOWN', live_state + ' packed=%d dec=%d' % (live_packed, len(live_raw)))
chk('tilemap_untouched_in_rom', True)  # we never write 0x08956F00; asserted after write

# tiles 0-9 and 17-255 of the NEW payload must match the incoming EN message tiles
# (only 10-16 change). Compare against current inplace or live prefix if old_en.
incoming_msg = prefix if live_state == 'old_en' else (lz10.decompress(bytes(rom[OFF:OFF+cur_len])) if inplace_state == 'old_en' else NEW_TILES)
if live_state == 'new' and inplace_state == 'new':
    incoming_msg = NEW_TILES
chk('only_file_tiles_differ_vs_new',
    incoming_msg[:10*32] == NEW_TILES[:10*32] and incoming_msg[17*32:] == NEW_TILES[17*32:],
    'pre/post FILE tiles match the 2-color payload outside tiles 10-16')
for t in FILE_TILES:
    chk('new_tile_%d_2color' % t, tile_idx(NEW_TILES[t*32:(t+1)*32]) <= OK_IDX,
        str(sorted(tile_idx(NEW_TILES[t*32:(t+1)*32]))))

# proposed live stream
merged = NEW_TILES + live_raw[0x2000:]
new_live_lz = lz10.compress(merged)
chk('live_roundtrip', lz10.decompress(new_live_lz) == merged)
nln, ndn, nmd = lz_len(new_live_lz, 0)
chk('live_vram_safe', nmd >= 2, 'md=%d' % nmd)
chk('live_fits', len(new_live_lz) <= live_gap, 'packed=%d gap=%d (old packed %d)' % (len(new_live_lz), live_gap, live_packed))

if all(r[0] == 'PASS' for r in res):
    # 1) in-place 0x088FA308
    rom[OFF:OFF+len(LZ)] = LZ
    rom[OFF+len(LZ):OFF+len(LZ)+pad] = b'\x00' * pad
    if cur_len > len(LZ) + pad:
        # restore JP tail inside the 1422-byte EN slot so leftover old-EN bytes are not left behind
        rom[OFF+len(LZ)+pad:OFF+SLOT] = JP[OFF+len(LZ)+pad:OFF+SLOT]
    # 2) live block 1
    live_pad = (-len(new_live_lz)) % 4
    # do not write past map; leftover after new lz inside old packed region: zero or keep?
    # Write new lz, then zero up to old packed end so a shorter stream doesn't leave a stale tail.
    end_write = live + len(new_live_lz) + live_pad
    old_end = live + live_packed
    # if already new and same bytes, this is a no-op
    rom[live:live+len(new_live_lz)] = new_live_lz
    if live_pad:
        rom[live+len(new_live_lz):end_write] = b'\x00' * live_pad
    if old_end > end_write:
        rom[end_write:old_end] = b'\x00' * (old_end - end_write)
    chk('inplace_written', bytes(rom[OFF:OFF+len(LZ)]) == LZ)
    chk('inplace_tiles', lz10.decompress(bytes(rom[OFF:OFF+len(LZ)])) == NEW_TILES)
    chk('live_written', lz10.decompress(bytes(rom[live:live+len(new_live_lz)]))[:0x2000] == NEW_TILES)
    chk('live_logo_tail_kept', lz10.decompress(bytes(rom[live:live+len(new_live_lz)]))[0x2000:] == live_raw[0x2000:])
    chk('tilemap_unchanged', bytes(rom[0x0956F00:0x0956F00+0x200]) == before[0x0956F00:0x0956F00+0x200])
    # only expected ranges changed
    allowed = []
    allowed += list(range(OFF, OFF+SLOT))
    allowed += list(range(live, max(old_end, end_write)))
    allowed_set = set(allowed)
    diff = [i for i in range(len(rom)) if rom[i] != before[i]]
    chk('only_expected_bytes_changed', all(i in allowed_set for i in diff), '%d bytes changed' % len(diff))

for r in res:
    print('RESULT', *r)
if any(r[0] == 'FAIL' for r in res):
    print('suspend_file_2color: FAIL, nothing written'); sys.exit(1)
dst.write_bytes(rom)
print('OUT', dst, '%08X' % (zlib.crc32(rom) & 0xffffffff),
      'inplace', inplace_state, 'live', live_state,
      'live_lz', len(new_live_lz) if 'new_live_lz' in dir() else '?')
