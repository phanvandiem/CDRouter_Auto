import smtplib, sys, os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path

from .system_variables import *

# Add parent directory to Python path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT_DIR)

def send_email_via_gmail(
    subject,
    body,
    attachments=None
):
    """
    Send an email with predefined headings and attachments using Gmail SMTP.

    :param sender_email: str, your Gmail address
    :param sender_password: str, your Gmail app password (not your normal password)
    :param recipients: list of recipient email strings
    :param subject: str, email subject
    :param body: str, email body content
    :param attachments: list of file paths to attach
    """
    msg = MIMEMultipart()
    msg['From'] = EMAIL_SENDER
    msg['To'] = EMAIL_RECIPIENTS
    msg['Subject'] = subject

    # Create body with predefined headings
    msg.attach(MIMEText(body, 'plain'))

    # Attach files
    if attachments:
        for file_path in attachments:
            file_path_obj = Path(file_path)
            if not file_path_obj.exists():
                print(f"Attachment not found: {file_path}")
                continue
            with open(file_path, 'rb') as file:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(file.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename={file_path_obj.name}')
                msg.attach(part)

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        print("Email sent successfully.")
    except Exception as e:
        print(f"Failed to send email: {e}")

"""
if __name__ == "__main__":
    sender_email = "haipl.ptit@gmail.com"
    recipients = ["lehai.phan@dasanns.com"]

    subject = "Weekly Report with Attachments"
    body = "This is the detailed report for the test run.\n\n"
    body += "\n\n### Detailed Report\n\n"
    body += "Please find the attached reports for your review."

    attachments = [
        os.path.join(ROOT_DIR, "run", "run_20250604_01_KeralaVision_H660GM-A.yaml"),
    ]

    send_email_via_gmail(
        subject,
        body,
        attachments
    )
"""