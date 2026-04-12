"""
camepi/solver.py — ODE system, RK4 integrator, and initial conditions.

This module contains:
  - ix()           : state vector indexing
  - init_state()   : 1985 initial conditions
  - make_deriv()   : ODE closure factory (NEVER wrap in a class)
  - rk4()          : 4th-order Runge-Kutta solver (numpy-only)

CRITICAL NOTES:
  - Never use 'T_' as a local variable name inside make_deriv() — it
    shadows the compartment index constant imported from camepi.params.
  - Use abs(yr - round(yr)) < 0.01 for year boundary detection (fp-safe).
  - scipy is NOT a dependency — keep it optional for validation only.
  - Do NOT recalibrate here; all numeric values come from camepi.params.
"""
import numpy as np

from camepi.params import (
    CONFIG,
    N_REGIONS, N_RISK, N_SEX, N_AGE, N_COMP, STATE_DIM,
    REGION_NAMES, REGION_DATA,
    R_PROPS_ALL, BETA_REGIONAL,
    AGE_RATE, AGE_MU_BACK, AGE_ACT_MULT,
    AGE_SIGMA_MULT, AGE_MU_HIV_MULT, AGE_CASCADE_MULT,
    AGE_HIV_INIT_MULT, AGE_PROPS_1985,
    RISK_INIT_MULTS, RISK_CMULT,
    S_, A_, C_, D_, T_, W_, CN_,
    birth_rate, phase_mult,
    test_rate_hist, art_init_hist, mixing_matrix,
)


# ---------------------------------------------------------------------------
# State vector index function
# ---------------------------------------------------------------------------
def ix(r, k, s, a, c):
    """Linear index into the state vector for (region, risk, sex, age, compartment)."""
    return (r * N_RISK * N_SEX * N_AGE * N_COMP
            + k * N_SEX * N_AGE * N_COMP
            + s * N_AGE * N_COMP
            + a * N_COMP + c)


# ---------------------------------------------------------------------------
# Helper: conflict ramp
# ---------------------------------------------------------------------------
def _conflict_ramp(year, start, ramp_yrs=2.0):
    """Return a [0, 1] linear ramp for conflict-zone disruption onset."""
    if start is None:
        return 0.0
    return max(0.0, min(1.0, (year - start) / ramp_yrs))


# ---------------------------------------------------------------------------
# Helper: cascade rates
# ---------------------------------------------------------------------------
def _get_cascade(year, r, sc, cfg, tr_scale=1.0, art_scale=1.0):
    """
    Return (test_rate_C, art_init_rate, ltfu) for region r at a given year.

    Applies scenario PEPFAR adjustments (post-2025) and conflict disruption.
    """
    rn   = REGION_NAMES[r]
    rd   = REGION_DATA[rn]
    ltfu = sc.get("unc_ltfu", cfg["art_ltfu"])

    base_tr = test_rate_hist(year) * tr_scale
    base_ai = art_init_hist(year)  * art_scale

    if year >= 2025:
        yrs_post = year - 2025
        art_mod  = max(0.1, 1.0 + sc["art_cut"] + sc["art_imp"]  * yrs_post)
        test_mod = max(0.1, 1.0 + sc["art_cut"] * 0.5 + sc["test_imp"] * yrs_post)
        base_tr  = test_rate_hist(year) * test_mod * tr_scale
        base_ai  = art_init_hist(year)  * art_mod  * art_scale

    ramp    = _conflict_ramp(year, rd["conflict_start"])
    base_tr *= (1.0 - ramp * rd["test_dis"] * sc["conf_m"])
    base_ai *= (1.0 - ramp * rd["art_dis"]  * sc["conf_m"])

    return max(0.0, base_tr), max(0.0, base_ai), ltfu


# ---------------------------------------------------------------------------
# Helper: PrEP coverage
# ---------------------------------------------------------------------------
def _get_prep(year, k, sc):
    """Return PrEP protection for risk group k at a given year under scenario sc."""
    if k != 2 or year < 2025 or sc["prep_e"] == 0.0:
        return 0.0
    ramp = min(1.0, (year - 2025) / 5.0)
    return sc["prep_c"] * ramp * sc["prep_e"]


