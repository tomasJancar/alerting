import os
import time
from dotenv import load_dotenv
from imap_tools import MailBox, AND
import logging
from environment_manager import get_prod_environments
from email_processor import Email, process_email_for_notification

# Configure logging
logging.getLogger().setLevel(logging.DEBUG)

file_handler = logging.FileHandler("alerting.log")
file_handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
logging.getLogger().addHandler(file_handler)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(formatter)
logging.getLogger().addHandler(console_handler)

logger = logging.getLogger(__name__)

# Get the directory of the script
script_dir = os.path.dirname(os.path.abspath(__file__))
# Construct the path to the .env file
dotenv_path = os.path.join(script_dir, '.env')
# Load the .env file
load_dotenv(dotenv_path=dotenv_path)

IMAP_SERVER = os.getenv("IMAP_SERVER")
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")

def main():
    """
    Main function to listen for emails and process them.
    """
    logger.info("Script execution started.")
    logger.info(f"Starting email alerter. IMAP_SERVER: {IMAP_SERVER}, EMAIL_ADDRESS: {EMAIL_ADDRESS}")
    
    prod_environments = get_prod_environments()

    try:
        with MailBox(IMAP_SERVER).login(EMAIL_ADDRESS, EMAIL_PASSWORD) as mailbox:
            logger.info("Successfully connected to IMAP server.")
            while True:
                try:
                    logger.debug("Checking for new emails...")
                    for msg in mailbox.fetch(AND(seen=False)):
                        email = Email(subject=msg.subject, plainText=msg.text)
                        process_email_for_notification(email, prod_environments)
                    time.sleep(10)
                except Exception as e:
                    logger.error(f"Error fetching or processing emails: {e}", exc_info=True)
                    time.sleep(10) # Wait before retrying
    except KeyboardInterrupt:
        logger.info("Shutting down the email alerter.")
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}", exc_info=True)

if __name__ == "__main__":
    main()
