import copy

import numpy as np

from camepi.params import CONFIG
from camepi.solver import SimulationRunner, init_state


def test_init_state_respects_runtime_population():
    cfg_small = copy.deepcopy(CONFIG)
    cfg_large = copy.deepcopy(CONFIG)
    cfg_small["N_total"] = 250_000
    cfg_large["N_total"] = 500_000

    y_small = init_state(config=cfg_small)
    y_large = init_state(config=cfg_large)

    total_small = float(y_small.sum())
    total_large = float(y_large.sum())
    assert np.isclose(total_large / total_small, 2.0, rtol=1e-9)


def test_simulation_runner_respects_runtime_year_bounds():
    cfg = copy.deepcopy(CONFIG)
    cfg["start_year"] = 1990
    cfg["end_year"] = 1992

    runner = SimulationRunner(
        {
            "conf_m": 1.0,
            "art_cut": -0.15,
            "art_imp": 0.02,
            "test_imp": 0.015,
            "prep_c": 0.0,
            "prep_e": 0.0,
        },
        {
            "beta_scale": 1.0,
            "sigma_c": 1 / 9,
            "ltfu": 0.08,
            "tr_scale": 1.0,
            "f_vuln": 1.5,
        },
        dt=1.0,
        config=cfg,
    )

    assert runner.current_year == 1990
    assert runner.t_end == 2
