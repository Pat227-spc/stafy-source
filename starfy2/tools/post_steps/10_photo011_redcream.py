#!/usr/bin/env python3
"""Next update (S2): Photograph No.011 red chili with CREAM bowls.
Runs after s2_post.py on the final ROM: post_steps/10_photo011_redcream.py IN.gba OUT.gba (IN may equal OUT).
Re-runnable/idempotent: the input may have the JP Photo 011, the batch-3b red/blue-shade version, or this version already.
Writes only 0x65F308..0x65F740 (LZ10 tile stream, 1080 B slot, written in place) and palette 10 slots 12-15 (0x65F760..0x65F767),
using 16-bit writes for the palette. Every check must PASS or nothing is written. """
import sys, struct, zlib, hashlib
from pathlib import Path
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
HERE = Path(__file__).resolve().parent
JP = _load_jp()
LZ = (HERE/'photo011_redcream_lz.bin').read_bytes()
LZ_SHA = 'd7a0f33d11d233efa7db7e93510bd03dc11d1f71c1f435a0b217adcd9f236726'
RED_B3_SHA = '0c99ac1c78fc6b9b8b7d8c8a3683dbae34b4a26cd61132a43c5075057368ffe8'   # batch-3b stream (blue-grey bowl shade)
OFF, SLOT, NEXT, PTR_T, PTR_P = 0x65F308, 1080, 0x65F740, 0x2C78B0, 0x2C78B4
PAL_OFF = 0x65F760
PAL_NEW = (0x0453, 0x0CBB, 0x199F, 0x0000)        # slot 12 #981008, 13 #D82818, 14 #F86030, 15 unused
PAL_RED_B3 = (0x0C74, 0x10BB, 0x1D9F, 0x7F17)
CHANGED_TILES = [3, 4, 5, 15, 30, 31, 32, 33, 34, 49]
res = []
def chk(n, ok, d=''): res.append(('PASS' if ok else 'FAIL', 'photo011_redcream_' + n, d))
def lz_len(b, o):
    n = b[o+1] | b[o+2] << 8 | b[o+3] << 16; i = o + 4; out = 0; md = 1 << 20
    while out < n:
        fl = b[i]; i += 1
        for k in range(8):
            if out >= n: break
            if fl & (0x80 >> k): v = b[i] << 8 | b[i+1]; i += 2; md = min(md, (v & 0xFFF) + 1); out += (v >> 12) + 3
            else: i += 1; out += 1
    return i - o, md
src = Path(sys.argv[1]); dst = Path(sys.argv[2])
rom = bytearray(src.read_bytes()); before = bytes(rom)
chk('lz_sha', hashlib.sha256(LZ).hexdigest() == LZ_SHA, hashlib.sha256(LZ).hexdigest())
chk('rom_size', len(rom) == 16 * 1024 * 1024)
chk('ptr_tiles', struct.unpack_from('<I', rom, PTR_T)[0] == 0x08000000 + OFF, hex(struct.unpack_from('<I', rom, PTR_T)[0]))
chk('ptr_pal', struct.unpack_from('<I', rom, PTR_P)[0] == 0x08000000 + NEXT, hex(struct.unpack_from('<I', rom, PTR_P)[0]))
chk('pal_header_untouched', rom[NEXT:NEXT+8] == JP[NEXT:NEXT+8] == bytes.fromhex('0300000030000000'))
cur_len, _ = lz_len(rom, OFF); cur = bytes(rom[OFF:OFF+cur_len]); cur_sha = hashlib.sha256(cur).hexdigest()
state = ('jp' if rom[OFF:NEXT] == JP[OFF:NEXT] else 'red_b3' if cur_sha == RED_B3_SHA
         else 'redcream' if bytes(rom[OFF:OFF+len(LZ)]) == LZ else 'UNKNOWN')
chk('input_stream_known', state != 'UNKNOWN', state + ' ' + cur_sha[:16])
chk('input_slot_tail_is_jp', rom[OFF+cur_len+(-cur_len) % 4:NEXT] == JP[OFF+cur_len+(-cur_len) % 4:NEXT], 'bytes after the current stream')
cur_pal = struct.unpack_from('<4H', rom, PAL_OFF)
chk('input_pal_known', cur_pal in ((0, 0, 0, 0), PAL_RED_B3, PAL_NEW), [hex(x) for x in cur_pal])
chk('jp_pal_slots_unused', struct.unpack_from('<4H', JP, PAL_OFF) == (0, 0, 0, 0))
new = lz10.decompress(LZ); old = lz10.decompress(JP, OFF)
chk('unpacked_size', len(new) == len(old) == 1608 and new[:8] == old[:8], '%d -> %d, header %s' % (len(old), len(new), new[:8].hex()))
chk('tiles_changed_vs_jp', [t for t in range(50) if new[8+t*32:8+t*32+32] != old[8+t*32:8+t*32+32]] == CHANGED_TILES)
ln, md = lz_len(LZ, 0); pad = (-len(LZ)) % 4
chk('fits', ln <= len(LZ) and len(LZ) + pad <= SLOT, '%d raw, %d + %d pad of %d slot' % (ln, len(LZ), pad, SLOT))
chk('vram_safe', md >= 2, 'min LZ displacement %d' % md)
if all(r[0] == 'PASS' for r in res):
    rom[OFF:OFF+len(LZ)] = LZ
    rom[OFF+len(LZ):OFF+len(LZ)+pad] = b'\x00' * pad
    if cur_len > len(LZ):  # (never true today: every known input is <= 1064 B) restore JP bytes so the tail is deterministic
        rom[OFF+len(LZ)+pad:OFF+cur_len] = JP[OFF+len(LZ)+pad:OFF+cur_len]
    for k, v in enumerate(PAL_NEW): struct.pack_into('<H', rom, PAL_OFF + 2*k, v)
    chk('roundtrip', lz10.decompress(bytes(rom[OFF:NEXT])) == new)
    chk('pal_written', struct.unpack_from('<4H', rom, PAL_OFF) == PAL_NEW, [hex(x) for x in struct.unpack_from('<4H', rom, PAL_OFF)])
    diff = [i for i in range(len(rom)) if rom[i] != before[i]] if state != 'redcream' else []
    chk('only_expected_bytes_changed', all(OFF <= i < NEXT or PAL_OFF <= i < PAL_OFF + 8 for i in diff), '%d bytes changed' % len(diff))
    chk('tail_matches_jp', rom[OFF+len(LZ)+pad:NEXT] == JP[OFF+len(LZ)+pad:NEXT])
for r in res: print('RESULT', *r)
if any(r[0] == 'FAIL' for r in res):
    print('photo011_redcream: FAIL, nothing written'); sys.exit(1)
dst.write_bytes(rom)
print('OUT', dst, '%08X' % (zlib.crc32(rom) & 0xffffffff), 'input state', state)
