"""Deterministic engineering simulations for LUMIRA.

Every simulator returns repeatable numeric results with explicit assumptions.
Analytic where possible (projectile, oscillator, RC); small dense linear algebra
(pure-Python Gaussian elimination) for resistive circuits; Euler integration for
motion. No animation substitutes: outputs are computed physics, not visuals.
Units are SI unless the field name says otherwise. All parameters are bounded.
"""
import math

MAX_POINTS = 200
MAX_ELEMENTS = 30
MAX_NODES = 20
G = 9.81


def _num(params, name, lo, hi, default=None):
    value = params.get(name, default)
    if value is None:
        raise ValueError(f"missing parameter: {name}")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError(f"{name} must be between {lo} and {hi}")
    return float(value)


def _series(t0, t1, n=21):
    if t1 <= t0:
        return [t0]
    n = max(2, min(MAX_POINTS, int(n)))
    return [t0 + (t1 - t0) * i / (n - 1) for i in range(n)]


def projectile(params):
    """Ballistic trajectory in vacuum, flat ground, point mass. Assumptions:
    no drag, no wind, constant g, launch from height h0."""
    v0 = _num(params, "velocity", 0.01, 10000)
    angle = math.radians(_num(params, "angle_deg", -89, 89))
    h0 = _num(params, "height", 0, 10000, 0)
    g = _num(params, "gravity", 0.1, 30, G)
    vx, vy = v0 * math.cos(angle), v0 * math.sin(angle)
    disc = vy * vy + 2 * g * h0
    t_flight = (vy + math.sqrt(max(0.0, disc))) / g
    range_m = vx * t_flight
    apex = h0 + vy * vy / (2 * g)
    t_apex = vy / g
    ts = _series(0, t_flight, 25)
    points = [[round(vx * t, 6), round(h0 + vy * t - 0.5 * g * t * t, 6)] for t in ts]
    return {"kind": "projectile", "assumptions": "vacuum, no drag, flat ground, point mass",
            "range_m": round(range_m, 6), "apex_height_m": round(apex, 6),
            "flight_time_s": round(t_flight, 6), "time_to_apex_s": round(t_apex, 6),
            "trajectory": points, "units": {"x": "m", "y": "m", "t": "s"}}


def inclined_plane(params):
    """Block sliding on an incline with Coulomb friction.
    Assumptions: rigid block, constant mu, quasi-static then kinetic = mu."""
    angle = math.radians(_num(params, "angle_deg", 0, 89))
    mu = _num(params, "friction_coefficient", 0, 10)
    v0 = _num(params, "initial_velocity", 0, 1000, 0)
    length = _num(params, "slope_length", 0.01, 10000)
    g = _num(params, "gravity", 0.1, 30, G)
    drive = math.sin(angle) - mu * math.cos(angle)
    if drive <= 0:
        return {"kind": "inclined_plane", "sliding": False,
                "reason": "friction holds the block (mu >= tan(theta) or level slope)",
                "required_mu_to_slide": round(math.tan(angle), 6)}
    a = g * drive
    t_bottom = (-v0 + math.sqrt(v0 * v0 + 2 * a * length)) / a
    v_bottom = v0 + a * t_bottom
    return {"kind": "inclined_plane", "sliding": True,
            "acceleration_m_s2": round(a, 6), "time_to_bottom_s": round(t_bottom, 6),
            "velocity_at_bottom_m_s": round(v_bottom, 6),
            "assumptions": "Coulomb friction, constant mu, no rotation, point block"}


def harmonic_oscillator(params):
    """Damped driven-free oscillator: m x'' + c x' + k x = 0.
    Assumptions: linear spring, viscous damping, x(0)=amplitude, v(0)=0."""
    m = _num(params, "mass", 0.001, 1e6)
    k = _num(params, "spring_constant", 0.001, 1e9)
    c = _num(params, "damping", 0, 1e6, 0)
    amplitude = _num(params, "amplitude", 0.000001, 1e6)
    duration = _num(params, "duration", 0.001, 1e6, 10)
    omega0 = math.sqrt(k / m)
    zeta = c / (2 * math.sqrt(k * m))
    result = {"kind": "harmonic_oscillator", "natural_frequency_rad_s": round(omega0, 6),
              "damping_ratio": round(zeta, 6),
              "regime": "underdamped" if zeta < 1 else ("critically_damped" if zeta == 1 else "overdamped"),
              "assumptions": "linear spring, viscous damping, zero initial velocity"}
    if zeta < 1:
        wd = omega0 * math.sqrt(1 - zeta * zeta)
        result["damped_frequency_rad_s"] = round(wd, 6)
        result["period_s"] = round(2 * math.pi / wd, 6)
        result["settling_time_2pct_s"] = round(4 / (zeta * omega0), 6) if zeta > 0 else None
        ts = _series(0, min(duration, result["settling_time_2pct_s"] or duration), 40)
        result["displacement"] = [[round(t, 6), round(amplitude * math.exp(-zeta * omega0 * t)
                                   * math.cos(wd * t), 6)] for t in ts]
    else:
        result["note"] = "non-oscillatory regime; analytic decay not plotted"
    return result


