import logging
import re
import subprocess
import urllib.parse
from dataclasses import dataclass
from typing import Dict

import prison

from environment_manager import Environment

logger = logging.getLogger(__name__)


@dataclass
class Email:
    subject: str
    plainText: str


def process_email_for_notification(email: Email, prod_environments: Dict[str, Environment]):
    logger.info(f"Processing email for notification: {email.subject}")

    match = re.search(r"\[([A-Z0-9]+)]\s+(.*?)\s+integration has some errors", email.plainText, re.IGNORECASE)
    if not match:
        logger.info("Email content did not match the error pattern.")
        return

    env_short, integration_name = match.groups()
    logger.info(f"Found matching error pattern. Env: {env_short}, Integration: {integration_name}")

    found_env = next((env for name, env in prod_environments.items() if name.startswith(env_short)), None)
    if not found_env:
        logger.warning(f"Could not find a matching PROD environment for short name: {env_short}")
        return

    kibana_url = found_env.links.get("Kibana")
    if not kibana_url:
        logger.warning(f"Kibana link not found for environment: {found_env.name}")
        return

    integration_name = integration_name.lower()
    _g = prison.dumps({"time": {"from": "now-24h", "to": "now"}})
    _a = prison.dumps(
        {
            "columns": ["message", "log_level", "ctxt_integration_type"],
            "dataSource": {"dataViewId": "logstash-channel-*", "type": "dataView"},
            "query": {"language": "kuery", "query": f'ctxt_integration_type : "{integration_name}" AND log_level : "ERROR"'},
        }
    )

    encoded_g = urllib.parse.quote_plus(_g)
    encoded_a = urllib.parse.quote_plus(_a)
    kibana_link = f"{kibana_url}/app/kibana#/discover?_g={encoded_g}&_a={encoded_a}"
    logger.info(f"Generated Kibana link: {kibana_link}")

    title = f"Error in {found_env.name}"
    message = f"Integration '{integration_name}' has errors. Click to open in Kibana."
    command = [
        "powershell.exe",
        "-Command",
        f"New-BurntToastNotification -Text \"{title}\", \"{message}\" -Button (New-BTButton -Content 'Open Kibana' -Arguments '{kibana_link}')",
    ]

    try:
        subprocess.run(command, check=True)
        logger.info(f"Notification sent to Windows for {found_env.name}")
    except FileNotFoundError:
        logger.warning("Command 'powershell.exe' not found. Falling back to console logging.")
        logger.info(f"Notification Title: {title}")
        logger.info(f"Notification Message: {message}")
    except subprocess.CalledProcessError as e:
        logger.warning(f"PowerShell notification failed. Return code: {e.returncode}")
        logger.error(f"Failed command: {e.cmd}")
        logger.error(f"Output: {e.output}")
        logger.info(f"Notification Title: {title}")
        logger.info(f"Notification Message: {message}")
