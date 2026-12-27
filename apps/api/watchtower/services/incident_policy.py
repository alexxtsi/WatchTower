

def should_open_incident(consecutive_failures: int, threshold: int) -> bool:
    return consecutive_failures >= threshold