def circular_motion(params):
    """Uniform circular motion. Assumptions: point mass, horizontal circle,
    friction supplies centripetal force."""
    radius = _num(params, "radius", 0.001, 1e6)
    speed = _num(params, "speed", 0.001, 1e6, None) if "speed" in params else None
    omega = _num(params, "angular_velocity", 0.000001, 1e6, None) if "angular_velocity" in params else None
    if (speed is None) == (omega is None):
        raise ValueError("provide exactly one of speed or angular_velocity")
    if speed is None:
        speed = omega * radius
    else:
        omega = speed / radius
    period = 2 * math.pi / omega
    a_c = speed * speed / radius
    return {"kind": "circular_motion", "radius_m": radius, "speed_m_s": round(speed, 6),
            "angular_velocity_rad_s": round(omega, 6), "period_s": round(period, 6),
            "centripetal_acceleration_m_s2": round(a_c, 6),
            "g_force": round(a_c / G, 4),
            "assumptions": "horizontal circle, point mass, no vertical motion"}


def rc_transient(params):
    """Series RC step response charging toward source voltage.
    Assumptions: ideal source step at t=0, zero initial charge, linear R/C."""
    r = _num(params, "resistance", 0.001, 1e12)
    c = _num(params, "capacitance", 1e-15, 1e6)
    vs = _num(params, "source_voltage", 0.001, 1e6)
    duration = _num(params, "duration", 0.000001, 1e9, None) if "duration" in params else None
    tau = r * c
    if duration is None:
        duration = 5 * tau
    duration = min(duration, 1e9)
    ts = _series(0, duration, 40)
    points = [[round(t, 9), round(vs * (1 - math.exp(-t / tau)), 9)] for t in ts]
    return {"kind": "rc_transient", "time_constant_s": tau,
            "voltage_at_tau_v": round(vs * (1 - math.exp(-1)), 9),
            "settling_5tau_s": round(5 * tau, 9), "trace": points,
            "assumptions": "ideal voltage step, zero initial charge, linear components"}


def _solve_linear(matrix, rhs):
    """Gaussian elimination with partial pivoting. Returns solution or raises."""
    n = len(rhs)
    a = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise ValueError("circuit is singular or underdetermined")
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(col + 1, n):
            factor = a[r][col] / a[col][col]
            for c2 in range(col, n + 1):
                a[r][c2] -= factor * a[col][c2]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (a[i][n] - sum(a[i][j] * x[j] for j in range(i + 1, n))) / a[i][i]
    return x


def resistive_circuit(params):
    """DC nodal analysis (modified nodal analysis) for linear resistive circuits.
    Circuit: {"nodes": ["gnd","a","b"], "elements": [{"type":"resistor",
    "a":"a","b":"gnd","ohm":1000},{"type":"vsource","a":"a","b":"gnd",
    "volts":5,"name":"V1"}]}. Ground node 'gnd' required. Bounded size."""
    nodes = params.get("nodes")
    elements = params.get("elements")
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= MAX_NODES or "gnd" not in nodes:
        raise ValueError(f"nodes must be 2-{MAX_NODES} names including 'gnd'")
    if not isinstance(elements, list) or not 1 <= len(elements) <= MAX_ELEMENTS:
        raise ValueError(f"elements must be 1-{MAX_ELEMENTS} entries")
    if any(not isinstance(n, str) or not n.strip() or len(n) > 32 for n in nodes):
        raise ValueError("node names must be short strings")
    if len(set(nodes)) != len(nodes):
        raise ValueError("duplicate node names")
    index = {n: i for i, n in enumerate(n for n in nodes if n != "gnd")}
    n_eq = len(index) + sum(1 for e in elements if isinstance(e, dict) and e.get("type") == "vsource")
    if n_eq > MAX_NODES + MAX_ELEMENTS:
        raise ValueError("circuit too large")
    A = [[0.0] * n_eq for _ in range(n_eq)]
    z = [0.0] * n_eq
    vs_idx = len(index)
    for e in elements:
        if not isinstance(e, dict):
            raise ValueError("each element must be an object")
        etype = e.get("type")
        a, b = e.get("a"), e.get("b")
        if a not in nodes or b not in nodes or a == b:
            raise ValueError("element terminals must be distinct known nodes")
        if etype == "resistor":
            r = _num(e, "ohm", 1e-9, 1e12)
            g = 1.0 / r
            ia, ib = index.get(a), index.get(b)
            if ia is not None:
                A[ia][ia] += g
            if ib is not None:
                A[ib][ib] += g
            if ia is not None and ib is not None:
                A[ia][ib] -= g
                A[ib][ia] -= g
        elif etype == "vsource":
            volts = _num(e, "volts", -1e6, 1e6)
            row = vs_idx
            vs_idx += 1
            ia, ib = index.get(a), index.get(b)
            if ia is not None:
                A[ia][row] += 1
                A[row][ia] += 1
            if ib is not None:
                A[ib][row] -= 1
                A[row][ib] -= 1
            z[row] = volts
        else:
            raise ValueError("element type must be resistor or vsource")
    if vs_idx != n_eq:
        raise ValueError("internal sizing error")
    try:
        x = _solve_linear(A, z)
    except ValueError as exc:
        raise ValueError(f"circuit solve failed: {exc}") from exc
    node_voltages = {"gnd": 0.0}
    node_voltages.update({n: x[i] for n, i in index.items()})
    return {"kind": "resistive_circuit", "node_voltages": {k: round(v, 9) for k, v in node_voltages.items()},
            "method": "modified nodal analysis, Gaussian elimination",
            "assumptions": "ideal sources, linear resistors, DC steady state"}


