"""Default period shown at startup.

Every page must use these exact dates: the cache in Database/dataRequest.py
only helps when the dates are identical.
"""
from datetime import datetime, timedelta

defaultPeriod = 30
defaultEnd = datetime.today() - timedelta(days=1)
defaultStart = defaultEnd - timedelta(days=defaultPeriod)
