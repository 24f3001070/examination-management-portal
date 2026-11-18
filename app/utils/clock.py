from datetime import datetime
from zoneinfo import ZoneInfo


_APP_TIMEZONE = ZoneInfo("Asia/Kolkata")


def app_now():
    return datetime.now(_APP_TIMEZONE).replace(tzinfo=None)