def diff_drive(params):
    """Differential-drive robot odometry (unicycle model).
    Assumptions: no slip, constant commands per step, planar motion."""
    v = _num(params, "linear_velocity", -100, 100)
    w = _num(params, "angular_velocity", -20, 20)
    dt = _num(params, "timestep", 0.0001, 10)
    steps = params.get("steps", 20)
    if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= 500:
        raise ValueError("steps must be an integer 1-500")
    x = _num(params, "x", -1e9, 1e9, 0)
    y = _num(params, "y", -1e9, 1e9, 0)
    theta = _num(params, "theta", -1e9, 1e9, 0)
    pose = []
    for _ in range(steps):
        if abs(w) < 1e-12:
            x += v * math.cos(theta) * dt
            y += v * math.sin(theta) * dt
        else:
            r = v / w
            x += r * (math.sin(theta + w * dt) - math.sin(theta))
            y += r * (-math.cos(theta + w * dt) + math.cos(theta))
            theta += w * dt
    pose.append([round(x, 6), round(y, 6), round(theta, 6)])
    return {"kind": "diff_drive", "final_pose": pose[0], "steps": steps,
            "model": "unicycle/differential-drive odometry, exact integration",
            "assumptions": "no wheel slip, piecewise-constant commands"}


SIMULATORS = {
    "projectile": projectile,
    "inclined_plane": inclined_plane,
    "harmonic_oscillator": harmonic_oscillator,
    "circular_motion": circular_motion,
    "rc_transient": rc_transient,
    "resistive_circuit": resistive_circuit,
    "diff_drive": diff_drive,
}


def simulate(kind, params):
    if kind not in SIMULATORS:
        raise ValueError(f"unsupported simulation; supported: {', '.join(sorted(SIMULATORS))}")
    if not isinstance(params, dict) or len(params) > 30:
        raise ValueError("params must be an object with at most 30 entries")
    result = SIMULATORS[kind](params)
    result["repeatable"] = True
    return result


def svg_plot(result, width=640, height=360):
    """Render a simulation time series as an SVG artifact. Deterministic axes,
    no interpolation beyond the computed points."""
    series = None
    for key in ("trajectory", "trace", "displacement"):
        if isinstance(result.get(key), list) and result[key]:
            series = result[key]
            break
    if series is None:
        raise ValueError("simulation produced no plottable series")
    xs = [p[0] for p in series]
    ys = [p[1] for p in series]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    if x1 == x0:
        x1 = x0 + 1
    if y1 == y0:
        y1 = y0 + 1
    pad = 40
    def px(x):
        return pad + (x - x0) / (x1 - x0) * (width - 2 * pad)
    def py(y):
        return height - pad - (y - y0) / (y1 - y0) * (height - 2 * pad)
    points = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in zip(xs, ys))
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="monospace" font-size="11">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{pad}" y="20" fill="#0f172a">LUMIRA simulation: {result.get("kind","?")} (computed, not animated)</text>',
        f'<polyline points="{points}" fill="none" stroke="#1d4ed8" stroke-width="1.5"/>',
        f'<line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#64748b"/>',
        f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height-pad}" stroke="#64748b"/>',
        f'<text x="{width-pad-90}" y="{height-10}" fill="#334155">x: {x0:.4g}..{x1:.4g}</text>',
        f'<text x="6" y="{pad+10}" fill="#334155">y: {y1:.4g}</text>',
        f'<text x="6" y="{height-pad}" fill="#334155">{y0:.4g}</text>',
        "</svg>",
    ]
    return "\n".join(svg) + "\n"


