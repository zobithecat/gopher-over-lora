#!/usr/bin/env python3
"""
airtime.py — LoRa ToA / 채널용량 / 충돌모형 계산기

이 폴더의 모든 문서에 실린 수치는 이 스크립트로 재현된다.
의존성 없음 (표준 라이브러리만).

    python3 tools/airtime.py            # 전체 표 출력
    python3 tools/airtime.py toa 79     # 단일 ToA 계산

PHY 기본값은 src/lora_rf.h 와 일치: SF9 / BW125 / CR4:6 / CRC off / preamble 8
"""
import math
import sys

# ── PHY (src/lora_rf.h 와 동기화할 것) ──────────────────────────────────────
SF, BW, CR_DENOM, CRC_ON, PREAMBLE = 9, 125_000, 6, False, 8
ENV_BYTES = 19   # "R|P10|4294967295|3|"  텍스트 envelope
GD_HEADER = 12   # "!GD\t<art_id>\t<i>\t<n>\t"


def toa_ms(payload_bytes, sf=SF, bw=BW, cr_denom=CR_DENOM,
           crc=CRC_ON, preamble=PREAMBLE, implicit_header=False):
    """Semtech AN1200.13 기준 Time-on-Air (ms)."""
    de = 1 if (sf >= 11 and bw == 125_000) else 0      # low data rate optimize
    cr = cr_denom - 4                                   # 1..4
    t_sym = (2 ** sf) / bw * 1000.0
    t_preamble = (preamble + 4.25) * t_sym
    num = 8 * payload_bytes - 4 * sf + 28 + (16 if crc else 0) - (20 if implicit_header else 0)
    den = 4 * (sf - 2 * de)
    n_payload = 8 + max(math.ceil(num / den) * (cr + 4), 0)
    return t_preamble + n_payload * t_sym


def bitrate_bps(sf=SF, bw=BW, cr_denom=CR_DENOM):
    return sf * (bw / (2 ** sf)) * (4 / cr_denom)


# ── 충돌 모형 ────────────────────────────────────────────────────────────────
def p_success_aloha(G):
    """순수 ALOHA 성공확률."""
    return math.exp(-2 * G)


def p_success_csma(G, a, hidden=0.0):
    """
    CAD 기반 CSMA + 숨은단말.
    들리는 쌍은 취약창(a)만, 안 들리는 쌍은 패킷 전체가 취약창.
    """
    return math.exp(-2 * G * (a * (1 - hidden) + hidden))


def allowed_util(target, a=None, hidden=1.0):
    """목표 성공률을 만족하는 채널 이용률(=성공 처리량 근사)."""
    k = 2 * (a * (1 - hidden) + hidden) if a is not None else 2.0
    return -math.log(target) / k


def rounds_for(target, p_per_round):
    """최종 target 도달에 필요한 재전송 라운드 수."""
    if p_per_round >= target:
        return 1
    return math.ceil(math.log(1 - target) / math.log(1 - p_per_round))


def csma_throughput_nonpersistent(G, a):
    return G * math.exp(-a * G) / (G * (1 + 2 * a) + math.exp(-a * G))


def csma_throughput_1persistent(G, a):
    e = math.exp(-G * (1 + 2 * a))
    num = G * (1 + G + a * G * (1 + G + a * G / 2)) * e
    den = G * (1 + 2 * a) - (1 - math.exp(-a * G)) + (1 + a * G) * e
    return num / den


def peak(fn, *args, hi=20.0):
    best, g = 0.0, 0.001
    while g < hi:
        v = fn(g, *args)
        if v > best:
            best = v
        g *= 1.01
    return best


