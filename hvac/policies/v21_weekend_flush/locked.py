"""Ứng viên C được khóa tại reports/tracks/t8.json."""
from .policy import V21Policy


class V21WeekendFlush(V21Policy):
    WEEKEND_WINDOW_HOURS = 11.0
    WEEKEND_OAT_ADVANTAGE_K = 2.0
