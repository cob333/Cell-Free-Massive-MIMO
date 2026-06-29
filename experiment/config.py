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
    "Centralized Search",
    "Unweighted Game",
    "Game-Based",
)

COLORS = {
    "Full Power": (190, 55, 45),
    "Equal Power": (55, 110, 180),
    "Random Power": (120, 120, 120),
    "Fractional Power": (210, 135, 45),
    "Centralized Search": (30, 120, 150),
    "Unweighted Game": (135, 80, 170),
    "Game-Based": (35, 145, 95),
    "Operator Objective": (35, 145, 95),
    "Selected Price": (190, 55, 45),
}

CONTRAST_COLORS = {
    "Full Power": (210, 30, 30),
    "Equal Power": (20, 95, 210),
    "Random Power": (35, 35, 35),
    "Fractional Power": (230, 145, 20),
    "Centralized Search": (0, 150, 165),
    "Unweighted Game": (145, 55, 190),
    "Game-Based": (0, 150, 75),
    "Operator Objective": (0, 150, 75),
    "Selected Price": (210, 30, 30),
}

LINE_DASHES = {
    "Full Power": [8.0, 2.5],
    "Equal Power": [4.0, 2.4],
    "Random Power": [1.2, 2.0],
    "Fractional Power": [6.0, 2.2],
    "Centralized Search": [7.0, 2.0, 1.5, 2.0],
    "Unweighted Game": [2.5, 1.8],
    "Game-Based": None,
    "Operator Objective": None,
    "Selected Price": [4.0, 2.0],
}

MARKERS = {
    "Full Power": "circle",
    "Equal Power": "square",
    "Random Power": "diamond",
    "Fractional Power": "circle",
    "Centralized Search": "diamond",
    "Unweighted Game": "square",
    "Game-Based": "triangle",
    "Operator Objective": "circle",
    "Selected Price": "triangle",
}
