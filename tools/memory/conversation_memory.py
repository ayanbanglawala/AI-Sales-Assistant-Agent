import json
from pathlib import Path
from datetime import datetime


class ConversationMemory:
    """
    Stores conversation history for each customer.

    Structure

    {
        "john@gmail.com": {
            "customer": "John",
            "last_subject": "...",
            "last_reply": "...",
            "last_meeting_id": "...",
            "last_updated": "...",
            "history": [
                ...
            ]
        }
    }
    """

    def __init__(self, memory_file="memory/conversations.json"):

        self.memory_file = Path(memory_file)

        self.memory_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        if not self.memory_file.exists():

            with open(self.memory_file, "w") as f:
                json.dump({}, f, indent=4)

    # ----------------------------------------------------
    # Internal Helpers
    # ----------------------------------------------------

    def _load(self):

        with open(self.memory_file, "r") as f:
            return json.load(f)

    def _save(self, data):

        with open(self.memory_file, "w") as f:
            json.dump(
                data,
                f,
                indent=4,
            )

    # ----------------------------------------------------
    # Customer
    # ----------------------------------------------------

    def customer_exists(self, email):

        data = self._load()

        return email in data

    def get_customer(self, email):

        data = self._load()

        return data.get(email)

    def create_customer(
        self,
        email,
        customer_name="Unknown",
    ):

        data = self._load()

        if email not in data:

            data[email] = {

                "customer": customer_name,

                "last_subject": "",

                "last_reply": "",

                "last_meeting_id": "",

                "last_updated": "",

                "history": [],
            }

            self._save(data)

    # ----------------------------------------------------
    # History
    # ----------------------------------------------------

    def add_interaction(
        self,
        email,
        subject,
        customer_message,
        ai_reply,
        category,
    ):

        data = self._load()

        if email not in data:

            self.create_customer(email)

            data = self._load()

        interaction = {

            "timestamp": datetime.now().isoformat(),

            "subject": subject,

            "category": category,

            "customer_message": customer_message,

            "ai_reply": ai_reply,
        }

        data[email]["history"].append(interaction)

        data[email]["last_subject"] = subject

        data[email]["last_reply"] = ai_reply

        data[email]["last_updated"] = datetime.now().isoformat()

        self._save(data)

    # ----------------------------------------------------
    # Meeting
    # ----------------------------------------------------

    def save_meeting(
        self,
        email,
        meeting_id,
    ):

        data = self._load()

        if email not in data:

            self.create_customer(email)

            data = self._load()

        data[email]["last_meeting_id"] = meeting_id

        data[email]["last_updated"] = datetime.now().isoformat()

        self._save(data)

    def get_last_meeting(self, email):

        customer = self.get_customer(email)

        if not customer:

            return None

        return customer.get("last_meeting_id")

    # ----------------------------------------------------
    # Conversation
    # ----------------------------------------------------

    def get_history(
        self,
        email,
    ):

        customer = self.get_customer(email)

        if not customer:

            return []

        return customer["history"]

    def get_last_reply(
        self,
        email,
    ):

        customer = self.get_customer(email)

        if not customer:

            return ""

        return customer["last_reply"]

    def clear_customer(
        self,
        email,
    ):

        data = self._load()

        if email in data:

            del data[email]

            self._save(data)

    def clear_all(self):

        self._save({})