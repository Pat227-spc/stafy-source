#!/usr/bin/env python3
"""Next update (S2): title-screen / file-select quick-save prompt YES/NO 2-color recolor
, same treatment as Option A FILE tiles.
Runs after 20_suspend_file_2color.py: post_steps/21_suspend_yesno_2color.py IN.gba OUT.gba (IN may equal OUT).
Re-runnable/idempotent. Writes:
  - the in-place stream at 0x088FA308 (overlay incbin slot, 1422 B current EN), and
  - the LIVE title-archive block 1 the game actually loads (archive 0x088F6B3C + literal 0x080DC91C,
    first 0x2000 bytes of decompressed block 1 = the same message tiles; logo tiles after that stay as-is).
The payload is VRAM-safe LZ10 (min displacement 2) of the full 0x2000 message tiles after the
YES/NO recolor (FILE/digit tiles 10-16 stay the approved 2-color glyphs). Every check must PASS
or nothing is written. """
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
LZ = (HERE / '21_suspend_yesno_2color.lz.bin').read_bytes()
LZ_SHA = '55d0a516e7b8d53f5d3d0fb32664741d15decb6889b145cf99fdcdec8ae956f8'
# Option A FILE-only payload (20_suspend_file_2color.lz.bin); valid input before this step
FILE_ONLY_SHA = 'd2e66d6241a5477bd07b4549fcc8a4f2050c5fa2efaa473635a37ad262094209'
OFF = 0x8FA308                 # 0x088FA308
SLOT = 1422
ARC = 0x088F6B3C
LIT = 0x0DC91C
MAP_LIT = 0x0DC92C
FILE_TILES = range(10, 17)
YESNO_TILES = (48, 49, 50, 51, 52, 53, 55, 56, 59, 60)
OK_IDX = {0, 1, 2}
NEW_TILES = lz10.decompress(LZ)
FILE_ONLY_LZ = HERE / '20_suspend_file_2color.lz.bin'
FILE_ONLY_TILES = lz10.decompress(FILE_ONLY_LZ.read_bytes()) if FILE_ONLY_LZ.exists() else None

res = []
def chk(n, ok, d=''):
    res.append(('PASS' if ok else 'FAIL', 'suspend_yesno_2color_' + n, d))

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