# ---------------------------------------------------------------------------
# Initial conditions (1985 seed)
# ---------------------------------------------------------------------------
def init_state(config=None):
    """
    Initialise the 1985 state vector.

    HIV seeded in sexually-active adults (15-49), concentrated in KP risk
    group, distributed by region per calibrated 1985 prevalence estimates.
    """
    cfg = config or CONFIG
    y = np.zeros(STATE_DIM)
    N_total = cfg["N_total"]
    for r, rn in enumerate(REGION_NAMES):
        rd   = REGION_DATA[rn]
        N_r  = N_total * rd["pop_frac"]
        rp   = R_PROPS_ALL[r]
        hiv0 = rd["hiv_1985"]
        for k in range(N_RISK):
            for s in range(N_SEX):
                for a in range(N_AGE):
                    N_rks = N_r * rp[k] * 0.5 * AGE_PROPS_1985[a]
                    h     = min(hiv0 * AGE_HIV_INIT_MULT[a] * RISK_INIT_MULTS[k], 0.90)
                    y[ix(r, k, s, a, S_)] = max(N_rks * (1.0 - h), 0.0)
                    y[ix(r, k, s, a, C_)] = max(N_rks * h, 0.0)
    return y


# ---------------------------------------------------------------------------
# ODE derivative function factory
# ---------------------------------------------------------------------------
def make_deriv(sc, beta_scale=1.0, sigma_c_unc=None, tr_scale=1.0, f_vuln=None,
               config=None):
    """
    Return the ODE derivative function for a given scenario and uncertainty band.

    Parameters
    ----------
    sc          : scenario parameter dictionary
    beta_scale  : uncertainty multiplier on base_beta
    sigma_c_unc : override for sigma_chronic (uncertainty)
    tr_scale    : uncertainty scale on testing rate
    f_vuln      : override for female_vulnerability (uncertainty)

    NOTE: Never use 'T_' as a local variable name inside this closure —
    it would shadow the compartment index constant.
    """
    cfg    = config or CONFIG
    beta0  = cfg["base_beta"] * beta_scale
    sig_c  = sigma_c_unc if sigma_c_unc is not None else cfg["sigma_chronic"]
    fv     = f_vuln if f_vuln is not None else cfg["female_vulnerability"]
    sig_d  = sig_c * 0.5   # diagnosed->AIDS slower (partial care)
    mix_all = np.array(
        [mixing_matrix(R_PROPS_ALL[r], RISK_CMULT, cfg["mixing_eps"])
         for r in range(N_REGIONS)]
    )
    circ_prot = [
        REGION_DATA[rn]["circ"] * cfg["circ_efficacy"]
        for rn in REGION_NAMES
    ]

    def deriv(t, y):
        year = cfg["start_year"] + t
        pm   = phase_mult(year, cfg)
        beta = beta0 * pm
        b_r  = birth_rate(year)
        dy   = np.zeros(STATE_DIM)

        for r in range(N_REGIONS):
            rn    = REGION_NAMES[r]
            rp    = R_PROPS_ALL[r]
            mix   = mix_all[r]
            b_reg = BETA_REGIONAL[rn] * beta
            circ  = circ_prot[r]

            # Aggregate infectious density by risk x sex (summed over ages)
            I_m = np.zeros(N_RISK); N_m = np.zeros(N_RISK)
            I_f = np.zeros(N_RISK); N_f = np.zeros(N_RISK)

            for k in range(N_RISK):
                for a in range(N_AGE):
                    act = AGE_ACT_MULT[a]
                    for s, (Ia, Na) in enumerate([(I_m, N_m), (I_f, N_f)]):
                        Av = y[ix(r, k, s, a, A_)]; Cv = y[ix(r, k, s, a, C_)]
                        Dv = y[ix(r, k, s, a, D_)]; Tv = y[ix(r, k, s, a, T_)]
                        Wv = y[ix(r, k, s, a, W_)]; Sv = y[ix(r, k, s, a, S_)]
                        Na[k] += Sv + Av + Cv + Dv + Tv + Wv
                        Ia[k] += act * (cfg["mult_acute"]   * Av
                                      + cfg["mult_chronic"] * Cv
                                      + cfg["mult_diag"]    * Dv
                                      + cfg["mult_art"]     * Tv
                                      + cfg["mult_aids"]    * Wv)

            # Force of infection per risk group x sex
            lambda_M = np.zeros(N_RISK)
            lambda_F = np.zeros(N_RISK)
            for k in range(N_RISK):
                ck = cfg["mean_contacts"] * RISK_CMULT[k]
                for kp in range(N_RISK):
                    m_kk = mix[k, kp]
                    if k < 2:
                        if N_f[kp] > 0:
                            lambda_M[k] += ck * b_reg * m_kk * I_f[kp] / N_f[kp]
                    else:
                        if N_m[kp] > 0:
                            lambda_M[k] += ck * b_reg * m_kk * I_m[kp] / N_m[kp]
                    if N_m[kp] > 0:
                        lambda_F[k] += ck * b_reg * m_kk * I_m[kp] / N_m[kp]

            lambda_M *= (1.0 - circ)
            lambda_F *= fv

            pp = _get_prep(year, 2, sc)
            lambda_M[2] *= (1.0 - pp)
            lambda_F[2] *= (1.0 - pp)
            lambda_M = np.maximum(lambda_M, 0.0)
            lambda_F = np.maximum(lambda_F, 0.0)

            test_C, art_init, ltfu = _get_cascade(year, r, sc, cfg, tr_scale)

            N_r_total = N_m.sum() + N_f.sum()
            births_r  = b_r * N_r_total

            # Compartmental ODEs per stratum (r, k, s, a)
            for k in range(N_RISK):
                for s in range(N_SEX):
                    lam = lambda_M[k] if s == 0 else lambda_F[k]

                    for a in range(N_AGE):
                        ag        = AGE_RATE[a]
                        mu_bg     = AGE_MU_BACK[a]
                        sig_c_a   = sig_c * AGE_SIGMA_MULT[a]
                        sig_d_a   = sig_d * AGE_SIGMA_MULT[a]
                        mu_hiv_m  = cfg["mu_chronic"] * AGE_MU_HIV_MULT[a]
                        mu_aids_m = cfg["mu_aids"]    * AGE_MU_HIV_MULT[a]
                        tr_a      = test_C   * AGE_CASCADE_MULT[a]
                        ai_a      = art_init * AGE_CASCADE_MULT[a]

                        Sv = y[ix(r, k, s, a, S_)]; Av = y[ix(r, k, s, a, A_)]
                        Cv = y[ix(r, k, s, a, C_)]; Dv = y[ix(r, k, s, a, D_)]
                        Tv = y[ix(r, k, s, a, T_)]; Wv = y[ix(r, k, s, a, W_)]

                        bks = births_r * rp[k] * 0.5 if a == 0 else 0.0

                        ao_S = ag * Sv; ao_A = ag * Av; ao_C = ag * Cv
                        ao_D = ag * Dv; ao_T = ag * Tv; ao_W = ag * Wv

                        ai_S = ai_A = ai_C = ai_D = ai_T_val = ai_W = 0.0
                        if a > 0:
                            prev_rate = AGE_RATE[a - 1]
                            ai_S     = prev_rate * y[ix(r, k, s, a-1, S_)]
                            ai_A     = prev_rate * y[ix(r, k, s, a-1, A_)]
                            ai_C     = prev_rate * y[ix(r, k, s, a-1, C_)]
                            ai_D     = prev_rate * y[ix(r, k, s, a-1, D_)]
                            ai_T_val = prev_rate * y[ix(r, k, s, a-1, T_)]
                            ai_W     = prev_rate * y[ix(r, k, s, a-1, W_)]

                        new_inf = lam * Sv

                        # NOTE: aging-out handled via ao_X = ag*Xv only.
                        # Do NOT include ag in combined rate term — would
                        # double-count aging-out and underestimate prevalence.
                        dS = bks - new_inf - mu_bg * Sv + ai_S - ao_S
                        dA = new_inf - (cfg["sigma_acute"] + cfg["mu_acute"] + mu_bg) * Av + ai_A - ao_A
                        dC = cfg["sigma_acute"] * Av - (sig_c_a + tr_a + mu_hiv_m + mu_bg) * Cv + ltfu * Tv + ai_C - ao_C
                        dD = tr_a * Cv - (sig_d_a + ai_a + cfg["mu_diag"] + mu_bg) * Dv + ai_D - ao_D
                        dT_ = ai_a * Dv - (cfg["mu_art"] + ltfu + mu_bg) * Tv + ai_T_val - ao_T
                        dW = sig_c_a * Cv + sig_d_a * Dv - (mu_aids_m + mu_bg) * Wv + ai_W - ao_W

                        dy[ix(r, k, s, a, S_)]  += dS
                        dy[ix(r, k, s, a, A_)]  += dA
                        dy[ix(r, k, s, a, C_)]  += dC
                        dy[ix(r, k, s, a, D_)]  += dD
                        dy[ix(r, k, s, a, T_)]  += dT_
                        dy[ix(r, k, s, a, W_)]  += dW
                        dy[ix(r, k, s, a, CN_)] += new_inf
        return dy
    return deriv