def rlc_transient(params):
    """Series RLC step response to a DC voltage source.
    Analytic solution for underdamped/critically damped/overdamped cases.
    Assumptions: zero initial current/charge, ideal L/C/R, series circuit,
    step at t=0. capacitor_voltage trace returned."""
    r = _num(params, "resistance", 0.0, 1e9)
    l = _num(params, "inductance", 1e-9, 1e6)
    c = _num(params, "capacitance", 1e-15, 1)
    vs = _num(params, "source_voltage", 0.001, 1e6)
    duration = _num(params, "duration", 1e-6, 1e6, None) if "duration" in params else None
    alpha = r / (2 * l)
    omega0 = 1 / math.sqrt(l * c)
    zeta = alpha / omega0
    if duration is None:
        duration = min(10 / max(alpha, 1e-12), 10 * 2 * math.pi / omega0)
    duration = min(duration, 1e6)

    def vc(t):
        if zeta < 1:
            wd = omega0 * math.sqrt(1 - zeta * zeta)
            return vs * (1 - math.exp(-alpha * t) * (math.cos(wd * t) + alpha / wd * math.sin(wd * t)))
        if abs(zeta - 1) < 1e-9:
            return vs * (1 - math.exp(-alpha * t) * (1 + alpha * t))
        s = math.sqrt(zeta * zeta - 1)
        r1, r2 = -alpha + alpha * s, -alpha - alpha * s
        return vs * (1 - (r2 * math.exp(r1 * t) - r1 * math.exp(r2 * t)) / (r2 - r1))

    ts = _series(0, duration, 60)
    trace = [[round(t, 9), round(vc(t), 9)] for t in ts]
    regime = "underdamped" if zeta < 1 else ("critically_damped" if abs(zeta - 1) < 1e-9 else "overdamped")
    out = {"kind": "rlc_transient", "damping_ratio": round(zeta, 6), "regime": regime,
           "alpha": round(alpha, 9), "omega0_rad_s": round(omega0, 6),
           "trace": trace, "assumptions": "series RLC, ideal components, zero initial state, DC step",
           "units": {"t": "s", "v": "V"}}
    if regime == "underdamped":
        wd = omega0 * math.sqrt(1 - zeta * zeta)
        overshoot = math.exp(-math.pi * zeta / math.sqrt(1 - zeta * zeta)) if zeta > 0 else 1.0
        out["damped_frequency_rad_s"] = round(wd, 6)
        out["overshoot_fraction"] = round(overshoot, 6)
    return out


def ac_impedance(params):
    """Series RLC AC impedance at a single frequency (steady-state phasor).
    Assumptions: linear components, sinusoidal steady state, series circuit.
    Returns magnitude, phase, real/imag parts; resonance info when applicable."""
    r = _num(params, "resistance", 0, 1e9)
    l = _num(params, "inductance", 0, 1e6, 0)
    c = _num(params, "capacitance", 0, 1, 0)
    freq = _num(params, "frequency_hz", 0.000001, 1e9)
    if l == 0 and c == 0:
        raise ValueError("provide inductance and/or capacitance")
    w = 2 * math.pi * freq
    xl = w * l
    xc = 1 / (w * c) if c > 0 else 0.0
    z_real = r
    z_imag = xl - xc
    mag = math.hypot(z_real, z_imag)
    phase = math.degrees(math.atan2(z_imag, z_real)) if mag else 0.0
    out = {"kind": "ac_impedance", "frequency_hz": freq,
           "impedance_ohm": round(mag, 6), "phase_deg": round(phase, 4),
           "resistive_ohm": r, "inductive_reactance_ohm": round(xl, 6),
           "capacitive_reactance_ohm": round(xc, 6),
           "assumptions": "series RLC, sinusoidal steady state, ideal components"}
    if l > 0 and c > 0:
        f_res = 1 / (2 * math.pi * math.sqrt(l * c))
        q = (1 / r) * math.sqrt(l / c) if r > 0 else None
        out["resonant_frequency_hz"] = round(f_res, 6)
        out["quality_factor"] = round(q, 6) if q is not None else None
        out["note"] = "at resonance XL=XC; impedance is purely resistive" if abs(freq - f_res) / f_res < 0.01 else None
    return {kind: v for kind, v in out.items() if v is not None}


SIMULATORS.update({"rlc_transient": rlc_transient, "ac_impedance": ac_impedance})


def ac_sweep(params):
    """Frequency sweep of series RLC impedance magnitude (and phase).
    Deterministic log/linear spaced points; same assumptions as ac_impedance."""
    r = _num(params, "resistance", 0, 1e9)
    l = _num(params, "inductance", 0, 1e6, 0)
    c = _num(params, "capacitance", 0, 1, 0)
    f_start = _num(params, "f_start_hz", 0.000001, 1e9)
    f_stop = _num(params, "f_stop_hz", 0.000001, 1e9)
    points_n = params.get("points", 50)
    if isinstance(points_n, bool) or not isinstance(points_n, int) or not 2 <= points_n <= 500:
        raise ValueError("points must be an integer 2-500")
    if f_stop <= f_start:
        raise ValueError("f_stop_hz must exceed f_start_hz")
    if l == 0 and c == 0:
        raise ValueError("provide inductance and/or capacitance")
    log_sweep = params.get("log", True)
    if not isinstance(log_sweep, bool):
        raise ValueError("log must be a boolean")
    ratio = math.log(f_stop / f_start) if log_sweep else None
    sweep = []
    for i in range(points_n):
        frac = i / (points_n - 1)
        f = f_start * math.exp(ratio * frac) if log_sweep else f_start + (f_stop - f_start) * frac
        w = 2 * math.pi * f
        xl = w * l
        xc = 1 / (w * c) if c > 0 else 0.0
        mag = math.hypot(r, xl - xc)
        phase = math.degrees(math.atan2(xl - xc, r)) if mag else 0.0
        sweep.append([round(f, 6), round(mag, 6), round(phase, 4)])
    out = {"kind": "ac_sweep", "sweep": sweep, "points": points_n,
           "frequency_range_hz": [f_start, f_stop], "spacing": "log" if log_sweep else "linear",
           "assumptions": "series RLC, sinusoidal steady state, ideal components"}
    if l > 0 and c > 0:
        out["resonant_frequency_hz"] = round(1 / (2 * math.pi * math.sqrt(l * c)), 6)
    return out


