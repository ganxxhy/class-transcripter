"""Display formatting shared by view models."""

def duration(seconds):
    seconds = max(0, int(seconds or 0))
    hours, remainder = divmod(seconds, 3600)
    mins = remainder // 60
    return f"{hours} h {mins:02d} min" if hours else f"{mins} min"
