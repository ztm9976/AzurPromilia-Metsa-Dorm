"""Reproduce the two local TRS transforms with pure double-precision math."""
import json
import math
import random
from _paths import report_path


Y = (0., 1., 0.)
SEED = 5107004
LIMIT = 2.e-10


def add(a, b):
    return tuple(x+y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def mul(s, a):
    return tuple(s*x for x in a)


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    r, s, t = b
    return y*t-z*s, z*r-x*t, x*s-y*r


def unit(v):
    n = math.hypot(*v)
    if not math.isfinite(n) or n <= 1.e-12:
        raise ValueError("骨轴退化")
    return mul(1/n, v)


def from_y(axis):
    # atan2 avoids cancellation near antiparallel. The exact -Y case can
    # use any perpendicular rotation axis because X and Z scale identically.
    c = cross(Y, axis)
    n = math.hypot(*c)
    h = .5*math.atan2(n, dot(Y, axis))
    u = mul(1/n, c) if n else (1., 0., 0.)
    return mul(math.sin(h), u), math.cos(h)


def turn(q, p):
    u, w = q
    t = mul(2, cross(u, p))
    return add(p, add(mul(w, t), cross(u, t)))


def radial(p, k):
    return k*p[0], p[1], k*p[2]


def proxy(A, B, k):
    if not math.isfinite(k) or k <= 0:
        raise ValueError("缩放不可用")
    a = unit(sub(B, A))
    q = from_y(a)
    iq = (mul(-1, q[0]), q[1])
    center = sub(A, mul(dot(a, A), a))
    t = mul(1-k, center)

    def forward(p):
        return add(t, turn(q, radial(turn(iq, p), k)))

    def inverse(p):
        outer_local = radial(turn(iq, sub(p, t)), 1/k)
        return turn(q, outer_local)

    return forward, inverse, math.dist(turn(q, Y), a)


def main():
    rng = random.Random(SEED)
    def point():
        return tuple(rng.uniform(-2, 2) for _ in range(3))

    special = [(1,0,0), (-1,0,0), Y, (0,-1,0), (0,0,1), (0,0,-1)]
    special += [(eps, y, -eps*.7) for eps in (1.e-2, 1.e-7, 1.e-11, 1.e-14)
                for y in (1, -1)]
    factors = (.01, .5, .82, .92, .99, 1., 1.15)
    peak = {}
    def check(label, error):
        if not math.isfinite(error) or error > LIMIT:
            raise AssertionError((label, error))
        peak[label] = max(error, peak.get(label, 0.))

    cases = 0
    def run(A, B, k, p):
        nonlocal cases
        axis = unit(sub(B, A))
        f, inv, err = proxy(A, B, k)
        check("axisAlignment", err)
        check("fixedEndpoints", max(math.dist(f(A), A), math.dist(f(B), B)))
        # Independent reference: closest point on the axis and radial vector.
        axial = dot(sub(p, A), axis)
        foot = add(A, mul(axial, axis))
        v = f(p)
        check("longitudinal", abs(dot(sub(v, A), axis)-axial))
        check("radius", abs(math.dist(v, foot)-k*math.dist(p, foot)))
        check("point", math.dist(v, add(foot, mul(k, sub(p, foot)))))
        check("inverse", max(math.dist(inv(v), p), math.dist(f(inv(p)), p)))
        if k == 1:
            check("identity", math.dist(v, p))
        cases += 1

    for axis in special:
        for k in factors:
            for A in [(0., 0., 0.), (.12, -.48, .137)]:
                B = add(A, mul(.43, unit(axis)))
                for p in (point(), add(A, mul(-1.7, axis)), (0., 0., 0.)):
                    run(A, B, k, p)
    fixed = cases
    for i in range(6000):
        A = point()
        B = add(A, mul(10**rng.uniform(-3, 1), unit(point())))
        run(A, B, rng.uniform(.1, 1.2) if i % 2 else factors[i % len(factors)], point())

    invalid = [(Y, Y, .92), (Y, (0, -1, 0), 0), (Y, (1,0,0), -.5)]
    for args in invalid:
        try:
            proxy(*args)
        except ValueError:
            continue
        raise AssertionError("未拒绝退化输入")
    result = dict(scope="纯数学双精度合成测试，未运行 Unity、模组或实际蒙皮",
                  seed=SEED, randomCases=cases-fixed, specialCases=fixed,
                  validCases=cases, rejectedDegenerate=len(invalid),
                  absoluteTolerance=LIMIT, maxAbsoluteError=peak,
                  summary="通过。骨轴不变，横向半径按系数缩放，正反变换可逆。")
    text = json.dumps(result, ensure_ascii=False, indent=2)
    report_path('Radial.json').write_text(text+"\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
