"""API monitoring service for checking external API health."""
import time
from typing import Dict, Any, Optional

import httpx

from app.core.config import settings
from app.core.logger import logger


class APIWatcher:
    """Service for monitoring external APIs."""
    
    def __init__(self):
        self.timeout = settings.api_timeout_seconds
        self.client = httpx.Client(timeout=self.timeout)
    
    def check_endpoint(
        self,
        url: str,
        method: str = "GET",
        headers: Optional[Dict[str, str]] = None,
        expected_status: int = 200,
        expected_keys: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Check an API endpoint for health and structure.
        
        Args:
            url: API endpoint URL
            method: HTTP method (GET, POST, etc.)
            headers: Optional HTTP headers
            expected_status: Expected HTTP status code
            expected_keys: Optional list of keys that should exist in JSON response
            
        Returns:
            Dictionary with check results:
            {
                "healthy": bool,
                "status_code": int,
                "response_time_ms": float,
                "error": Optional[str],
                "structure_valid": bool,
                "data": Optional[dict]
            }
        """
        start_time = time.time()
        result = {
            "healthy": False,
            "status_code": None,
            "response_time_ms": 0.0,
            "error": None,
            "structure_valid": False,
            "data": None
        }
        
        try:
            response = self.client.request(
                method=method,
                url=url,
                headers=headers or {}
            )
            
            response_time = (time.time() - start_time) * 1000
            result["status_code"] = response.status_code
            result["response_time_ms"] = round(response_time, 2)
            
            # Check status code
            if response.status_code != expected_status:
                result["error"] = f"Unexpected status code: {response.status_code}, expected {expected_status}"
                return result
            
            # Try to parse JSON
            try:
                data = response.json()
                result["data"] = data
                
                # Check structure if keys specified
                if expected_keys:
                    missing_keys = [key for key in expected_keys if key not in data]
                    if missing_keys:
                        result["error"] = f"Missing expected keys: {missing_keys}"
                        return result
                
                result["structure_valid"] = True
                result["healthy"] = True
                
            except ValueError:
                result["error"] = "Response is not valid JSON"
                return result
                
        except httpx.TimeoutException:
            result["error"] = f"Request timeout after {self.timeout}s"
        except httpx.RequestError as e:
            result["error"] = f"Request error: {str(e)}"
        except Exception as e:
            result["error"] = f"Unexpected error: {str(e)}"
            logger.error(f"API check error for {url}: {e}")
        
        return result
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()

