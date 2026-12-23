"""Picks the voice engine named in the config."""


def create_engine(config):
    name = config["robot"]["engine"]
    settings = config["engines"].get(name)
    # Imported only when used, so each engine needs only its own packages.
    if name == "mock":
        from .mock import MockEngine
        return MockEngine(**settings)
    if name == "pipeline":
        from .pipeline import PipelineEngine
        return PipelineEngine(config["llama"], **settings)
    if name == "lfm_audio":
        from .lfm_audio import LFMAudioEngine
        return LFMAudioEngine(config["llama"], **settings)
    raise SystemExit(f'Unknown engine "{name}" in the config. Choose "pipeline", "lfm_audio" or "mock".')
