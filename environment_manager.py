import requests
import os
import logging
import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from dotenv import load_dotenv

# Load the .env file at the very beginning
script_dir = os.path.dirname(os.path.abspath(__file__))
dotenv_path = os.path.join(script_dir, '.env')
load_dotenv(dotenv_path=dotenv_path)

logger = logging.getLogger(__name__)

ENVIRONMENTS_URL = os.getenv("ENVIRONMENTS_URL")
logger.info(f"ENVIRONMENTS_URL loaded in environment_manager: {ENVIRONMENTS_URL}")

@dataclass
class Environment:
    name: str
    links: Dict[str, Optional[str]] = field(default_factory=dict)

# Cache variables
_environments_cache: Optional[Dict[str, Environment]] = None
_cache_timestamp: float = 0
CACHE_EXPIRATION = 3600  # 1 hour

def get_prod_environments() -> Dict[str, Environment]:
    """
    Fetches environments from the configured URL, filters for 'PROD' environments,
    and returns a dictionary of Environment objects indexed by name.
    Caches the result for 1 hour.
    """
    global _environments_cache, _cache_timestamp
    
    # Check if cache is valid
    if _environments_cache and (time.time() - _cache_timestamp < CACHE_EXPIRATION):
        logger.info("Returning cached environments.")
        return _environments_cache

    if not ENVIRONMENTS_URL:
        logger.error("ENVIRONMENTS_URL is not set in the environment variables.")
        return {}

    try:
        response = requests.get(ENVIRONMENTS_URL)
        response.raise_for_status()
        environments_data = response.json()
        logger.debug(f"Full environments data from URL: {environments_data}")
        
        prod_environments: Dict[str, Environment] = {}
        for group in environments_data:
            for env_data in group:
                if isinstance(env_data, dict) and "name" in env_data and "PROD" in env_data["name"].upper():
                    env = Environment(
                        name=env_data["name"],
                        links=env_data.get("links", {})
                    )
                    prod_environments[env.name] = env
        
        # Update cache
        _environments_cache = prod_environments
        _cache_timestamp = time.time()
        
        return prod_environments
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching environments from {ENVIRONMENTS_URL}: {e}", exc_info=True)
        return {}
    except ValueError as e:
        logger.error(f"Error decoding JSON from {ENVIRONMENTS_URL}: {e}. Response content: {response.text}", exc_info=True)
        return {}
