import time
from datetime import datetime

from services.sales_agent import SalesAgent
from tools.outlook.read_mail import OutlookMailReader


class InboxMonitor:
    """
    Continuously monitors Outlook inbox
    and processes unread emails.
    """

    def __init__(self, interval=60):

        self.interval = interval

        self.reader = OutlookMailReader()

        self.agent = SalesAgent()

        self.running = False

    def process_cycle(self):

        print("\n" + "=" * 80)
        print("INBOX CHECK")
        print(datetime.now().strftime("%d-%m-%Y %H:%M:%S"))
        print("=" * 80)

        emails = self.reader.get_unread_emails()

        print(f"Unread Emails : {len(emails)}")

        if not emails:

            print("No new emails.")
            return

        for index, email in enumerate(emails, start=1):

            print("\n" + "-" * 80)
            print(f"EMAIL {index}")
            print("-" * 80)

            print("Subject :", email.subject)
            print("Sender  :", email.sender)

            try:

                result = self.agent.process_email(email)

                print()

                print("Result")

                print(result)

            except Exception as e:

                print()

                print("Failed")

                print(e)

    def start(self):

        self.running = True

        print("=" * 80)
        print("AI SALES ASSISTANT STARTED")
        print("=" * 80)

        try:

            while self.running:

                self.process_cycle()

                print()
                print(f"Sleeping for {self.interval} seconds...")
                print()

                time.sleep(self.interval)

        except KeyboardInterrupt:

            print("\nStopping Agent...")

            self.stop()

    def stop(self):

        self.running = False

        print("=" * 80)
        print("AGENT STOPPED")
        print("=" * 80)