# ---------------------------------------------------------------------------
# RK4 solver (numpy-only; scipy NOT required)
# ---------------------------------------------------------------------------
def rk4(deriv, y0, t_end, dt=0.1):
    """
    Integrate ODE using the classical 4th-order Runge-Kutta method.

    Enforces non-negativity after each step (physically required for
    population compartments).
    """
    n_steps = int(round(t_end / dt))
    t  = 0.0
    y  = y0.copy()
    ts = [t]
    ys = [y.copy()]
    for _ in range(n_steps):
        k1 = deriv(t,          y)
        k2 = deriv(t + dt/2,   y + dt/2 * k1)
        k3 = deriv(t + dt/2,   y + dt/2 * k2)
        k4 = deriv(t + dt,     y + dt   * k3)
        y  = np.maximum(y + (dt / 6) * (k1 + 2*k2 + 2*k3 + k4), 0.0)
        t += dt
        ts.append(t)
        ys.append(y.copy())
    return np.array(ts), np.array(ys)


# ---------------------------------------------------------------------------
# SimulationRunner — threaded, pausable, with progress callbacks
# ---------------------------------------------------------------------------
import threading
import uuid
from datetime import datetime


class SimulationRunner:
    """
    Threaded wrapper around make_deriv + RK4 with pause/resume/cancel and
    per-year progress callbacks suitable for WebSocket streaming.
    """

    def __init__(self, sc, band_params, dt=0.1, t_end=None, on_step=None,
                 config=None):
        """
        Parameters
        ----------
        sc          : scenario dict (keys: art_cut, conf_m, prep_c, …)
        band_params : uncertainty band dict (keys: beta_scale, sigma_c, ltfu, tr_scale, f_vuln)
        dt          : integration timestep
        t_end       : total integration time (default: end_year - start_year from CONFIG)
        on_step     : callback(metrics_dict) invoked at each integer year
        """
        self.id = uuid.uuid4().hex[:12]
        self.sc = dict(sc)
        self.sc["unc_ltfu"] = band_params["ltfu"]
        self.band_params = band_params
        self.config = config or CONFIG
        self.dt = dt
        self.t_end = t_end if t_end is not None else (
            self.config["end_year"] - self.config["start_year"]
        )
        self.on_step = on_step

        self.status = "pending"     # pending | running | paused | completed | failed | cancelled
        self.progress = 0.0
        self.current_year = self.config["start_year"]
        self.started_at = ""
        self.finished_at = None
        self.error = None

        self._pause_event = threading.Event()
        self._pause_event.set()              # not paused initially
        self._cancel_flag = threading.Event()
        self._thread = None

        # Results (populated after completion)
        self.ts = None
        self.ys = None

    def start(self):
        """Start the simulation in a background thread."""
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.status = "running"
        self.started_at = datetime.now().isoformat()
        self._thread.start()

    def pause(self):
        if self.status == "running":
            self._pause_event.clear()
            self.status = "paused"

    def resume(self):
        if self.status == "paused":
            self._pause_event.set()
            self.status = "running"

    def cancel(self):
        self._cancel_flag.set()
        self._pause_event.set()     # unblock if paused
        self.status = "cancelled"

    def wait(self, timeout=None):
        if self._thread:
            self._thread.join(timeout=timeout)

    def _run(self):
        try:
            cfg = self.config
            bp = self.band_params
            deriv_fn = make_deriv(
                self.sc,
                beta_scale=bp["beta_scale"],
                sigma_c_unc=bp["sigma_c"],
                tr_scale=bp["tr_scale"],
                f_vuln=bp["f_vuln"],
                config=cfg,
            )
            y0 = init_state(config=cfg)
            n_steps = int(round(self.t_end / self.dt))
            t = 0.0
            y = y0.copy()
            ts_list = [t]
            ys_list = [y.copy()]
            last_reported_year = -1

            for step_i in range(n_steps):
                # Check pause
                self._pause_event.wait()
                # Check cancel
                if self._cancel_flag.is_set():
                    self.status = "cancelled"
                    return

                # RK4 step
                k1 = deriv_fn(t,          y)
                k2 = deriv_fn(t + self.dt/2, y + self.dt/2 * k1)
                k3 = deriv_fn(t + self.dt/2, y + self.dt/2 * k2)
                k4 = deriv_fn(t + self.dt,   y + self.dt   * k3)
                y = np.maximum(
                    y + (self.dt / 6) * (k1 + 2*k2 + 2*k3 + k4), 0.0
                )
                t += self.dt
                ts_list.append(t)
                ys_list.append(y.copy())

                self.progress = (step_i + 1) / n_steps
                year = cfg["start_year"] + t
                self.current_year = year

                # Emit at integer year boundaries
                int_year = int(round(year))
                if abs(year - int_year) < self.dt * 0.6 and int_year != last_reported_year:
                    last_reported_year = int_year
                    if self.on_step:
                        from camepi.metrics import lightweight_metrics
                        metrics = lightweight_metrics(y, t)
                        metrics["progress"] = self.progress
                        self.on_step(metrics)

            self.ts = np.array(ts_list)
            self.ys = np.array(ys_list)
            self.status = "completed"
            self.finished_at = datetime.now().isoformat()

        except Exception as e:
            self.status = "failed"
            self.error = str(e)
            self.finished_at = datetime.now().isoformat()

