import unittest
from unittest.mock import patch
from email_processor import Email, process_email_for_notification
from environment_manager import Environment
import logging
import subprocess
import prison
import urllib.parse

class TestEmailProcessor(unittest.TestCase):

    def setUp(self):
        self.prod_environments = {
            "NA1 PROD": Environment(name="NA1 PROD", links={"Kibana": "http://kibana.na1.prod"}),
            "EU1 PROD": Environment(name="EU1 PROD", links={"Grafana": "http://grafana.eu1.prod"})
        }

    @patch('email_processor.subprocess.run')
    def test_process_email_sends_powershell_notification(self, mock_subprocess_run):
        email = Email(
            subject="Error Alert",
            plainText="[NA1] Customer-Integration integration has some errors"
        )

        integration_name = "Customer-Integration"
        kibana_base_url = self.prod_environments["NA1 PROD"].links["Kibana"]
        
        _g = prison.dumps({
            'time': {'from': 'now-1h', 'to': 'now'}
        })
        _a = prison.dumps({
            'columns': ['message', 'log_level', 'ctxt_integration_type'],
            'query': {
                'language': 'kuery',
                'query': f'ctxt_integration_type : "{integration_name}" AND log_level : "ERROR" AND logstash : "logstash-channel-*"'
            }
        })
        kibana_link = f"{kibana_base_url}/app/kibana#/discover?_g={_g}&_a={_a}"

        title = f"Error in NA1 PROD"
        message = f"Integration '{integration_name}' has errors. Click to open in Kibana."

        expected_command = [
            "powershell.exe",
            "-Command",
            f"New-BurntToastNotification -Text \"{title}\", \"{message}\" -Button (New-BTButton -Content 'Open Kibana' -Arguments '{urllib.parse.quote_plus(kibana_link)}')"
        ]

        with self.assertLogs('email_processor', level='DEBUG') as cm:
            process_email_for_notification(email, self.prod_environments)
            self.assertIn(f"DEBUG:email_processor:Generated Kibana link: {kibana_link}", cm.output)
            self.assertIn(f"DEBUG:email_processor:Encoded Kibana link: {urllib.parse.quote_plus(kibana_link)}", cm.output)

        mock_subprocess_run.assert_called_once_with(expected_command, check=True)

    @patch('email_processor.subprocess.run', side_effect=FileNotFoundError)
    def test_process_email_falls_back_to_logging_on_file_not_found(self, mock_subprocess_run):
        email = Email(
            subject="Error Alert",
            plainText="[NA1] Customer-Integration integration has some errors"
        )
        with self.assertLogs('email_processor', level='INFO') as cm:
            process_email_for_notification(email, self.prod_environments)
            self.assertIn("WARNING:email_processor:Command 'powershell.exe' not found. Falling back to console logging.", cm.output)
            self.assertIn("INFO:email_processor:Notification Title: Error in NA1 PROD", cm.output)
            self.assertIn("INFO:email_processor:Notification Message: Integration 'Customer-Integration' has errors. Click to open in Kibana.", cm.output)

    @patch('email_processor.subprocess.run')
    def test_process_email_falls_back_to_logging_on_called_process_error(self, mock_subprocess_run):
        mock_subprocess_run.side_effect = subprocess.CalledProcessError(1, "cmd", "output")
        email = Email(
            subject="Error Alert",
            plainText="[NA1] Customer-Integration integration has some errors"
        )
        with self.assertLogs('email_processor', level='INFO') as cm:
            process_email_for_notification(email, self.prod_environments)
            self.assertIn("WARNING:email_processor:PowerShell notification failed. Return code: 1", cm.output)
            self.assertIn("ERROR:email_processor:Failed command: cmd", cm.output)
            self.assertIn("ERROR:email_processor:Output: output", cm.output)
            self.assertIn("INFO:email_processor:Notification Title: Error in NA1 PROD", cm.output)
            self.assertIn("INFO:email_processor:Notification Message: Integration 'Customer-Integration' has errors. Click to open in Kibana.", cm.output)

    def test_process_email_with_invalid_pattern(self):
        email = Email(
            subject="Info Alert",
            plainText="[NA1] Customer integration is working fine"
        )
        with self.assertLogs('email_processor', level='INFO') as cm:
            process_email_for_notification(email, self.prod_environments)
            self.assertNotIn("Notification Title: Error in NA1 PROD", " ".join(cm.output))

    def test_process_email_with_no_kibana_link(self):
        email = Email(
            subject="Error Alert",
            plainText="[EU1] Another integration has some errors"
        )
        with self.assertLogs('email_processor', level='INFO') as cm:
            process_email_for_notification(email, self.prod_environments)
            self.assertIn("WARNING:email_processor:Kibana link not found for environment: EU1 PROD", cm.output)

    def test_process_email_with_unknown_environment(self):
        email = Email(
            subject="Error Alert",
            plainText="[AU1] Some integration has some errors"
        )
        with self.assertLogs('email_processor', level='INFO') as cm:
            process_email_for_notification(email, self.prod_environments)
            self.assertIn("WARNING:email_processor:Could not find a matching PROD environment for short name: AU1", cm.output)

if __name__ == '__main__':
    unittest.main()
