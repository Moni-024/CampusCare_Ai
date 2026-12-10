"""
CampusCare AI
Agent 1: Complaint Classification and Deadline Prediction
"""

def classify_complaint(complaint_text):

    text = complaint_text.lower()

    # Default values
    category = "General Maintenance"
    severity = "minor"
    department = "Maintenance"
    deadline_days = 5

    # Electrical complaints
    if any(word in text for word in ["fan", "light", "electricity", "wiring", "switch"]):
        category = "Electrical"
        department = "Electrical"

    # Plumbing complaints
    elif any(word in text for word in ["water", "leakage", "tap", "pipe", "drainage"]):
        category = "Plumbing"
        department = "Plumbing"

    # Housekeeping complaints
    elif any(word in text for word in ["cleaning", "dirty", "dustbin", "garbage", "washroom"]):
        category = "Housekeeping"
        department = "Housekeeping"

    # Infrastructure complaints
    elif any(word in text for word in ["window", "door", "wall", "ceiling", "building"]):
        category = "Infrastructure"
        department = "Infrastructure"

    # IT complaints
    elif any(word in text for word in ["wifi", "wi-fi", "internet", "computer", "network"]):
        category = "IT Support"
        department = "IT Support"

    # Severity and deadline rules
    if any(word in text for word in ["fire", "smoke", "sparking", "electric shock", "collapse"]):
        severity = "major"
        deadline_days = 0  # Immediate safety escalation

    elif any(word in text for word in ["broken", "damaged", "major", "severe"]):
        severity = "major"
        deadline_days = 15

    elif any(word in text for word in ["leakage", "not working", "not functioning"]):
        severity = "moderate"
        deadline_days = 5

    else:
        severity = "minor"
        deadline_days = 3

    return {
        "category": category,
        "severity": severity,
        "department": department,
        "suggested_deadline_days": deadline_days
    }


# Test the agent
if __name__ == "__main__":

    complaint = input("Enter your complaint: ")

    result = classify_complaint(complaint)

    print("\n--- CampusCare AI Analysis ---")
    print("Category:", result["category"])
    print("Severity:", result["severity"])
    print("Department:", result["department"])
    print("Suggested deadline:", result["suggested_deadline_days"], "days")