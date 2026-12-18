def format_npr(amount):
    """Format the canonical stored fare consistently across workspaces."""
    return "NPR {:,.2f}".format(float(amount or 0))


def format_distance(distance_km):
    """Format a persisted approximate trip distance consistently."""
    return "{:.1f} km approx.".format(float(distance_km or 0))
