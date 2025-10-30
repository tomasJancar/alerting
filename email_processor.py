import re
import logging
import subprocess
from dataclasses import dataclass
from typing import Dict
import prison
from environment_manager import Environment
import urllib.parse

logger = logging.getLogger(__name__)

@dataclass
class Email:
    subject: str
    plainText: str

def process_email_for_notification(email: Email, prod_environments: Dict[str, Environment]):
    """
    Processes an email to check for a specific error pattern and sends a notification if found.
    """
    logger.info(f"Processing email for notification: {email.subject}")

    # Regex to find environment and integration name
    match = re.search(r'\[([A-Z0-9]+)\]\s+(.*?)\s+integration has some errors', email.plainText, re.IGNORECASE)

    if match:
        extracted_env_short, integration_name = match.groups()
        logger.info(f"Found matching error pattern. Env: {extracted_env_short}, Integration: {integration_name}")

        # Find the full environment name
        found_env = None
        for env_name in prod_environments:
            if env_name.startswith(extracted_env_short):
                found_env = prod_environments[env_name]
                break

        if found_env:
            kibana_base_url = found_env.links.get("Kibana")

            if kibana_base_url:
                # Construct the Kibana URL with rison filters
                integration_name = integration_name.lower()
                _g = prison.dumps({
                    'time': {'from': 'now-24h', 'to': 'now'}
                })
                _a = prison.dumps({
                    'columns': ['message', 'log_level', 'ctxt_integration_type'],
                    'dataSource': {
                        'dataViewId': 'logstash-channel-*',
                        'type': 'dataView',
                    },
                    'query': {
                        'language': 'kuery',
                        'query': f'ctxt_integration_type : "{integration_name}" AND log_level : "ERROR"'
                    }
                })

                kibana_link = f"{kibana_base_url}/app/kibana#/discover?_g={_g}&_a={_a}"
                logger.info(f"Generated Kibana link: {kibana_link}")

                _q = urllib.parse.quote_plus(_g)
                _a = urllib.parse.quote_plus(_a)
                kibana_link = f"{kibana_base_url}/app/kibana#/discover?_g={_g}&_a={_a}"
                logger.info(f"Encoded Kibana link: {kibana_link}")

                title = f"Error in {found_env.name}"
                message = f"Integration '{integration_name}' has errors. Click to open in Kibana."
                try:
                    # Try to send notification using PowerShell and BurntToast
                    command = [
                        "powershell.exe",
                        "-Command",
                        f"New-BurntToastNotification -Text \"{title}\", \"{message}\" -Button (New-BTButton -Content 'Open Kibana' -Arguments '{kibana_link}')"
                    ]
                    subprocess.run(command, check=True)
                    logger.info(f"Notification sent to Windows for {found_env.name}")
                except FileNotFoundError:
                    logger.warning(f"Command 'powershell.exe' not found. Falling back to console logging.")
                    logger.info(f"Notification Title: {title}")
                    logger.info(f"Notification Message: {message}")
                except subprocess.CalledProcessError as e:
                    logger.warning(f"PowerShell notification failed. Return code: {e.returncode}")
                    logger.error(f"Failed command: {e.cmd}")
                    logger.error(f"Output: {e.output}")
                    logger.info(f"Notification Title: {title}")
                    logger.info(f"Notification Message: {message}")
            else:
                logger.warning(f"Kibana link not found for environment: {found_env.name}")
        else:
            logger.warning(f"Could not find a matching PROD environment for short name: {extracted_env_short}")
    else:
        logger.info("Email content did not match the error pattern.")