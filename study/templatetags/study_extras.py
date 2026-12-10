from django import template

register = template.Library()


@register.filter
def duration_short(seconds):
    """45 → „45 s”, 250 → „4 min”, 3900 → „1 h 5 min”."""
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return ""
    if seconds < 60:
        return f"{seconds} s"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"


@register.filter
def duration_clock(seconds):
    """250 → „4:10”, 3900 → „1:05:00”."""
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return ""
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


@register.filter
def pl_decimal(value, digits=1):
    """Liczba z przecinkiem dziesiętnym; bez zbędnego „,0”."""
    try:
        value = round(float(value), int(digits))
    except (TypeError, ValueError):
        return ""
    if value == int(value):
        return str(int(value))
    return f"{value:.{int(digits)}f}".replace(".", ",")


@register.filter
def percent(value):
    """Procent bez części dziesiętnej: 83.3 → „83%”."""
    try:
        return f"{round(float(value))}%"
    except (TypeError, ValueError):
        return ""
