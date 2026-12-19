import requests
from infrastructure.appsettings import settings
from agents import function_tool


GITHUB_API_URL = "https://api.github.com"


def github_headers():
    """Return headers for GitHub API requests"""
    return {
        "Authorization": f"token {settings.github_token}",
        "Accept": "application/vnd.github.v3+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }


@function_tool
def validate_pr_url(pr_url: str) -> bool:
    """Validates if the provided URL is a valid GitHub pull request URL.

    Args:
        pr_url (str): The URL of the pull request

    Returns:
        bool: True if valid, False otherwise
    """
    print(f"🔧 TOOL CALLED: validate_pr_url")
    print(f"   INPUT: pr_url = {pr_url}")

    pattern = r"^https:\/\/github\.com\/[^\/]+\/[^\/]+\/pull\/\d+\/?$"
    result = bool(re.match(pattern, pr_url))

    print(f"   OUTPUT: {result}")
    return result


@function_tool
def extract_owner_repo_number_from_url(pr_url: str) -> tuple[str, str, str]:
    """Extracts owner, repo, and pull request number from a GitHub pull request URL.
    Example:
        URL: https://github.com/owner/repo/pull/123
        Returns: ("owner", "repo", "123")

    Args:
        pr_url (str): The URL of the pull request
        
    Returns:
        Tuple[str, str, str]: (owner, repo, number)
    """
    print(f"🔧 TOOL CALLED: extract_owner_repo_number_from_url")
    print(f"   INPUT: pr_url = {pr_url}")

    try:
        parts = pr_url.rstrip('/').split('/')
        owner = parts[-4]
        repo = parts[-3]
        number = parts[-1]
        result = (owner, repo, number)
        print(f"   OUTPUT: owner={owner}, repo={repo}, number={number}")
        return result
    except (IndexError, ValueError) as e:
        error_msg = "Invalid pull request URL format."
        print(f"   ERROR: {error_msg}")
        raise ValueError(error_msg)


@function_tool
def get_pull_request(owner: str, repo: str, number: str) -> dict:
    """Fetches details of a pull request.

    Args:
        owner (str): The owner of the repository
        repo (str): The name of the repository
        number (str): The pull request number

    Returns:
        dict: Pull request details including title, description, state, etc.
    """
    print(f"🔧 TOOL CALLED: get_pull_request")
    print(f"   INPUT: owner={owner}, repo={repo}, number={number}")

    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}"
    resp = requests.get(url, headers=github_headers())
    resp.raise_for_status()

    pr_data = resp.json()
    print(f"   OUTPUT: PR #{number} - {pr_data.get('title', 'N/A')}")
    return pr_data


@function_tool
def get_pull_request_files(owner: str, repo: str, number: str, file_extensions: list[str] = [".py"]) -> dict:
    """Lists files changed in a pull request.

    Args:
        owner (str): The owner of the repository
        repo (str): The name of the repository
        number (str): The pull request number
        file_extensions (list, optional): List of file extensions to filter by (e.g., [".py"])

    Returns:
        dict: List of changed files with their patches
    """
    print(f"🔧 TOOL CALLED: get_pull_request_files")
    print(
        f"   INPUT: owner={owner}, repo={repo}, number={number}, extensions={file_extensions}")

    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}/files"
    resp = requests.get(url, headers=github_headers())
    resp.raise_for_status()
    all_files = resp.json()

    if file_extensions:
        filtered_files = [
            f for f in all_files
            if any(f.get("filename", "").endswith(ext) for ext in file_extensions)
        ]
    else:
        filtered_files = all_files

    print(f"   OUTPUT: Found {len(filtered_files)} files")
    return {"files": filtered_files}


@function_tool
def get_pull_request_comments(owner: str, repo: str, number: str) -> dict:
    """Retrieves all comments for a pull request.

    Args:
        owner (str): The owner of the repository
        repo (str): The name of the repository
        number (str): The pull request number

    Returns:
        dict: List of comments
    """
    print(f"🔧 TOOL CALLED: get_pull_request_comments")
    print(f"   INPUT: owner={owner}, repo={repo}, number={number}")

    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}/comments"
    resp = requests.get(url, headers=github_headers())
    resp.raise_for_status()

    comments = resp.json()
    print(f"   OUTPUT: Found {len(comments)} comments")
    return {"comments": comments}


@function_tool
def add_pull_request_review_comment(
    owner: str,
    repo: str,
    number: str,
    file_path: str,
    line_number: int,
    comment: str,
    in_reply_to: str = None
) -> dict:
    """Adds a review comment to a pull request.
    
    Args:
        owner (str): The owner of the repository
        repo (str): The name of the repository
        number (str): The pull request number
        file_path (str): Path to the file to comment on
        line_number (int): Line number to comment on
        comment (str): The comment text
        in_reply_to (str, optional): Comment ID to reply to
        
    Returns:
        dict: The created comment
    """
    print(f"🔧 TOOL CALLED: add_pull_request_review_comment")
    print(
        f"   INPUT: file={file_path}, line={line_number}, reply_to={in_reply_to}")

    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}/comments"

    if in_reply_to:
        data = {"body": comment, "in_reply_to": int(in_reply_to)}
    else:
        # Fetch the latest commit SHA for the PR
        pr_url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/pulls/{number}"
        pr_resp = requests.get(pr_url, headers=github_headers())
        pr_resp.raise_for_status()
        commit_id = pr_resp.json()["head"]["sha"]

        data = {
            "body": comment,
            "commit_id": commit_id,
            "path": file_path,
            "line": line_number,
            "side": "RIGHT",
        }

    resp = requests.post(url, headers=github_headers(), json=data)
    resp.raise_for_status()

    print(f"   OUTPUT: Comment added successfully")
    return resp.json()


print("✓ GitHub PR tools defined successfully")
