from .compatibility import ALL  # noqa
STAFF = ("coordinator", "admin")


def approx_label(km):
    return f"Compatible donor available approximately {max(1, round(km))} km away"


def contact_visible(user, req, response):
    """Contact details only after the donor accepted, and only to the requester or staff."""
    return response["response_status"] == "accepted" and (
        user["role"] in STAFF or user["id"] == req["requester_id"])
