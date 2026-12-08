import os
import sys
from bisect import bisect_right
from math import gcd

def solve_case(ws, vs, W):
    n = len(ws)
    if n == 0:
        return 0
    sum_w = 0
    sum_v = 0
    for i in range(n):
        sum_w += ws[i]
        sum_v += vs[i]
    if sum_w <= W:
        return sum_v
    if n == 1:
        return vs[0] if ws[0] <= W else 0
    cap_cells = n * (W + 1) if W <= 4000000 else 1 << 62
    val_cells = n * (sum_v + 1) if sum_v <= 4000000 else 1 << 62
    best_dp = cap_cells if cap_cells < val_cells else val_cells
    if best_dp <= 30000:
        return dp_solve(ws, vs, W, sum_v, cap_cells <= val_cells)
    # Branch and bound first: it proves most random instances in a few
    # hundred nodes. The node budget is a count, never a clock, so two
    # runs always take the same path. Two shapes skip it: small-value
    # instances, where the fractional bound is weak and the value DP is
    # cheap, and many-items-tiny-capacity instances, where weight-class
    # reduction makes the capacity DP nearly free.
    skip_bb = False
    if val_cells < cap_cells and sum_v <= 5000 and n >= 100:
        skip_bb = True
    if cap_cells <= 2000000 and n > 8 * (W + 1):
        skip_bb = True
    if n <= 6000 and not skip_bb:
        budget = best_dp // 200
        if budget < 2500:
            budget = 2500
        elif budget > 10000:
            budget = 10000
        if n <= 32 and best_dp > 2000000:
            budget = 5000
        ans = branch_and_bound(ws, vs, W, budget)
        if ans is not None:
            return ans
    if n <= 36 and (1 << (n // 2)) * 8 < best_dp:
        return meet_in_middle(ws, vs, W)
    if best_dp < (1 << 62):
        return dp_solve(ws, vs, W, sum_v, cap_cells <= val_cells)
    if n <= 40:
        return meet_in_middle(ws, vs, W)
    return frontier_solve(ws, vs, W)


def dp_solve(ws, vs, W, sum_v, by_capacity):
    if by_capacity:
        return dp_capacity_swar(ws, vs, W)
    return dp_value_swar(ws, vs, W, sum_v)


def dp_capacity_swar(ws, vs, W):
    # Scale down by a common divisor when one exists.
    g = W
    for w in ws:
        g = gcd(g, w)
        if g == 1:
            break
    if g > 1:
        W //= g
        ws = [w // g for w in ws]
    # Keep only the best floor(W/w) values of each weight class: no
    # feasible set uses more items of one weight than that.
    n = len(ws)
    if n > W:
        groups = {}
        for i in range(n):
            w = ws[i]
            lst = groups.get(w)
            if lst is None:
                groups[w] = [vs[i]]
            else:
                lst.append(vs[i])
        ws2 = []
        vs2 = []
        for w, lst in groups.items():
            k = W // w
            if len(lst) > k:
                lst.sort(reverse=True)
                del lst[k:]
            ws2.extend([w] * len(lst))
            vs2.extend(lst)
        ws = ws2
        vs = vs2
        n = len(ws)
    lanes = W + 1
    # Lane width: the high bit must stay above every reachable lane
    # value (at most the total value), and narrower lanes mean smaller
    # big-int operands. 48 bits always suffices (total value < 2^45).
    sum_v = 0
    for v in vs:
        sum_v += v
    lane_bits = 32 if sum_v < (1 << 31) else 48
    lane_max = (1 << lane_bits) - 1
    rep = int.from_bytes((b"\x01" + b"\0" * (lane_bits // 8 - 1)) * lanes, "little")
    high = rep << (lane_bits - 1)
    full = (1 << (lanes * lane_bits)) - 1
    dp = 0
    masks = {}
    for i in range(n):
        w = ws[i]
        shift = w * lane_bits
        keep = masks.get(w)
        if keep is None:
            keep = full ^ ((1 << shift) - 1)
            masks[w] = keep
        cand = ((dp << shift) + vs[i] * rep) & keep
        d = (dp | high) - cand
        mask = ((d & high) >> (lane_bits - 1)) * lane_max
        dp = cand ^ ((dp ^ cand) & mask)
    return (dp >> (W * lane_bits)) & lane_max


def dp_value_swar(ws, vs, W, sum_v):
    g = 0
    for v in vs:
        g = gcd(g, v)
        if g == 1:
            break
    if g > 1:
        vs = [v // g for v in vs]
        sum_v //= g
    # Per value class, keep the lightest items whose weights can still
    # fit together; heavier ones can never all be taken.
    n = len(ws)
    if n > 200:
        groups = {}
        for i in range(n):
            v = vs[i]
            lst = groups.get(v)
            if lst is None:
                groups[v] = [ws[i]]
            else:
                lst.append(ws[i])
        ws2 = []
        vs2 = []
        for v, lst in groups.items():
            if len(lst) > 1:
                lst.sort()
                run = 0
                keep = 0
                for w in lst:
                    run += w
                    if run > W:
                        break
                    keep += 1
                del lst[keep:]
            ws2.extend(lst)
            vs2.extend([v] * len(lst))
        ws = ws2
        vs = vs2
        n = len(ws)
    # 56-bit lanes: the sentinel INF = total weight + 1 stays below
    # 2^55 (total weight <= 2e16), so INF + any weight never carries
    # into the next lane and the high bit stays above every lane.
    sum_w = 0
    for w in ws:
        sum_w += w
    inf = sum_w + 1
    lane_bits = 56
    lane_max = (1 << lane_bits) - 1
    lanes = sum_v + 1
    rep = int.from_bytes(b"\x01\0\0\0\0\0\0" * lanes, "little")
    high = rep << (lane_bits - 1)
    full = (1 << (lanes * lane_bits)) - 1
    inf_rep = inf * rep
    dp = inf_rep ^ inf  # lane 0 = 0, every other lane = INF
    masks = {}
    for i in range(n):
        v = vs[i]
        shift = v * lane_bits
        low = masks.get(v)
        if low is None:
            low = (1 << shift) - 1
            masks[v] = low
        cand = ((dp << shift) + ws[i] * rep) & full
        cand |= inf_rep & low
        d = (dp | high) - cand
        mask = ((d & high) >> (lane_bits - 1)) * lane_max
        dp = dp ^ ((dp ^ cand) & mask)
    raw = dp.to_bytes(lanes * 7, "little")
    ans = 0
    for v in range(sum_v, 0, -1):
        if int.from_bytes(raw[v * 7:v * 7 + 7], "little") <= W:
            ans = v
            break
    return ans * g


def branch_and_bound(ws, vs, W, budget):
    n = len(ws)
    order = sorted(range(n), key=lambda i: -((vs[i] << 62) // ws[i]))
    # The fractional bound is only valid in exact density order; the
    # scaled key can misorder near-equal densities, so verify and fall
    # back to an exact comparison sort when it did.
    exact = True
    for j in range(n - 1):
        a = order[j]
        b = order[j + 1]
        if vs[a] * ws[b] < vs[b] * ws[a]:
            exact = False
            break
    if not exact:
        from functools import cmp_to_key

        def cmp(a, b):
            left = vs[a] * ws[b]
            right = vs[b] * ws[a]
            if left > right:
                return -1
            if left < right:
                return 1
            return 0

        order = sorted(range(n), key=cmp_to_key(cmp))
    w = [ws[i] for i in order]
    v = [vs[i] for i in order]
    pw = [0] * (n + 1)
    pv = [0] * (n + 1)
    for i in range(n):
        pw[i + 1] = pw[i] + w[i]
        pv[i + 1] = pv[i] + v[i]
    # Incumbents: density greedy and the best single item.
    best = 0
    cap = W
    got = 0
    for i in range(n):
        if w[i] <= cap:
            cap -= w[i]
            got += v[i]
    if got > best:
        best = got
    for i in range(n):
        if v[i] > best:
            best = v[i]
    # Core reduction: with the LP (fractional) optimum as the bound,
    # an item whose reduced cost beats the LP-to-incumbent gap is in
    # every optimal solution (before the break item) or in none (after
    # it). Fix those and branch only on the remaining core.
    br = bisect_right
    b = br(pw, W, 0, n + 1) - 1
    if b >= n:
        return pv[n]
    wb = w[b]
    vb = v[b]
    gap_num = pv[b] * wb + (W - pw[b]) * vb - best * wb
    base_v = 0
    cap_w = W
    cw = []
    cv = []
    for i in range(n):
        if i < b:
            if v[i] * wb - vb * w[i] > gap_num:
                base_v += v[i]
                cap_w -= w[i]
                continue
        elif i > b:
            if vb * w[i] - v[i] * wb > gap_num:
                continue
        cw.append(w[i])
        cv.append(v[i])
    m = len(cw)
    if m == 0:
        return base_v
    pw = [0] * (m + 1)
    pv = [0] * (m + 1)
    for i in range(m):
        pw[i + 1] = pw[i] + cw[i]
        pv[i + 1] = pv[i] + cv[i]
    # Achievable core incumbent: density greedy over the core.
    found = 0
    cap = cap_w
    for i in range(m):
        if cw[i] <= cap:
            cap -= cw[i]
            found += cv[i]
    # Pruning limit: an achievable value, tightened by the global
    # incumbent (best - base_v lower-bounds the core optimum, so
    # anything below it can also be pruned).
    limit = found
    low = best - base_v - 1
    if low > limit:
        limit = low
    si = [0]
    sc = [cap_w]
    sv = [0]
    nodes = 0
    while si:
        i = si.pop()
        cap = sc.pop()
        val = sv.pop()
        nodes += 1
        if nodes > budget:
            return None
        if i == m:
            if val > found:
                found = val
                if val > limit:
                    limit = val
            continue
        end = br(pw, pw[i] + cap, i, m + 1) - 1
        bound = val + pv[end] - pv[i]
        if end == m:
            if bound > found:
                found = bound
                if bound > limit:
                    limit = bound
            continue
        rem = cap - (pw[end] - pw[i])
        if bound * cw[end] + rem * cv[end] <= limit * cw[end]:
            continue
        wi = cw[i]
        si.append(i + 1)
        sc.append(cap)
        sv.append(val)
        if wi <= cap:
            si.append(i + 1)
            sc.append(cap - wi)
            sv.append(val + cv[i])
    return base_v + found


def meet_in_middle(ws, vs, W):
    # Subsets are encoded as single ints (weight << 48 | value); the
    # value field never carries (total value < 2^45), so one add and
    # one compare per subset keeps it inside the capacity.
    n = len(ws)
    half = n // 2
    limit = (W << 48) | ((1 << 48) - 1)
    left = enumerate_half(ws[:half], vs[:half], limit)
    right = enumerate_half(ws[half:], vs[half:], limit)
    right.sort()
    rw = []
    rv = []
    top = -1
    vmask = (1 << 48) - 1
    for k in right:
        v = k & vmask
        if v > top:
            rw.append(k >> 48)
            rv.append(v)
            top = v
    left.sort()
    best = 0
    top = -1
    br = bisect_right
    for k in left:
        v = k & vmask
        if v <= top:
            continue
        top = v
        j = br(rw, W - (k >> 48)) - 1
        cand = v + rv[j]
        if cand > best:
            best = cand
    return best


def enumerate_half(ws, vs, limit):
    keys = [0]
    for i in range(len(ws)):
        d = (ws[i] << 48) + vs[i]
        keys += [k + d for k in keys if k + d <= limit]
    return keys


def frontier_solve(ws, vs, W):
    pairs = [(0, 0)]
    for i in range(len(ws)):
        w = ws[i]
        v = vs[i]
        merged = []
        a = pairs
        b = [(pw + w, pv + v) for pw, pv in pairs if pw + w <= W]
        ia = 0
        ib = 0
        top = -1
        la = len(a)
        lb = len(b)
        while ia < la or ib < lb:
            if ib >= lb or (ia < la and a[ia][0] <= b[ib][0]):
                pw, pv = a[ia]
                ia += 1
            else:
                pw, pv = b[ib]
                ib += 1
            if pv > top:
                merged.append((pw, pv))
                top = pv
        pairs = merged
    return pairs[-1][1]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    data = None
    stem = None
    if os.path.isdir(in_dir):
        names = sorted(os.listdir(in_dir))
        for name in names:
            if name.endswith(".in"):
                stem = name[:-3]
                with open(os.path.join(in_dir, name), "rb") as fh:
                    data = fh.read()
                break
    if data is None:
        data = sys.stdin.buffer.read()
    ints = list(map(int, data.split()))
    out = []
    if ints:
        pos = 1
        total = len(ints)
        for _ in range(ints[0]):
            if pos + 1 >= total:
                out.append("0")
                continue
            n_items = ints[pos]
            cap = ints[pos + 1]
            pos += 2
            ws = []
            vs = []
            for _ in range(n_items):
                w = ints[pos]
                v = ints[pos + 1]
                pos += 2
                if w <= cap and v > 0:
                    ws.append(w)
                    vs.append(v)
            out.append(str(solve_case(ws, vs, cap)))
    text = "\n".join(out)
    if text:
        text += "\n"
    if stem is not None:
        with open(os.path.join(out_dir, stem + ".out"), "w") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
