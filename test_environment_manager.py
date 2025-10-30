
import unittest
from unittest.mock import patch, MagicMock
from environment_manager import get_prod_environments, Environment
import time

class TestEnvironmentManager(unittest.TestCase):

    @patch('environment_manager.requests.get')
    def test_get_prod_environments(self, mock_get):
        # Mock the API response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            [
                {"name": "BE PROD", "links": {"Kibana": "http://kibana.be.prod"}},
                {"name": "BE QA", "links": {}}
            ],
            [
                {"name": "VF PROD", "links": {"Grafana": "http://grafana.vf.prod"}},
                {"name": "VF DEV", "links": {}}
            ]
        ]
        mock_get.return_value = mock_response

        # Reset cache before test
        import environment_manager
        environment_manager._environments_cache = None
        environment_manager._cache_timestamp = 0

        # Call the function
        prod_environments = get_prod_environments()

        # Assertions
        self.assertIsInstance(prod_environments, dict)
        self.assertEqual(len(prod_environments), 2)
        self.assertIn("BE PROD", prod_environments)
        self.assertIn("VF PROD", prod_environments)
        self.assertIsInstance(prod_environments["BE PROD"], Environment)
        self.assertEqual(prod_environments["BE PROD"].name, "BE PROD")
        self.assertEqual(prod_environments["BE PROD"].links, {"Kibana": "http://kibana.be.prod"})

        # Test caching
        # Call the function again
        prod_environments_cached = get_prod_environments()
        # Check that requests.get was only called once
        mock_get.assert_called_once()
        self.assertEqual(prod_environments, prod_environments_cached)

        # Expire cache and test again
        environment_manager._cache_timestamp = time.time() - 3601 # Expire cache
        get_prod_environments()
        self.assertEqual(mock_get.call_count, 2)


if __name__ == '__main__':
    unittest.main()
