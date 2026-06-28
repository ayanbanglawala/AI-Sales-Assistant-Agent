from tools.outlook.read_mail import OutlookMailReader
from tools.email.classifier import EmailClassifier


def main():

    reader = OutlookMailReader()
    classifier = EmailClassifier()

    # Fetch emails FIRST
    emails = reader.get_unread_emails()

    print("=" * 80)
    print(f"Unread Emails : {len(emails)}")
    print("=" * 80)

    for i, email in enumerate(emails, start=1):

        print(f"\nEMAIL {i}")
        print("-" * 60)

        print(f"Subject      : {email.subject}")
        print(f"Sender       : {email.sender}")

        print("\nEMAIL BODY")
        print("-" * 60)
        print(email.body)

        print("\nEMAIL PREVIEW")
        print("-" * 60)
        print(email.body_preview)

        decision = classifier.classify(email)

        print("\nAI Decision")
        print("-" * 60)

        print(type(decision))
        print(decision)

        print(f"Category           : {decision['category']}")
        print(f"Priority           : {decision['priority']}")
        print(f"Summary            : {decision['summary']}")
        print(f"Needs Reply        : {decision['requires_reply']}")
        print(f"Needs Meeting      : {decision['requires_meeting']}")
        print(f"Needs Knowledge    : {decision['requires_rag']}")
        print(f"Confidence         : {decision['confidence']}")


if __name__ == "__main__":
    main()