import ctypes as c
import pathlib
import struct
import sys

b = bytes.fromhex(open("config.hex").read())
f = c.CDLL(str(pathlib.Path(sys.argv[1]).resolve())).Test
f.argtypes = [c.c_void_p, c.c_ulong]


def apply(x, change=False):
    a = c.create_string_buffer(x + b"guard")
    assert f(a, len(x)) == int(change)
    assert a.raw[len(x) :] == b"guard\0"
    if not change:
        assert a.raw[: len(x)] == x
    return a.raw[: len(x)]


for n in range(len(b)):
    apply(b[:n])
for n in range(207, 2053):
    a = bytearray(b)
    a[n] ^= 1
    apply(bytes(a))
y = apply(b, True)
apply(y)
assert b[:207] == y[:207] and b[2053:] == y[2053:]


def read(x):
    d = {}
    i = 0
    while i < len(x):
        l, t = x[i : i + 2]
        assert l >= 2 and i + l <= len(x)
        a = x[i : i + l]
        if i == 207:
            end = i + int.from_bytes(a[4:6], "little")
        if 207 < i < 2053 and t == 36 and a[2] in [5, 7]:
            assert l == 26 + 4 * a[25]
            key = (a[2], a[3], *struct.unpack_from("<HH", a, 5))
            default = struct.unpack_from("<I", a, 21)[0]
            rates = list(struct.unpack_from("<" + "I" * a[25], a, 26))
            assert default in rates and key not in d
            d[key] = (default, rates)
        i += l
        if i >= 223 and i <= 2053 and t == 36:
            last = i
    assert i == len(x) and last == end
    return d


u, v = read(b), read(y)
assert len(u) == len(v) == 38
for k, (default, rates) in u.items():
    assert v[k] == (
        400000 if default == 333333 else default,
        [r for r in rates if r != 333333],
    )
print(
    "OK",
    len(u),
    "entries,",
    sum(u[k] != v[k] for k in u),
    "modified,",
    len(b),
    "short reads, 1846 mutations, audio unchanged",
)
