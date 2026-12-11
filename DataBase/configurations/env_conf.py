"""Thin wrapper around ``environs`` that reads ``.env`` when present."""

from __future__ import annotations

from environs import Env


class EnvConfig:
    """Configuration object for reading environment variables."""

    @staticmethod
    def read() -> Env:
        """Return an ``environs.Env`` with an optional ``.env`` file loaded.

        ``.env`` is optional in containers (variables come from compose), and
        required for local development.
        """
        env = Env()
        env.read_env()
        return env
