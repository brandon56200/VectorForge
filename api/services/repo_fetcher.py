"""Service for fetching public GitHub repositories"""

import tempfile
import zipfile
from pathlib import Path
from typing import Dict, Any

import httpx
from fastapi import HTTPException
from github import Github


class PublicRepoFetcher:
    """Fetch public GitHub repositories without authentication"""
    
    def __init__(self):
        self.github = Github()  # No token for public repos
    
    def parse_repo_url(self, repo_url: str) -> tuple[str, str]:
        """Parse GitHub URL to extract owner and repo name"""
        url_str = str(repo_url)
        
        if "github.com/" in url_str:
            parts = url_str.split("github.com/")[1].split("/")
            if len(parts) >= 2:
                return parts[0], parts[1]
        
        raise ValueError(f"Invalid GitHub URL format: {repo_url}")
    
    async def get_repo_info(self, owner: str, repo_name: str) -> Dict[str, Any]:
        """Get repository metadata"""
        try:
            repo = self.github.get_repo(f"{owner}/{repo_name}")
            
            if repo.private:
                raise HTTPException(
                    status_code=403, 
                    detail="Private repositories not supported in MVP"
                )
            
            return {
                "full_name": repo.full_name,
                "default_branch": repo.default_branch,
                "size_kb": repo.size,
                "language": repo.language,
                "updated_at": repo.updated_at.isoformat(),
                "stars": repo.stargazers_count,
                "description": repo.description or "",
                "is_private": repo.private
            }
            
        except Exception as e:
            if "404" in str(e):
                raise HTTPException(status_code=404, detail="Repository not found")
            raise HTTPException(status_code=500, detail=f"GitHub API error: {e}")
    
    async def download_repo_archive(self, owner: str, repo_name: str, branch: str = None) -> str:
        """Download repository as ZIP and extract to temp directory"""
        
        repo_info = await self.get_repo_info(owner, repo_name)
        if not branch:
            branch = repo_info["default_branch"]
        
        # Download ZIP archive
        archive_url = f"https://github.com/{owner}/{repo_name}/archive/refs/heads/{branch}.zip"
        
        async with httpx.AsyncClient(timeout=300.0, follow_redirects=True) as client:
            response = await client.get(archive_url)
            response.raise_for_status()
        
        # Create temp directory and extract
        temp_dir = tempfile.mkdtemp(prefix=f"repo_{owner}_{repo_name}_")
        zip_path = Path(temp_dir) / "repo.zip"
        
        # Save ZIP file
        with open(zip_path, "wb") as f:
            f.write(response.content)
        
        # Extract ZIP
        with zipfile.ZipFile(zip_path) as zip_file:
            extract_path = Path(temp_dir) / "extracted"
            zip_file.extractall(extract_path)
            
            # GitHub creates folder like "repo-main/"
            repo_folders = list(extract_path.iterdir())
            if repo_folders:
                actual_repo_path = repo_folders[0]
            else:
                actual_repo_path = extract_path
        
        # Remove the ZIP file to save space
        zip_path.unlink()
        
        return str(actual_repo_path)
