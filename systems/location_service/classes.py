from enum import IntEnum


PATH_SITE_LENGTH = 15


class CoverageLevel(IntEnum):
    NONE = 0
    WIND = 1
    SUN_AND_WIND = 2
    RAIN = 3
    SUN_RAIN_AND_WIND = 4


COVERAGE_LABELS = {
    CoverageLevel.NONE: "0 - No coverage",
    CoverageLevel.WIND: "1 - Wind coverage",
    CoverageLevel.SUN_AND_WIND: "2 - Sun and wind coverage",
    CoverageLevel.RAIN: "3 - Rain coverage",
    CoverageLevel.SUN_RAIN_AND_WIND: "4 - Sun, rain and wind coverage",
}


PATH_COND_PARAM_SPECS = {
    # Booleans -> QCheckBox
    "poison": {"type": bool, "default": False},
    "traceability": {"type": bool, "default": True},
    # Enums / Mapped Ints -> QComboBox (storing int in JSON)
    "coverage": {
        "type": "enum_int",
        "choices": COVERAGE_LABELS,
        "default": 0,
    },
    # Integers -> QSpinBox
    "hardness": {
        "type": int,
        "unit": "scale",
        "min": 1,
        "max": 10,
        "default": 1,
    },
    "capacity": {
        "type": int,
        "unit": "persons",
        "min": 1,
        "max": 100,
        "default": 1,
    },
    # Measurements (meters / degrees) -> QSpinBox or QDoubleSpinBox
    "width": {
        "type": float,
        "unit": "m",
        "min": 0.0,
        "default": 0.0,
    },
    "thickness": {
        "type": float,
        "unit": "m",
        "min": 0.0,
        "default": 0.0,
    },
    "height": {
        "type": float,
        "unit": "m",
        "min": 0.0,
        "default": 0.0,
    },
    "length": {
        "type": float,
        "unit": "m",
        "min": 0.0,
        "default": 0.0,
    },
    "depth": {
        "type": float,
        "unit": "m",
        "min": 0.0,
        "default": 0.0,
    },
    "angle": {
        "type": float,
        "unit": "deg",
        "min": -90.0,
        "max": 90.0,
        "default": 0.0,
    },
    "water_speed": {
        "type": float,
        "unit": "m/s",
        "min": 0.0,
        "default": 0.0,
    },
    # Strings & Categorical Enums -> QLineEdit or QComboBox
    "lake": {"type": str, "choices": None, "default": ""},
    "toponym": {
        "type": str,
        "choices": None,
        "default": "",
    },
    "type": {
        "type": str,
        "choices": [
            "paved_road",
            "packed_dirt",
            "unpacked_dirt",
            "grassy",
            "wooded",
            "bouldery",
            "sandy",
            "scree",
            "snow",
            "slush",
        ],
        "default": "packed_dirt",
    },
    "pests": {
        "type": str,
        "choices": [
            "none",
            "ants",
            "wasps",
            "ticks",
            "leeches",
        ],
        "default": "none",
    },
}

# Clean separation of condition kinds
SEGM_COND_KINDS = {
    "terrain": ["type"],
    "lakeside": ["lake"],
    "cliff_edge": ["height"],
    "thorny_overgrowth": ["height", "pests", "poison"],
    "bushy_overgrowth": ["height", "pests", "hardness"],
    "fibrous_overgrowth": [
        "height",
        "pests",
        "thickness",
    ],  # Note: add 'thickness' to PARAM_SPECS if needed
    "exposed_roots": ["height", "coverage"],
    "gully": ["depth", "width"],
    "washout": ["traceability"],
    "muddy": ["depth"],
}

POINT_COND_KINDS = {
    "fallen_tree": ["width", "hardness"],
    "inclination_change": ["angle"],
    "bridge": ["height", "length", "width", "capacity"],
    "river_crossing": ["length", "depth", "water_speed"],
    "rock_slide": ["height"],
    "scenic_view": [],
    "landmark": ["toponym"],
}
