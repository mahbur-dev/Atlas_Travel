"""Passenger entry point for the cPanel "Setup Python App" application.

cPanel's Python application loader (Phusion Passenger) imports this file from
the application root. Keep it thin: it only puts the project on ``sys.path`` and
hands over to the real WSGI application in ``atlas/wsgi.py``.

If cPanel generated its own ``passenger_wsgi.py`` when the application was
created, replace its content with this file (see docs/CPANEL_DEPLOYMENT.md).
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# The application root must hold the project, not a sub-directory of it.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")

from atlas.wsgi import application  # noqa: E402  (import after sys.path setup)
