"""GitHub monitoring service for checking repository status."""
from typing import Dict, Any, Optional

import httpx

from app.core.config import settings
from app.core.logger import logger


class GitHubService:
    """Service for monitoring GitHub repositories."""
    
    def __init__(self):
        self.token = settings.github_token
        self.base_url = "https://api.github.com"
        self.headers = {}
        
        if self.token:
            self.headers["Authorization"] = f"token {self.token}"
        
        self.client = httpx.Client(headers=self.headers, timeout=10)
    
    def check_repository(
        self,
        owner: str,
        repo: str
    ) -> Dict[str, Any]:
        """
        Check GitHub repository status.
        
        Args:
            owner: Repository owner
            repo: Repository name
            
        Returns:
            Dictionary with check results:
            {
                "healthy": bool,
                "error": Optional[str],
                "data": Optional[dict]
            }
        """
        result = {
            "healthy": False,
            "error": None,
            "data": None
        }
        
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}"
            response = self.client.get(url)
            
            if response.status_code == 200:
                result["data"] = response.json()
                result["healthy"] = True
            elif response.status_code == 404:
                result["error"] = "Repository not found"
            elif response.status_code == 403:
                result["error"] = "Access forbidden (check token)"
            else:
                result["error"] = f"Unexpected status: {response.status_code}"
                
        except httpx.RequestError as e:
            result["error"] = f"Request error: {str(e)}"
        except Exception as e:
            result["error"] = f"Unexpected error: {str(e)}"
            logger.error(f"GitHub check error for {owner}/{repo}: {e}")
        
        return result
    
    def check_recent_commits(
        self,
        owner: str,
        repo: str,
        branch: str = "main",
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Check recent commits in a repository.
        
        Args:
            owner: Repository owner
            repo: Repository name
            branch: Branch name
            limit: Number of commits to fetch
            
        Returns:
            Dictionary with check results
        """
        result = {
            "healthy": False,
            "error": None,
            "commits": []
        }
        
        try:
            url = f"{self.base_url}/repos/{owner}/{repo}/commits"
            params = {"sha": branch, "per_page": limit}
            response = self.client.get(url, params=params)
            
            if response.status_code == 200:
                result["commits"] = response.json()
                result["healthy"] = True
            else:
                result["error"] = f"Failed to fetch commits: {response.status_code}"
                
        except httpx.RequestError as e:
            result["error"] = f"Request error: {str(e)}"
        except Exception as e:
            result["error"] = f"Unexpected error: {str(e)}"
            logger.error(f"GitHub commits check error: {e}")
        
        return result
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()