# ── 버스트 시뮬레이션 ────────────────────────────────────────────────────────
def burst_contention(n_nodes, slot_s, window=16, trials=3000, seed=7):
    """전 노드 동시 트리거 → 이진지수 백오프로 전원 성공까지의 시간(초)."""
    import random
    rng = random.Random(seed)
    out = []
    for _ in range(trials):
        pending = {i: (rng.randrange(window), 0) for i in range(n_nodes)}
        slot = 0
        while pending and slot < 200_000:
            firing = [i for i, (s, _) in pending.items() if s == slot]
            if len(firing) == 1:
                del pending[firing[0]]
            elif len(firing) > 1:
                for i in firing:
                    _, r = pending[i]
                    r = min(r + 1, 6)
                    pending[i] = (slot + 1 + rng.randrange(window * (2 ** r)), r)
            slot += 1
        out.append(slot * slot_s)
    out.sort()
    return out[len(out) // 2], out[int(len(out) * 0.95)]


# ── 리포트 ───────────────────────────────────────────────────────────────────
def report():
    T_SYM = (2 ** SF) / BW * 1000
    uplink_pkt = ENV_BYTES + 14           # envelope + 바이너리 상태 14B
    T = toa_ms(uplink_pkt)
    a_cad2 = 2 * T_SYM / T
    slots_hr = 3600 / (T / 1000)

    print(f"PHY: SF{SF} / BW{BW//1000}k / CR4:{CR_DENOM} / CRC {'on' if CRC_ON else 'off'} "
          f"/ preamble {PREAMBLE}")
    print(f"     심볼시간 {T_SYM:.3f} ms · 비트레이트 {bitrate_bps():.0f} bps "
          f"= {bitrate_bps()/8:.0f} B/s\n")

    print("── ToA ────────────────────────────────────────────")
    for pl, note in [(20, ""), (30, ""), (33, "envelope+상태14B (업링크 슬롯)"),
                     (37, "envelope+HB"), (79, "envelope+!GD 60B라인 (현행)"),
                     (231, "envelope+!GD 200B본문 (제안)")]:
        print(f"  {pl:>4} B  {toa_ms(pl):>8.1f} ms   {note}")

    print("\n── !GD 기사 스트림 (본문 1600 B) ──────────────────")
    for chunk, tx, lab in [(48, 3, "현행: 60B라인 / ttl=3"),
                           (200, 3, "청크 200B / ttl=3"),
                           (200, 1, "청크 200B / ttl=1 (hop적응)")]:
        n = math.ceil(1600 / chunk)
        t = toa_ms(ENV_BYTES + GD_HEADER + chunk)
        print(f"  {lab:<32} {n:>2}청크 × {t:>7.1f} ms × {tx} = {n*t*tx/1000:>5.1f} s")

    print("\n── CSMA 최대 처리량 (a = CAD2심볼/ToA = %.3f) ─────" % a_cad2)
    for lab, fn, args in [("순수 ALOHA", lambda g: g * math.exp(-2 * g), ()),
                          ("슬롯 ALOHA", lambda g: g * math.exp(-g), ()),
                          ("1-지속 CSMA", csma_throughput_1persistent, (a_cad2,)),
                          ("비지속 CSMA", csma_throughput_nonpersistent, (a_cad2,))]:
        print(f"  {lab:<14} {peak(fn, *args):>6.1%}")
    print(f"  {'스케줄 TDMA':<14} {0.80:>6.1%}  (가드/공슬롯 손실 반영 가정)")

    print("\n── 99% 성공률 허용 이용률 · 숨은단말 민감도 ────────")
    print(f"  {'h':>6}{'이용률':>10}{'총 성공/h':>12}{'20노드 노드당':>15}")
    for h in (0.0, 0.05, 0.10, 0.25, 0.50, 1.0):
        u = allowed_util(0.99, a_cad2, h)
        print(f"  {h:>6.2f}{u:>9.2%}{slots_hr*u:>12.0f}{slots_hr*u/20:>12.0f}/h")

    print("\n── ACK+재전송: 라운드당 성공률 → 최종 도달률 ───────")
    print(f"  {'p':>6}{'2R':>9}{'3R':>9}{'4R':>9}")
    for p in (0.5, 0.6, 0.7, 0.78, 0.8, 0.9):
        print(f"  {p:>6.0%}" + "".join(f"{1-(1-p)**r:>9.1%}" for r in (2, 3, 4)))
    print(f"  → 최종 99%에 필요한 라운드당 성공률(3R): "
          f"{1-(1-0.99)**(1/3):.1%}")

    print("\n── 노드당 시간당 업링크 (최종 전달률 99%) ──────────")
    print(f"  {'구성':<34}{'1ch':>8}{'4ch':>8}{'8ch':>8}")
    configs = [("경합, 재전송없음, h=0.5", 0.5, 1, False),
               ("+CAD/CSMA (h=0.25)", 0.25, 1, False),
               ("+ACK·재전송 3R (h=0.25)", 0.25, 3, False),
               ("비콘 스케줄 슬롯", None, 1, True)]
    for lab, h, rounds, sched in configs:
        vals = []
        for C in (1, 4, 8):
            if sched:
                u = 0.80
            else:
                p = 1 - (1 - 0.99) ** (1 / rounds)
                u = min(allowed_util(p, a_cad2, h), 0.8)
            vals.append(slots_hr * u * C / 20)
        print(f"  {lab:<34}" + "".join(f"{v:>8.0f}" for v in vals))

    print("\n── 재난 동시발생 버스트 (슬롯 %.0f ms) ─────────────" % T)
    print(f"  {'노드':>5}{'스케줄':>10}{'경합 중앙':>11}{'경합 95%':>11}{'배수':>8}")
    for n in (10, 20, 50, 100, 200):
        med, p95 = burst_contention(n, T / 1000)
        det = n * T / 1000
        print(f"  {n:>5}{det:>9.1f}s{med:>10.1f}s{p95:>10.1f}s{p95/det:>7.1f}x")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "toa":
        print(f"{toa_ms(int(sys.argv[2])):.2f} ms")
    else:
        report()
