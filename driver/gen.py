b = bytes.fromhex(open("config.hex").read())
v = b[207:2053]
assert len(v) == int.from_bytes(v[4:6], "little")
r = bytearray()
i = count = 0
while i < len(v):
    a = bytearray(v[i : i + v[i]])
    i += len(a)
    if a[2] in (5, 7) and a[26:30] == (333333).to_bytes(4, "little"):
        assert a[30:34] == (400000).to_bytes(4, "little")
        a[21:25] = a[30:34]
        del a[26:30]
        a[25] -= 1
        a[0] -= 4
        a[13:17] = (int.from_bytes(a[13:17], "little") * 5 // 6).to_bytes(4, "little")
        count += 1
    r.extend(a)
assert count == 28
r[4:6] = len(r).to_bytes(2, "little")
pad = len(v) - len(r)
r.extend(bytes([pad, 255]) + bytes(pad - 2))
with open("table.h", "w") as f:
    for name, data in [("original", v), ("limited", r)]:
        print("static const unsigned char " + name + "[] = {", file=f)
        for j in range(0, len(data), 16):
            print(",".join(map(str, data[j : j + 16])) + ",", file=f)
        print("};", file=f)