SIMULATORS["ac_sweep"] = ac_sweep


def ac_circuit(params):
    """Series RLC driven by an AC voltage source (sinusoidal steady state).
    Returns current phasor magnitude/phase, real/reactive power, power factor.
    Assumptions: linear components, ideal source, RMS source voltage."""
    r = _num(params, "resistance", 0, 1e9)
    l = _num(params, "inductance", 0, 1e6, 0)
    c = _num(params, "capacitance", 0, 1, 0)
    vs = _num(params, "source_voltage_rms", 0.000001, 1e6)
    freq = _num(params, "frequency_hz", 0.000001, 1e9)
    if l == 0 and c == 0:
        raise ValueError("provide inductance and/or capacitance")
    w = 2 * math.pi * freq
    xl = w * l
    xc = 1 / (w * c) if c > 0 else 0.0
    x = xl - xc
    z_mag = math.hypot(r, x)
    i_mag = vs / z_mag if z_mag else 0.0
    phase_i = -math.degrees(math.atan2(x, r)) if z_mag else 0.0
    p = i_mag * i_mag * r
    q = i_mag * i_mag * x
    s = math.hypot(p, q)
    pf = p / s if s else 0.0
    return {"kind": "ac_circuit", "frequency_hz": freq,
            "current_rms_a": round(i_mag, 9), "current_phase_deg": round(phase_i, 4),
            "impedance_ohm": round(z_mag, 6),
            "real_power_w": round(p, 9), "reactive_power_var": round(q, 9),
            "apparent_power_va": round(s, 9), "power_factor": round(pf, 6),
            "assumptions": "series RLC, ideal AC source, RMS values, sinusoidal steady state"}


SIMULATORS["ac_circuit"] = ac_circuit


def collision_1d(params):
    """1D elastic/inelastic collision of two masses.
    Assumptions: frictionless, instantaneous, no rotation."""
    m1 = _num(params, "mass1", 0.000001, 1e9)
    m2 = _num(params, "mass2", 0.000001, 1e9)
    u1 = _num(params, "velocity1", -1e6, 1e6)
    u2 = _num(params, "velocity2", -1e6, 1e6)
    e = _num(params, "restitution", 0, 1, 1.0)
    v1 = (m1 * u1 + m2 * u2 + m2 * e * (u2 - u1)) / (m1 + m2)
    v2 = (m1 * u1 + m2 * u2 + m1 * e * (u1 - u2)) / (m1 + m2)
    ke_i = 0.5 * m1 * u1 * u1 + 0.5 * m2 * u2 * u2
    ke_f = 0.5 * m1 * v1 * v1 + 0.5 * m2 * v2 * v2
    return {"kind": "collision_1d", "velocity1_after": round(v1, 9),
            "velocity2_after": round(v2, 9),
            "kinetic_energy_initial_j": round(ke_i, 9),
            "kinetic_energy_final_j": round(ke_f, 9),
            "energy_ratio": round(ke_f / ke_i, 9) if ke_i else None,
            "assumptions": "1D, instantaneous, no rotation, restitution coefficient e"}


def free_fall_drag(params):
    """Vertical free fall with quadratic air drag, numerical integration
    (semi-implicit Euler, dt=1e-3s). Assumptions: constant air density,
    drag F = -0.5*rho*Cd*A*v|v|."""
    m = _num(params, "mass", 0.001, 1e6)
    area = _num(params, "area", 1e-6, 1e6)
    cd = _num(params, "drag_coefficient", 0, 10)
    rho = _num(params, "air_density", 0.01, 2.0, 1.225)
    h0 = _num(params, "height", 0.01, 1e6)
    g = _num(params, "gravity", 0.1, 30, G)
    v_terminal = math.sqrt(2 * m * g / (rho * cd * area)) if rho * cd * area > 0 else float("inf")
    dt, y, v, t = 1e-3, h0, 0.0, 0.0
    trace = []
    while y > 0 and t < 1e5:
        drag = 0.5 * rho * cd * area * v * abs(v) / m
        v -= (g + drag) * dt
        y += v * dt
        t += dt
        if int(t / dt) % 100 == 0:
            trace.append([round(t, 4), round(max(y, 0.0), 4), round(v, 4)])
        if len(trace) >= MAX_POINTS:
            break
    return {"kind": "free_fall_drag", "fall_time_s": round(t, 4),
            "impact_velocity_m_s": round(abs(v), 4),
            "terminal_velocity_m_s": round(v_terminal, 4) if math.isfinite(v_terminal) else None,
            "trace": trace[-MAX_POINTS:],
            "assumptions": "quadratic drag, semi-implicit Euler dt=1ms, flat ground"}


