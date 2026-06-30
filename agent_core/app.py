import os
import streamlit as st

from tools.outlook.auth import OutlookAuth
from tools.outlook.read_mail import OutlookMailReader
from tools.email.classifier import EmailClassifier


st.set_page_config(
    page_title="AI Sales Assistant",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 AI Sales Assistant")

st.divider()

auth = OutlookAuth()

reader = OutlookMailReader()

classifier = EmailClassifier()

# ------------------------
# Sidebar
# ------------------------

st.sidebar.title("Navigation")

# Connect Outlook

if st.sidebar.button("🔑 Connect Outlook"):

    try:

        auth.get_access_token()

        st.sidebar.success("Connected Successfully!")

    except Exception as e:

        st.sidebar.error(str(e))

# Logout

if st.sidebar.button("🚪 Logout"):

    if os.path.exists("storage/ms_token_cache.bin"):

        os.remove("storage/ms_token_cache.bin")

    st.sidebar.success("Logged Out Successfully")

# ------------------------
# Email Section
# ------------------------

st.header("📥 Unread Emails")

if st.button("Load Emails"):

    emails = reader.get_unread_emails()

    if len(emails) == 0:

        st.warning("No unread emails.")

    for email in emails:

        with st.expander(email.subject):

            st.write("Sender")

            st.info(email.sender)

            st.write("Preview")

            st.write(email.body_preview)

            decision = classifier.classify(email)

            st.divider()

            st.subheader("🤖 AI Decision")

            c1, c2 = st.columns(2)

            c1.metric("Category", decision["category"])

            c2.metric("Priority", decision["priority"])

            st.write("Summary")

            st.success(decision["summary"])

            st.write("Needs Reply")

            st.write(decision["requires_reply"])

            st.write("Needs Meeting")

            st.write(decision["requires_meeting"])

            st.write("Needs Knowledge")

            st.write(decision["requires_rag"])

            st.progress(decision["confidence"])