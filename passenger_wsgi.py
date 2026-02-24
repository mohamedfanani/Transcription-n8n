"""
Phusion Passenger WSGI entry point for Hostinger.
This file is required by Hostinger's Python hosting (Apache + Passenger).
"""

import sys
import os

# Add the application directory to the Python path
INTERP = os.path.expanduser("~/virtualenv/app/3.10/bin/python")
if sys.executable != INTERP:
    os.execl(INTERP, INTERP, *sys.argv)

sys.path.insert(0, os.path.dirname(__file__))

from api import app as application