def tiles_equal_except(a, b, allowed):
    if len(a) != len(b):
        return False
    for t in range(len(a) // 32):
        if t in allowed:
            continue
        if a[t*32:(t+1)*32] != b[t*32:(t+1)*32]:
            return False
    return True

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
rom = bytearray(src.read_bytes()); before = bytes(rom)
chk('lz_sha', hashlib.sha256(LZ).hexdigest() == LZ_SHA, hashlib.sha256(LZ).hexdigest())
chk('rom_size', len(rom) == 16 * 1024 * 1024)
chk('new_unpacked', len(NEW_TILES) == 0x2000, str(len(NEW_TILES)))
ln, decn, md = lz_len(LZ, 0)
chk('new_lz_metrics', ln <= len(LZ) and len(LZ) - ln < 4 and decn == 0x2000 and md >= 2,
    'packed=%d file=%d dec=%d md=%d' % (ln, len(LZ), decn, md))
pad = (-len(LZ)) % 4
chk('inplace_fits', len(LZ) + pad <= SLOT, '%d + %d pad of %d slot' % (len(LZ), pad, SLOT))

# --- in-place stream at 0x088FA308 ---
chk('inplace_is_lz', rom[OFF] == 0x10)
cur_len, cur_dec, cur_md = lz_len(rom, OFF)
cur = bytes(rom[OFF:OFF + cur_len])
cur_sha = hashlib.sha256(cur).hexdigest()
if bytes(rom[OFF:OFF+len(LZ)]) == LZ:
    inplace_state = 'new'
elif FILE_ONLY_LZ.exists() and (bytes(rom[OFF:OFF+len(FILE_ONLY_LZ.read_bytes())]) == FILE_ONLY_LZ.read_bytes()
                                 or cur_sha == FILE_ONLY_SHA):
    inplace_state = 'file_only'
else:
    inplace_state = 'UNKNOWN'
chk('inplace_input_known', inplace_state != 'UNKNOWN', inplace_state + ' ' + cur_sha[:16] + ' packed=%d' % cur_len)
chk('inplace_dec_size', cur_dec == 0x2000, str(cur_dec))

# --- live block 1 ---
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
if prefix == NEW_TILES:
    live_state = 'new'
elif FILE_ONLY_TILES is not None and prefix == FILE_ONLY_TILES:
    live_state = 'file_only'
else:
    live_state = 'UNKNOWN'
chk('live_input_known', live_state != 'UNKNOWN', live_state + ' packed=%d dec=%d' % (live_packed, len(live_raw)))

# Incoming message tiles must match the new payload outside the YES/NO (and FILE, if
# this ever runs before step 20) tiles. Option A already made FILE 2-color.
incoming = prefix if live_state != 'UNKNOWN' else lz10.decompress(bytes(rom[OFF:OFF+cur_len]))
if live_state == 'new' and inplace_state == 'new':
    incoming = NEW_TILES
allowed = set(FILE_TILES) | set(YESNO_TILES)
chk('only_yesno_or_file_tiles_differ_vs_new',
    tiles_equal_except(incoming, NEW_TILES, allowed),
    'pre/post tiles match the 2-color payload outside FILE 10-16 and YES/NO')
for t in FILE_TILES:
    chk('new_file_tile_%d_2color' % t, tile_idx(NEW_TILES[t*32:(t+1)*32]) <= OK_IDX,
        str(sorted(tile_idx(NEW_TILES[t*32:(t+1)*32]))))
for t in YESNO_TILES:
    chk('new_yesno_tile_%d_2color' % t, tile_idx(NEW_TILES[t*32:(t+1)*32]) <= OK_IDX,
        str(sorted(tile_idx(NEW_TILES[t*32:(t+1)*32]))))
# FILE tiles in the incoming ROM should already be 2-color (step 20)
if incoming is not None and len(incoming) >= 17*32:
    file_ok = all(tile_idx(incoming[t*32:(t+1)*32]) <= OK_IDX for t in FILE_TILES)
    chk('incoming_file_tiles_still_2color', file_ok)

# proposed live stream
merged = NEW_TILES + live_raw[0x2000:]
new_live_lz = lz10.compress(merged)
chk('live_roundtrip', lz10.decompress(new_live_lz) == merged)
nln, ndn, nmd = lz_len(new_live_lz, 0)
chk('live_vram_safe', nmd >= 2, 'md=%d packed=%d file=%d' % (nmd, nln, len(new_live_lz)))
chk('live_fits', len(new_live_lz) <= live_gap, 'packed=%d gap=%d (old packed %d)' % (len(new_live_lz), live_gap, live_packed))

if all(r[0] == 'PASS' for r in res):
    rom[OFF:OFF+len(LZ)] = LZ
    rom[OFF+len(LZ):OFF+len(LZ)+pad] = b'\x00' * pad
    if cur_len > len(LZ) + pad:
        rom[OFF+len(LZ)+pad:OFF+SLOT] = JP[OFF+len(LZ)+pad:OFF+SLOT]
    live_pad = (-len(new_live_lz)) % 4
    end_write = live + len(new_live_lz) + live_pad
    old_end = live + live_packed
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
    allowed_bytes = set(range(OFF, OFF+SLOT)) | set(range(live, max(old_end, end_write)))
    diff = [i for i in range(len(rom)) if rom[i] != before[i]]
    chk('only_expected_bytes_changed', all(i in allowed_bytes for i in diff), '%d bytes changed' % len(diff))

for r in res:
    print('RESULT', *r)
if any(r[0] == 'FAIL' for r in res):
    print('suspend_yesno_2color: FAIL, nothing written'); sys.exit(1)
dst.write_bytes(rom)
print('OUT', dst, '%08X' % (zlib.crc32(rom) & 0xffffffff),
      'inplace', inplace_state, 'live', live_state,
      'live_lz', len(new_live_lz) if 'new_live_lz' in dir() else '?')
