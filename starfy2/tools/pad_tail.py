#!/usr/bin/env python3
"""pad_tail.py - move the VWF routine and width tables earlier so a 16 MiB
Starfy 2 build keeps a large trailing 0xFF tail for the official SuperCard
client's restart / real-time-save payload (issue #3).

The experiment en16-pad-exp.gba (CRC C6BD972E) moved this block back 0xC0000
by a hex edit and fixed two pointers. This tool does the same relocation in
source: it rewrites .org addresses in the scratch tree; overlay/patches/00_vwf_code.asm
assembles the routine at the new address.

  pad_tail.py prep TREE     rewrite scratch VWF.asm + overlay patches
  pad_tail.py final ROM     prove hook, code, tables, old site, and tail
"""
import sys, os, re, struct

DELTA = 0xC0000
VWF_CODE_OLD = 0x08FF6F38
VWF_CODE_NEW = VWF_CODE_OLD - DELTA          # 0x08F36F38
VWF_CODE_END = 0x08FF6FE6
TABLES_OLD = (0x08FF7000, 0x08FFA000, 0x08FFD000)
HOOK_PTR = 0x08003990
# SuperCard v2.71 restart+RTS payload is 71,752 bytes; keep margin.
MIN_TAIL = 71752 + 4096

def _read(path):
    return open(path, 'rb').read().decode('latin-1')

def _write(path, s):
    open(path, 'wb').write(s.encode('latin-1'))

def _sub(path, pat, rep, want, flags=re.I | re.M):
    s = _read(path)
    s2, k = re.subn(pat, rep, s, flags=flags)
    if k != want:
        sys.exit('pad_tail: %s: expected %d match(es) of %s, found %d' % (path, want, pat, k))
    _write(path, s2)
    return k

def prep(tree):
    n = 0
    vwf = os.path.join(tree, 'asm/VWF/VWF.asm')
    n += _sub(vwf, r'(?im)^(\.org 0x)08FF(7000|A000|D000)\b', r'\g<1>08F3\2', 3)
    p05 = os.path.join(tree, 'patches/05_vwf_cmp_lo.asm')
    if not os.path.isfile(p05):
        sys.exit('pad_tail: missing %s' % p05)
    # GBA addresses first, then the file-offset form used by readu16.
    n += _sub(p05, r'0x08FF6F(38|72)\b', r'0x08F36F\1', 4)  # two comments + error string + .org
    n += _sub(p05, r'0xFF6F72\b', r'0xF36F72', 1)
    p70 = os.path.join(tree, 'patches/70_intro_font_quotes.asm')
    n += _sub(p70, r'0x08FF7000\b', r'0x08F37000', 2)  # comment + .org
    # leftover hard-coded old placements in the scratch sources we own
    left = []
    for rel, skip in (
        ('asm/VWF/VWF.asm', False),
        ('patches/05_vwf_cmp_lo.asm', False),
        ('patches/70_intro_font_quotes.asm', False),
        ('patches/00_vwf_code.asm', True),  # documents both addresses
    ):
        p = os.path.join(tree, rel)
        if not os.path.isfile(p) or skip:
            continue
        s = _read(p)
        s = '\n'.join(re.sub(r';.*|//.*', '', l) for l in s.splitlines())
        for m in re.finditer(r'0x0?8FF(6F[0-9A-Fa-f]{2}|7000|A000|D000)\b', s, re.I):
            left.append('%s: %s' % (rel, m.group(0)))
    if left:
        sys.exit('pad_tail: unhandled old VWF placements:\n  ' + '\n  '.join(left))
    print('pad_tail: %d placements rewritten (VWF code 0x%08X, tables 0x08F37000/A000/D000)' % (n, VWF_CODE_NEW))

def final(rom):
    d = open(rom, 'rb').read()
    bad = []
    def u16(off):
        return struct.unpack_from('<H', d, off)[0]
    def u32(off):
        return struct.unpack_from('<I', d, off)[0]
    hook = u32(HOOK_PTR - 0x08000000)
    if hook != VWF_CODE_NEW + 1:
        bad.append('hook 0x%08X is 0x%08X, expected 0x%08X' % (HOOK_PTR, hook, VWF_CODE_NEW + 1))
    code_off = VWF_CODE_NEW - 0x08000000
    if u16(code_off) != 0xB510:
        bad.append('VWF code at 0x%08X does not start with push {r4, lr}' % VWF_CODE_NEW)
    if u16(code_off + 0x3A) != 0x4281:
        bad.append('width check at 0x%08X is 0x%04X, expected 0x4281' % (VWF_CODE_NEW + 0x3A, u16(code_off + 0x3A)))
    if u32(code_off + 0x7C) != TABLES_OLD[0] - DELTA:
        bad.append('table pointer in VWF code is 0x%08X, expected 0x%08X' % (u32(code_off + 0x7C), TABLES_OLD[0] - DELTA))
    old_off = VWF_CODE_OLD - 0x08000000
    old_end = VWF_CODE_END - 0x08000000
    if d[old_off:old_end].count(0xFF) != old_end - old_off:
        bad.append('old VWF code site 0x%08X-0x%08X is not 0xFF' % (VWF_CODE_OLD, VWF_CODE_END))
    # nothing of ours should remain in the old table area either
    old_tables_end = 0x01000000
    leftover = [i for i in range(old_off, min(len(d), old_tables_end)) if d[i] != 0xFF]
    if leftover:
        bad.append('%d non-FF bytes remain at/after old VWF site (first 0x%X)' % (len(leftover), leftover[0] + 0x08000000))
    # tables actually present
    for old in TABLES_OLD:
        new = old - DELTA
        off = new - 0x08000000
        if off + 4 > len(d) or d[off:off+16].count(0xFF) == 16:
            bad.append('width table at 0x%08X looks empty' % new)
    # quote-glyph widths written by 70_intro_font_quotes.asm
    t0 = (TABLES_OLD[0] - DELTA) - 0x08000000
    if d[t0 + 259:t0 + 261] != b'\x03\x06':
        bad.append('intro quote-glyph widths at table+259 are %s, expected 03 06' % d[t0+259:t0+261].hex())
    data_end = len(d[:0x1000000].rstrip(b'\xff')) if len(d) >= 0x1000000 else len(d.rstrip(b'\xff'))
    tail = min(len(d), 0x1000000) - data_end
    if tail < MIN_TAIL:
        bad.append('trailing 0xFF is only %d bytes (need >= %d for restart+RTS plus margin)' % (tail, MIN_TAIL))
    # 16 MiB builds must stay 16 MiB; 32 MiB is allowed when not --rom16
    if len(d) == 0x1000000:
        size_note = '16 MiB'
    elif len(d) == 0x2000000:
        size_note = '32 MiB'
    else:
        bad.append('size %d is not 16 or 32 MiB' % len(d))
        size_note = str(len(d))
    if bad:
        sys.exit('pad_tail FAILED: ' + '; '.join(bad))
    print('pad_tail: OK - hook 0x%08X, VWF 0x%08X, tables 0x08F37000+, data end 0x%X, %d bytes 0xFF after it (%s)' % (
        VWF_CODE_NEW + 1, VWF_CODE_NEW, data_end, tail, size_note))

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] not in ('prep', 'final'):
        sys.exit('usage: pad_tail.py prep TREE | pad_tail.py final ROM')
    {'prep': lambda: prep(a[1]), 'final': lambda: final(a[1])}[a[0]]()
