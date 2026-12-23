"""Picks the voice engine named in the config."""

from .mock import MockEngine

ENGINES = {"mock": MockEngine}


def create_engine(config):
    name = config["robot"]["engine"]
    if name not in ENGINES:
        raise SystemExit(f'Unknown engine "{name}" in the config. Choose from: {", ".join(ENGINES)}')
    return ENGINES[name](**config["engines"][name])
