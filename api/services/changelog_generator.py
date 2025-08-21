"""Changelog generation service using GitHub API and RAG"""

import os
from datetime import datetime
from typing import Dict, Any
from fastapi import HTTPException
from github import Github

from models.requests import ChangelogRequest


class ChangelogGenerator:
    """Generate changelogs using GitHub API and optional RAG context"""
    
    def __init__(self, embedder, vector_store):
        self.embedder = embedder
        self.vector_store = vector_store
        
        # Initialize GitHub client with token if available
        github_token = os.getenv("GITHUB_TOKEN")
        self.github_client = Github(github_token) if github_token else Github()
    
    async def generate_changelog(self, request: ChangelogRequest) -> Dict[str, Any]:
        """Core changelog generation logic"""
        
        # Step 1: Validate repo exists in vector store (only if using RAG)
        if request.use_rag:
            try:
                chunks = self.vector_store.collection.get(
                    where={"repo_id": request.repo_id},
                    limit=1
                )
                if not chunks["ids"]:
                    raise HTTPException(
                        status_code=404, 
                        detail=f"Repository {request.repo_id} not found. Please process it first."
                    )
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Error checking repository: {str(e)}")
        
        # Step 2: Fetch commits from GitHub API
        try:
            repo = self.github_client.get_repo(request.repo_id)
            
            # Parse date strings
            since_date = datetime.fromisoformat(request.since.replace('Z', '+00:00'))
            until_date = datetime.fromisoformat(request.until.replace('Z', '+00:00')) if request.until else datetime.now()
            
            # Get commits in timeframe
            commits = list(repo.get_commits(since=since_date, until=until_date))
            
            # Limit commits if necessary 
            if len(commits) > request.max_commits:
                commits = commits[:request.max_commits]
                
            if not commits:
                return {
                    "changelog": f"No commits found between {request.since} and {request.until or 'now'}",
                    "commit_count": 0,
                    "timeframe": f"{request.since} to {request.until or 'now'}"
                }
                
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error fetching commits from GitHub: {str(e)}")
        
        # Step 3: Process each commit and gather context
        changelog_entries = []
        
        for commit in commits:
            try:
                commit_data = await self._process_commit(commit, request)
                changelog_entries.append(commit_data)
            except Exception as e:
                print(f"Warning: Error processing commit {commit.sha}: {e}")
                continue
        
        # Step 4: Generate changelog with GPT-4
        try:
            changelog = await self._generate_with_ai(request, changelog_entries)
            
            return {
                "changelog": changelog["content"],
                "commit_count": len(changelog_entries),
                "timeframe": f"{request.since} to {request.until or 'now'}",
                "style": request.style,
                "repo_id": request.repo_id,
                "used_rag": request.use_rag,
                "prompt_file": changelog["prompt_file"]
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error generating changelog with AI: {str(e)}")
    
    async def _process_commit(self, commit, request: ChangelogRequest) -> Dict[str, Any]:
        """Process a single commit and gather RAG context if enabled"""
        
        # Get commit details
        commit_data = {
            "sha": commit.sha[:8],
            "message": commit.commit.message.strip(),
            "author": commit.commit.author.name,
            "date": commit.commit.author.date.isoformat(),
            "files_changed": [f.filename for f in commit.files] if commit.files else []
        }
        
        # Get the full commit diff as unified text
        if commit.files:
            try:
                # Get the entire commit diff as one unified text body
                full_diff = ""
                total_additions = 0
                total_deletions = 0
                
                for file in commit.files:
                    if file.patch:
                        full_diff += file.patch + "\n"
                        total_additions += file.additions
                        total_deletions += file.deletions
                
                if full_diff.strip():
                    # Clean diff content for RAG but preserve file context
                    cleaned_diff = self._clean_diff_content(full_diff)
                    
                    # Store diff summary for prompt (no truncation for GPT-4.1)
                    commit_data["diff_summary"] = {
                        "additions": total_additions,
                        "deletions": total_deletions,
                        "files_count": commit.files.totalCount,  # Use totalCount for PaginatedList
                        "content": cleaned_diff  # Full diff content for GPT-4.1
                    }
                    
                    # Use cleaned diff content to find semantically related chunks (only if RAG enabled)
                    if request.use_rag and cleaned_diff:
                        commit_data["context"] = await self._get_rag_context(cleaned_diff, request.repo_id)
                    else:
                        commit_data["context"] = []
                else:
                    commit_data["diff_summary"] = None
                    commit_data["context"] = []
            except Exception as e:
                commit_data["diff_summary"] = None
                commit_data["context"] = []
                print(f"Warning: Could not get diff for commit {commit.sha}: {e}")
        else:
            commit_data["diff_summary"] = None
            commit_data["context"] = []
        
        return commit_data
    
    def _clean_diff_content(self, full_diff: str) -> str:
        """Clean and format diff content for better RAG matching"""
        cleaned_diff_lines = []
        current_file = None
        
        for line in full_diff.split('\n'):
            if line.startswith('diff --git'):
                # Extract filename from git diff header
                parts = line.split()
                if len(parts) >= 4:
                    current_file = parts[3].replace('b/', '')  # Remove b/ prefix
                    cleaned_diff_lines.append(f"File: {current_file}")
            elif line.startswith('+++') and current_file:
                # Skip +++ header but keep file context
                continue
            elif line.startswith('---'):
                # Skip --- header
                continue
            elif line.startswith('@@'):
                # Keep line number context but clean it up
                cleaned_diff_lines.append(f"Section: {line}")
            elif line.startswith('+') and not line.startswith('+++'):
                cleaned_diff_lines.append(f"Added: {line[1:].strip()}")
            elif line.startswith('-') and not line.startswith('---'):
                cleaned_diff_lines.append(f"Removed: {line[1:].strip()}")
            elif line.strip() and not line.startswith(('index ', 'Binary file')):
                cleaned_diff_lines.append(f"Context: {line.strip()}")
        
        return '\n'.join(cleaned_diff_lines).strip()
    
    async def _get_rag_context(self, cleaned_diff: str, repo_id: str) -> list:
        """Get RAG context for a diff using vector similarity search"""
        try:
            # Generate embedding using the same OpenAI model used for storage
            query_text = cleaned_diff[:4000]  # Increased query text for better RAG matching
            embedding_response = self.embedder.client.embeddings.create(
                model=self.embedder.model,
                input=[query_text]
            )
            query_embedding = embedding_response.data[0].embedding
            
            related_chunks = self.vector_store.collection.query(
                query_embeddings=[query_embedding],  # Use OpenAI embedding
                where={"repo_id": repo_id},
                n_results=3  # Increased to 3 for more context
            )
            
            if related_chunks["documents"] and related_chunks["documents"][0]:
                # Take first 3 chunks and limit each to 300 chars for better context
                raw_chunks = related_chunks["documents"][0][:3]
                return [chunk[:300] + "..." if len(chunk) > 300 else chunk for chunk in raw_chunks]
            else:
                return []
        except Exception as e:
            print(f"Warning: Could not get RAG context: {e}")
            return []
    
    async def _generate_with_ai(self, request: ChangelogRequest, changelog_entries: list) -> Dict[str, Any]:
        """Generate changelog using AI with the prepared context"""
        
        # Prepare prompt based on style
        style_prompts = {
            "technical": "Generate a detailed technical changelog for developers, focusing on code changes, API modifications, and implementation details.",
            "executive": "Generate an executive summary changelog focusing on business impact, new features, and major improvements.",
            "release_notes": "Generate user-friendly release notes focusing on new features, bug fixes, and improvements that affect end users."
        }
        
        style_prompt = style_prompts.get(request.style, style_prompts["technical"])
        
        # Add RAG context indicator to the prompt
        rag_indicator = " using RAG-enhanced context" if request.use_rag else " using diff analysis only"
        
        # Build the main prompt
        prompt = f"""
{style_prompt}{rag_indicator}

Repository: {request.repo_id}
Timeframe: {request.since} to {request.until or 'now'}
Total commits: {len(changelog_entries)}
RAG Enhanced: {'Yes' if request.use_rag else 'No'}

COMMIT DETAILS:
"""
        
        for entry in changelog_entries:
            prompt += f"""
Commit {entry['sha']} by {entry['author']} on {entry['date']}:
Message: {entry['message']}
Files changed: {', '.join(entry['files_changed'][:5])}
"""
            # Include full diff information
            if entry['diff_summary']:
                diff = entry['diff_summary']
                prompt += f"Changes: +{diff['additions']} -{diff['deletions']} lines across {diff['files_count']} files\n"
                prompt += f"Full diff:\n{diff['content']}\n"
            
            # Include RAG context from semantically similar code (only if RAG enabled)
            if request.use_rag and entry['context']:
                prompt += f"Related code context: {' | '.join(entry['context'])}...\n"
            prompt += "\n"
        
        prompt += """
Generate a well-structured changelog that explains:
1. What changed and why
2. The impact of each change
3. Any breaking changes or important notes
4. Group related commits together when appropriate

Format as markdown with clear sections.
"""
        
        # Save prompt to file for debugging
        prompt_filename = f"changelog_prompt_{request.repo_id.replace('/', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{'rag' if request.use_rag else 'norag'}.txt"
        with open(prompt_filename, 'w', encoding='utf-8') as f:
            f.write(prompt)
        print(f"💾 Saved prompt to: {prompt_filename}")
        
        # Call OpenAI API
        print(f"🔍 Attempting to use model: gpt-4.1")
        print(f"📏 Prompt length: ~{len(prompt)} characters")
        response = self.embedder.client.chat.completions.create(
            model="gpt-4.1",  # Try GPT-4.1 with larger context window
            messages=[
                {"role": "system", "content": "You are an expert technical writer who creates clear, informative changelogs from git commit data and code context."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=4000,  # Increased for GPT-4.1's larger context
            temperature=0.3
        )
        
        return {
            "content": response.choices[0].message.content,
            "prompt_file": prompt_filename
        }
