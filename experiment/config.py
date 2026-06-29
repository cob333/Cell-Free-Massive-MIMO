"""Shared simulation configuration."""

AREA_SIZE = 500.0
PMAX_MW = 100.0
PMIN_MW = 5.0
NOISE_W = 10 ** ((-94.0 - 30.0) / 10.0)
PC_W = 0.1
MAX_ITER = 100
EPS = 1e-3
RELAXATION = 0.55
SEED = 20260504

PATHLOSS_EXP = 3.7
REFERENCE_DISTANCE = 10.0
PATHLOSS_CONSTANT = 1e-3
SHADOW_STD_DB = 4.0

W_MIN = 0.6
W_MAX = 2.5
FPC_EXPONENT = 0.5

SCHEMES = (
    "Full Power",
    "Equal Power",
    "Random Power",
    "Fractional Power",
    "Unweighted Game",
    "Game-Based",
)

COLORS = {
    "Full Power": (190, 55, 45),
    "Equal Power": (55, 110, 180),
    "Random Power": (120, 120, 120),
    "Fractional Power": (210, 135, 45),
    "Unweighted Game": (135, 80, 170),
    "Game-Based": (35, 145, 95),
}

MARKERS = {
    "Full Power": "circle",
    "Equal Power": "square",
    "Random Power": "diamond",
    "Fractional Power": "circle",
    "Unweighted Game": "square",
    "Game-Based": "triangle",
}
