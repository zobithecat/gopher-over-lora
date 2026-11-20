#!/usr/bin/env python3
"""Conducted TX power check — PROTOCOL.md §2 "Conducted TX power check".

Node antenna port -> attenuator (>= 40 dB) -> Airspy. For each power setting the node keys
one long frame; this captures it and reports the in-band burst power in dBFS at a fixed,
manual SDR gain. dBFS is relative: steps of one radio compare directly, and an absolute
figure needs one reference radio measured through the same chain (--ref).

  txpower.py sx  --port /dev/cu.usbmodemXXXX --dbm 22,17,14,10,5 [--ilim 140]
      a node with the serial hooks  p<dBm>  i<mA>  k   (t-deck-os)
  txpower.py dx  --port /dev/cu.usbmodemXXXX --bridge --steps 0-18
      a DX-LR0x modem: AT+POWE<n>, then a 118 B packet. --bridge = through a node
      firmware's raw bridge (console `a`, 0x1D to leave); without it the port is the modem.
  txpower.py listen
      measure whatever burst shows up (key the node yourself).

Needs: airspy_rx on PATH, numpy, pyserial.
"""
import argparse, os, subprocess, sys, tempfile, time
import numpy as np

BLK_MS = 1e-3


def capture(a, key):
    """Start an IQ capture, call key() once samples are flowing, return complex samples."""
    fd, path = tempfile.mkstemp(suffix=".iq"); os.close(fd)
    n = int(a.rate * a.seconds)
    p = subprocess.Popen(["airspy_rx", "-r", path, "-f", "%.4f" % a.freq, "-a", str(a.rate), "-t", "0",
                          "-l", str(a.lna), "-m", str(a.mixer), "-v", str(a.vga), "-n", str(n)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.3)                      # airspy_rx needs about a second before samples flow
        key()
        p.wait(timeout=a.seconds + 20)
        x = np.fromfile(path, dtype=np.float32)
    finally:
        if p.poll() is None:
            p.kill()
        os.remove(path)
    return x[0::2] + 1j * x[1::2]


def analyse(x, rate):
    """In-band power of the one burst in x. None if nothing rose out of the floor."""
    blk = int(rate * BLK_MS)
    m = len(x) // blk
    if m < 200:
        return None
    pw = (np.abs(x[: m * blk]) ** 2).reshape(m, blk).mean(axis=1)
    floor, peak = np.median(pw), np.percentile(pw, 99.5)
    if peak < floor * 4:
        return None
    idx = np.flatnonzero(pw > floor + (peak - floor) * 0.5)
    a, b = idx[0], idx[-1]
    if b - a <= 80:                           # under 80 ms: too short to trim the ramps
        return None
    core = pw[a + 20:b - 20]                  # drop 20 ms at each end (PA ramp, block edges)
    burst = x[(a + 20) * blk:(b - 20) * blk]
    N = 1 << 16
    sp = np.zeros(N)
    for i in range(min(len(burst) // N, 12)):
        sp += np.abs(np.fft.fftshift(np.fft.fft(burst[i * N:(i + 1) * N] * np.hanning(N)))) ** 2
    f = (np.arange(N) - N // 2) * rate / N
    w = max(1, int(125e3 / (rate / N)))
    cen = f[int(np.argmax(np.convolve(sp, np.ones(w) / w, mode="same")))]   # strongest 125 kHz window
    inb = np.abs(f - cen) <= 100e3
    far = (np.abs(f - cen) >= 400e3) & (np.abs(f) < 0.4 * rate)
    frac = max(sp[inb].sum() - np.median(sp[far]) * inb.sum(), 1e-30) / sp.sum()
    return dict(dbfs=10 * np.log10(core.mean() * frac), dur=(b - a + 1) * BLK_MS, f0=cen,
                floor=10 * np.log10(floor), peak=float(max(np.abs(burst.real).max(), np.abs(burst.imag).max())))


def measure(a, key, label):
    runs = []
    for _ in range(a.repeat):
        r = analyse(capture(a, key), a.rate)
        if r:
            runs.append(r)
        time.sleep(0.6)
    if not runs:
        print("%-10s no burst seen" % label, flush=True)
        return None
    med = float(np.median([r["dur"] for r in runs]))
    good = [r for r in runs if abs(r["dur"] - med) <= 0.15 * med] or runs    # a second frame in the window stretches dur
    d = float(np.mean([r["dbfs"] for r in good]))
    spread = max(r["dbfs"] for r in good) - min(r["dbfs"] for r in good)
    clip = max(r["peak"] for r in good)
    line = "%-10s %7.2f dBFS" % (label, d)
    if a.ref is not None:
        line += "  %6.2f dBm" % (d + a.ref)
    line += "  (n=%d spread %.2f dB  dur %.2f s  f0 %+.1f kHz  floor %.1f  peak %.3f%s)" % (
        len(good), spread, med, good[0]["f0"] / 1e3, good[0]["floor"], clip, "  CLIPPING" if clip > 0.7 else "")
    print(line, flush=True)
    return d


def rd(s, t, text_only=False):
    end, out = time.time() + t, b""
    while time.time() < end:
        out += s.read(4096)
    if text_only:                             # some benches put stray control bytes on the modem's TXD
        out = bytes(c for c in out if c >= 0x20 or c in (10, 13))
    return out.decode("utf-8", "replace")


def parse_list(s):
    out = []
    for part in s.split(","):
        if "-" in part[1:]:
            lo, hi = part[0] + part[1:].split("-")[0], part[1:].split("-")[1]
            out += list(range(int(lo), int(hi) + 1))
        else:
            out.append(int(part))
    return out


def cmd_sx(a):
    import serial
    s = serial.Serial(a.port, 115200, timeout=0.1)
    time.sleep(0.5); s.reset_input_buffer()

    def hook(c):
        s.reset_input_buffer(); s.write((c + "\n").encode())
        ack = [l for l in rd(s, 1.0).splitlines() if "[cal]" in l]
        if not ack or not ack[-1].rstrip().endswith("-> 0"):
            sys.exit("node refused %r: %s (does this firmware have the p/i/k hooks?)" % (c, ack))

    if a.ilim is not None:
        hook("i%d" % a.ilim)
        print("PA current limit %d mA" % a.ilim)
    for dbm in parse_list(a.dbm):
        hook("p%d" % dbm)
        measure(a, lambda: (s.write(b"k"), s.flush()), "set %d" % dbm)
    if a.restore is not None:
        hook("p%d" % a.restore)
    print("note: p/i settings last until the node reboots%s"
          % ("" if a.restore is None else "; power left at %d" % a.restore))


def cmd_dx(a):
    import serial
    s = serial.Serial(a.port, a.baud, timeout=0.1)
    payload = b"U" * 118 + b"\r\n"

    def toggle():
        s.reset_input_buffer(); s.write(b"+++\r\n")
        return rd(s, 1.5, True)

    def enter():
        r = toggle()
        if "Entry" not in r:
            r = toggle()                      # we were already inside AT: that one left it
        if "Entry" not in r:
            sys.exit("AT entry failed: %r" % r)

    def leave():
        toggle(); time.sleep(1.2); s.reset_input_buffer()      # the modem restarts on leaving AT

    def query():
        s.write(b"AT+POWE\r\n")
        for tok in rd(s, 0.7, True).replace(" ", "").split():
            if tok.startswith("+POWE="):
                return int(tok[6:])
        return None

    if a.bridge:
        s.write(b"\x1d\n"); time.sleep(0.4); s.reset_input_buffer()
        s.write(b"a\n")
        if "RAWBRIDGE] on" not in rd(s, 0.8):
            sys.exit("no raw bridge on this port (node console `a`)")
    try:
        enter(); was = query(); leave()
        print("AT+POWE was %s" % was)
        for n in parse_list(a.steps):
            enter()
            s.write(("AT+POWE%d\r\n" % n).encode()); rd(s, 0.7)
            got = query(); leave()
            if got != n:
                print("step %-5d not applied (modem says %s)" % (n, got)); continue
            measure(a, lambda: (s.write(payload), s.flush()), "step %d" % n)
        back = a.restore if a.restore is not None else was
        if back is not None:
            enter(); s.write(("AT+POWE%d\r\n" % back).encode()); rd(s, 0.7); leave()
            print("AT+POWE restored to %d" % back)
    finally:
        if a.bridge:
            s.write(b"\x1d"); time.sleep(0.3)
        s.close()


def cmd_listen(a):
    print("key the node now...")
    measure(a, lambda: None, "burst")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freq", type=float, default=922.0, help="MHz")
    ap.add_argument("--rate", type=int, default=3_000_000, help="Airspy sample rate")
    ap.add_argument("--seconds", type=float, default=3.2, help="capture length per burst")
    ap.add_argument("--lna", type=int, default=0)
    ap.add_argument("--mixer", type=int, default=0)
    ap.add_argument("--vga", type=int, default=12, help="keep one value for a whole comparison")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--ref", type=float, default=None, help="dBFS -> dBm offset from a reference radio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sx"); p.add_argument("--port", required=True); p.add_argument("--dbm", required=True)
    p.add_argument("--ilim", type=int); p.add_argument("--restore", type=int); p.set_defaults(fn=cmd_sx)
    p = sub.add_parser("dx"); p.add_argument("--port", required=True); p.add_argument("--steps", required=True)
    p.add_argument("--bridge", action="store_true"); p.add_argument("--baud", type=int, default=9600)
    p.add_argument("--restore", type=int); p.set_defaults(fn=cmd_dx)
    p = sub.add_parser("listen"); p.set_defaults(fn=cmd_listen)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
