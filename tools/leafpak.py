"""Minimal To Heart (LVNS3) LEAFPACK reader for analysis."""
import struct, sys

KEY = bytes([0xd1, 0x58, 0x6a, 0x56, 0x9a, 0x13, 0xa5, 0xf7, 0x7c, 0x3e, 0x74])

def dec(buf):
    return bytes((b - KEY[i % 11]) & 0xff for i, b in enumerate(buf))

def read_pak(path):
    d = open(path, 'rb').read()
    assert d[:8] == b'LEAFPACK', d[:8]
    n = struct.unpack_from('<H', d, 8)[0]
    tbl = dec(d[len(d) - 24 * n:])
    files = []
    for i in range(n):
        e = tbl[i*24:(i+1)*24]
        name = e[:8].decode('ascii', 'replace').strip() + '.' + e[8:11].decode('ascii', 'replace').strip('\0 ')
        pos, ln, nxt = struct.unpack_from('<III', e, 12)
        files.append((name, pos, ln, nxt))
    return d, files

def extract(d, f):
    _, pos, ln, _ = f
    return dec(d[pos:pos+ln])

def lzs2(src, size):
    ring = bytearray(0x1011); idx = 0xfee; out = bytearray(); p = 0; cnt = 0; flag = 0
    while len(out) < size:
        if cnt > 0:
            cnt -= 1; flag = (flag << 1) & 0xff
        else:
            flag = (~src[p]) & 0xff; p += 1; cnt = 7
        if flag & 0x80:
            c = (~src[p]) & 0xff; p += 1
            out.append(c); ring[idx] = c; idx = (idx + 1) & 0xfff
        else:
            lf = (~(src[p] | (src[p+1] << 8))) & 0xffff; p += 2
            ln = (lf & 0xf) + 3; li = lf >> 4
            for _ in range(ln):
                c = ring[li]; out.append(c); ring[idx] = c
                li = (li + 1) & 0xfff; idx = (idx + 1) & 0xfff
    return bytes(out[:size])

def split_scene(raw):
    ps = struct.unpack_from('<H', raw, 0)[0] * 16
    pt = struct.unpack_from('<H', raw, 2)[0] * 16
    ss = struct.unpack_from('<I', raw, ps)[0]
    ts = struct.unpack_from('<I', raw, pt)[0]
    return lzs2(raw[ps+4:], ss), lzs2(raw[pt+4:], ts)

if __name__ == '__main__':
    d, files = read_pak(sys.argv[1])
    print(len(files), 'files')
    for f in files[:5] + files[-5:]:
        print(f)
