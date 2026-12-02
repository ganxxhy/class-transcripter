"""Shared transcript read-model serialization."""


def transcription_segments(record):
    result = []
    for segment in record.get("segmentos", []):
        t = max(0, int(segment.get("ini") or 0))
        result.append({"time": f"{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}", "text": str(segment.get("texto", ""))})
    return result
