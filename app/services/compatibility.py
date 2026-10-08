"""Real ABO/Rh compatibility: recipient -> allowed donor groups."""
ALL = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]
CAN_RECEIVE_FROM = {
    "O-": ["O-"], "O+": ["O+", "O-"],
    "A-": ["A-", "O-"], "A+": ["A+", "A-", "O+", "O-"],
    "B-": ["B-", "O-"], "B+": ["B+", "B-", "O+", "O-"],
    "AB-": ["AB-", "A-", "B-", "O-"], "AB+": ALL,
}


def donors_for(recipient):
    return CAN_RECEIVE_FROM[recipient]


def recipients_for(donor):
    return [r for r, d in CAN_RECEIVE_FROM.items() if donor in d]