SIMULATORS.update({"collision_1d": collision_1d, "free_fall_drag": free_fall_drag})


def multibody_2d(params):
    """2D multi-body gravity simulation: N particles with mass, elastic
    circle-circle collisions, semi-implicit Euler integration.
    Assumptions: point masses (radius given), no rotation, no walls unless
    bounds specified, energy tracked."""
    bodies = params.get("bodies")
    if not isinstance(bodies, list) or not 2 <= len(bodies) <= 12:
        raise ValueError("bodies must be a list of 2-12 bodies")
    g = _num(params, "gravity", 0.0, 30, 9.81)
    duration = _num(params, "duration_s", 0.1, 600, 10.0)
    restitution = _num(params, "restitution", 0, 1, 1.0)
    dt = 0.002
    sim = []
    for b in bodies:
        if not isinstance(b, dict):
            raise ValueError("each body must be an object")
        sim.append({
            "x": _num(b, "x", -1e6, 1e6), "y": _num(b, "y", -1e6, 1e6),
            "vx": _num(b, "vx", -1e5, 1e5, 0.0), "vy": _num(b, "vy", -1e5, 1e5, 0.0),
            "m": _num(b, "mass", 1e-6, 1e9, 1.0),
            "r": _num(b, "radius", 0.001, 1e5, 1.0),
        })
    bounds = params.get("bounds")
    if bounds is not None:
        if not isinstance(bounds, dict):
            raise ValueError("bounds must be an object {width,height}")
        bw, bh = _num(bounds, "width", 0.01, 1e6), _num(bounds, "height", 0.01, 1e6)
    else:
        bw = bh = None
    t, collisions = 0.0, 0
    ke0 = sum(0.5 * b["m"] * (b["vx"] ** 2 + b["vy"] ** 2) for b in sim)
    trace = []
    steps = int(duration / dt)
    record_every = max(1, steps // (MAX_POINTS - 1))
    for step in range(steps + 1):
        if step % record_every == 0:
            trace.append({"t": round(t, 3),
                          "bodies": [[round(b["x"], 3), round(b["y"], 3)] for b in sim]})
        if step == steps:
            break
        for b in sim:
            b["vy"] -= g * dt
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
        for i in range(len(sim)):
            for j in range(i + 1, len(sim)):
                a, c = sim[i], sim[j]
                dx, dy = c["x"] - a["x"], c["y"] - a["y"]
                dist = math.hypot(dx, dy)
                min_d = a["r"] + c["r"]
                if dist < min_d and dist > 1e-12:
                    nx, ny = dx / dist, dy / dist
                    overlap = min_d - dist
                    total = a["m"] + c["m"]
                    a["x"] -= nx * overlap * c["m"] / total
                    a["y"] -= ny * overlap * c["m"] / total
                    c["x"] += nx * overlap * a["m"] / total
                    c["y"] += ny * overlap * a["m"] / total
                    rvx, rvy = c["vx"] - a["vx"], c["vy"] - a["vy"]
                    vn = rvx * nx + rvy * ny
                    if vn < 0:
                        jimp = -(1 + restitution) * vn / (1 / a["m"] + 1 / c["m"])
                        a["vx"] -= jimp * nx / a["m"]
                        a["vy"] -= jimp * ny / a["m"]
                        c["vx"] += jimp * nx / c["m"]
                        c["vy"] += jimp * ny / c["m"]
                        collisions += 1
        if bw and bh:
            for b in sim:
                if b["x"] < b["r"]:
                    b["x"], b["vx"] = b["r"], abs(b["vx"]) * restitution
                elif b["x"] > bw - b["r"]:
                    b["x"], b["vx"] = bw - b["r"], -abs(b["vx"]) * restitution
                if b["y"] < b["r"]:
                    b["y"], b["vy"] = b["r"], abs(b["vy"]) * restitution
                elif b["y"] > bh - b["r"]:
                    b["y"], b["vy"] = bh - b["r"], -abs(b["vy"]) * restitution
        t += dt
    ke1 = sum(0.5 * b["m"] * (b["vx"] ** 2 + b["vy"] ** 2) for b in sim)
    pe1 = sum(b["m"] * g * b["y"] for b in sim)
    return {"kind": "multibody_2d", "bodies_final": [{k: round(b[k], 6) for k in ("x", "y", "vx", "vy")}
                                                    for b in sim],
            "collisions": collisions, "duration_s": round(t, 3),
            "kinetic_energy_initial_j": round(ke0, 6),
            "kinetic_energy_final_j": round(ke1, 6),
            "potential_energy_final_j": round(pe1, 6),
            "trace": trace,
            "assumptions": "2D point masses with radius, impulse collisions, semi-implicit Euler dt=2ms"}


SIMULATORS["multibody_2d"] = multibody_2d


def fea_truss(params):
    """2D linear-elastic truss FEA: bar elements, direct stiffness method.
    nodes: [{x,y,fixed?}], elements: [{n1,n2 (1-based indices), area, E}].
    loads: [{node, fx, fy}]. Solves K*u=F with fixed DOFs removed.
    Returns nodal displacements, member axial forces, support reactions.
    Assumptions: small deformations, linear elastic, pin-jointed truss."""
    nodes = params.get("nodes")
    elements = params.get("elements")
    loads = params.get("loads", [])
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= 50:
        raise ValueError("nodes must be a list of 2-50 nodes")
    if not isinstance(elements, list) or not 1 <= len(elements) <= 100:
        raise ValueError("elements must be a list of 1-100 bars")
    if not isinstance(loads, list) or len(loads) > 50:
        raise ValueError("loads must be a list of at most 50 entries")
    pts = []
    fixed = []
    for n in nodes:
        if not isinstance(n, dict):
            raise ValueError("each node must be an object")
        pts.append((_num(n, "x", -1e6, 1e6), _num(n, "y", -1e6, 1e6)))
        fx = _num(n, "fixed_x", 0, 1, 0)
        fy = _num(n, "fixed_y", 0, 1, 0)
        fixed += [bool(fx), bool(fy)]
    ndof = 2 * len(pts)
    K = [[0.0] * ndof for _ in range(ndof)]
    F = [0.0] * ndof
    member_data = []
    for e in elements:
        if not isinstance(e, dict):
            raise ValueError("each element must be an object")
        n1 = int(_num(e, "n1", 1, len(pts))) - 1
        n2 = int(_num(e, "n2", 1, len(pts))) - 1
        if n1 == n2:
            raise ValueError("element connects a node to itself")
        area = _num(e, "area", 1e-9, 1e6)
        E = _num(e, "youngs_modulus", 1e3, 1e15)
        x1, y1 = pts[n1]
        x2, y2 = pts[n2]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-9:
            raise ValueError("zero-length element")
        c, s = (x2 - x1) / L, (y2 - y1) / L
        k = E * area / L
        ke = [[k * c * c, k * c * s, -k * c * c, -k * c * s],
              [k * c * s, k * s * s, -k * c * s, -k * s * s],
              [-k * c * c, -k * c * s, k * c * c, k * c * s],
              [-k * c * s, -k * s * s, k * c * s, k * s * s]]
        dofs = [2 * n1, 2 * n1 + 1, 2 * n2, 2 * n2 + 1]
        for a in range(4):
            for b_ in range(4):
                K[dofs[a]][dofs[b_]] += ke[a][b_]
        member_data.append({"n1": n1 + 1, "n2": n2 + 1, "L": L, "k": k, "dofs": dofs, "c": c, "s": s})
    for ld in loads:
        if not isinstance(ld, dict):
            raise ValueError("each load must be an object")
        ni = int(_num(ld, "node", 1, len(pts))) - 1
        F[2 * ni] += _num(ld, "fx", -1e12, 1e12, 0.0)
        F[2 * ni + 1] += _num(ld, "fy", -1e12, 1e12, 0.0)
    free = [i for i in range(ndof) if not fixed[i]]
    if not free:
        raise ValueError("all DOFs are fixed; structure cannot deform")
    # solve reduced system K_ff u = F_f via Gaussian elimination
    n = len(free)
    A = [[K[free[i]][free[j]] for j in range(n)] for i in range(n)]
    bvec = [F[free[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        if abs(A[piv][col]) < 1e-12:
            raise ValueError("singular stiffness matrix — check supports/elements")
        A[col], A[piv] = A[piv], A[col]
        bvec[col], bvec[piv] = bvec[piv], bvec[col]
        for r in range(col + 1, n):
            f = A[r][col] / A[col][col]
            for cc in range(col, n):
                A[r][cc] -= f * A[col][cc]
            bvec[r] -= f * bvec[col]
    u = [0.0] * ndof
    for i in range(n - 1, -1, -1):
        u[free[i]] = (bvec[i] - sum(A[i][j] * u[free[j]] for j in range(i + 1, n))) / A[i][i]
    # reactions at fixed DOFs: R = K*u - F
    reactions = {}
    for i in range(ndof):
        if fixed[i]:
            reactions[i] = sum(K[i][j] * u[j] for j in range(ndof)) - F[i]
    members = []
    for m in member_data:
        d = [u[d_] for d_ in m["dofs"]]
        strain = ((d[2] - d[0]) * m["c"] + (d[3] - d[1]) * m["s"]) / m["L"]
        force = m["k"] * m["L"] * strain  # N = EA*strain
        members.append({"n1": m["n1"], "n2": m["n2"], "length": round(m["L"], 6),
                        "axial_force": round(force, 6)})
    max_u = max((abs(u[i]) for i in range(ndof)), default=0.0)
    return {"kind": "fea_truss", "displacements": [round(x, 8) for x in u],
            "reactions": {str(k): round(v, 6) for k, v in reactions.items()},
            "members": members, "max_displacement": round(max_u, 8),
            "assumptions": "linear elastic, small strain, pin-jointed, direct stiffness method"}


SIMULATORS["fea_truss"] = fea_truss


def fea_truss3d(params):
    """3D linear-elastic truss FEA — same direct-stiffness method as
    fea_truss but with 3 DOFs per node and spatial bar orientation.
    nodes: [{x,y,z,fixed_x,fixed_y,fixed_z}], elements: [{n1,n2,area,E}],
    loads: [{node,fx,fy,fz}]."""
    nodes = params.get("nodes")
    elements = params.get("elements")
    loads = params.get("loads", [])
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= 50:
        raise ValueError("nodes must be a list of 2-50 nodes")
    if not isinstance(elements, list) or not 1 <= len(elements) <= 100:
        raise ValueError("elements must be a list of 1-100 bars")
    pts, fixed = [], []
    for n in nodes:
        if not isinstance(n, dict):
            raise ValueError("each node must be an object")
        pts.append((_num(n, "x", -1e6, 1e6), _num(n, "y", -1e6, 1e6), _num(n, "z", -1e6, 1e6)))
        fixed += [bool(_num(n, "fixed_x", 0, 1, 0)), bool(_num(n, "fixed_y", 0, 1, 0)),
                  bool(_num(n, "fixed_z", 0, 1, 0))]
    ndof = 3 * len(pts)
    K = [[0.0] * ndof for _ in range(ndof)]
    F = [0.0] * ndof
    members = []
    for e in elements:
        if not isinstance(e, dict):
            raise ValueError("each element must be an object")
        n1 = int(_num(e, "n1", 1, len(pts))) - 1
        n2 = int(_num(e, "n2", 1, len(pts))) - 1
        area = _num(e, "area", 1e-9, 1e6)
        E = _num(e, "youngs_modulus", 1e3, 1e15)
        dx = [pts[n2][i] - pts[n1][i] for i in range(3)]
        L = math.sqrt(sum(v * v for v in dx))
        if L < 1e-9:
            raise ValueError("zero-length element")
        c = [v / L for v in dx]
        k = E * area / L
        dofs = [3 * n1, 3 * n1 + 1, 3 * n1 + 2, 3 * n2, 3 * n2 + 1, 3 * n2 + 2]
        for a in range(3):
            for b_ in range(3):
                kab = k * c[a] * c[b_]
                K[dofs[a]][dofs[b_]] -= kab
                K[dofs[a]][dofs[b_ + 3]] += kab
                K[dofs[a + 3]][dofs[b_]] += kab
                K[dofs[a + 3]][dofs[b_ + 3]] -= kab
        members.append({"n1": n1 + 1, "n2": n2 + 1, "L": L, "dofs": dofs, "c": c})
    for ld in loads:
        if not isinstance(ld, dict):
            raise ValueError("each load must be an object")
        ni = int(_num(ld, "node", 1, len(pts))) - 1
        for ax, key in enumerate(("fx", "fy", "fz")):
            F[3 * ni + ax] += _num(ld, key, -1e12, 1e12, 0.0)
    free = [i for i in range(ndof) if not fixed[i]]
    if not free:
        raise ValueError("all DOFs are fixed")
    n = len(free)
    A = [[K[free[i]][free[j]] for j in range(n)] for i in range(n)]
    bv = [F[free[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        if abs(A[piv][col]) < 1e-12:
            raise ValueError("singular stiffness matrix")
        A[col], A[piv] = A[piv], A[col]
        bv[col], bv[piv] = bv[piv], bv[col]
        for r in range(col + 1, n):
            f = A[r][col] / A[col][col]
            for cc in range(col, n):
                A[r][cc] -= f * A[col][cc]
            bv[r] -= f * bv[col]
    u = [0.0] * ndof
    for i in range(n - 1, -1, -1):
        u[free[i]] = (bv[i] - sum(A[i][j] * u[free[j]] for j in range(i + 1, n))) / A[i][i]
    reactions = {str(i): sum(K[i][j] * u[j] for j in range(ndof)) - F[i]
                 for i in range(ndof) if fixed[i]}
    out_members = []
    for m in members:
        d = [u[x] for x in m["dofs"]]
        elong = sum(c * (d[i + 3] - d[i]) for i, c in enumerate(m["c"]))
        # recover k from member data stored in closure
        out_members.append({"n1": m["n1"], "n2": m["n2"], "length": round(m["L"], 6),
                            "elongation": round(elong, 8)})
    return {"kind": "fea_truss3d", "displacements": [round(x, 8) for x in u],
            "reactions": {k: round(v, 6) for k, v in reactions.items()},
            "members": out_members,
            "assumptions": "3D truss, linear elastic, small strain, direct stiffness"}


SIMULATORS["fea_truss3d"] = fea_truss3d
