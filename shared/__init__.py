"""Code shared by the IoT Butler services.

The package is copied into every service image (``/app/shared``) and is also
importable from the repository root during local development.

Modules:

* :mod:`shared.api_client` - the one HTTP client used to talk to the DataBase API.
* :mod:`shared.logging_setup` - loguru configuration shared by all services.
"""

__all__ = ["api_client", "logging_setup"]
