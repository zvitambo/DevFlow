import os
import re
import uuid
from typing import List, Optional, Tuple
from dotenv import load_dotenv
import requests
from developer_agents.src.dev_agents.tools.git_tools import add_pull_request_review_comment, extract_owner_repo_number_from_url, get_pull_request, get_pull_request_comments, get_pull_request_files, validate_pr_url
from infrastructure.appsettings import settings
from pymongo import MongoClient
from agents import Agent, function_tool, Runner
from agents.memory import Session
#from ..agents.playground_chat_agent import ChatHistoryManager
# Load environment variables
load_dotenv()


# OpenAI API Key
api_key = settings.openai_api_key
if not api_key:
    print("⚠️ Warning: OPENAI_API_KEY not found")
else:
    print("✓ OpenAI API key loaded successfully")

# MongoDB Configuration
# For Docker Compose setup with authentication
MONGODB_URI = 'mongodb://admin:admin@mongodb:27017/?authSource=admin'
MONGODB_DB = os.getenv('MONGODB_DB', 'pr_reviewer_db')


def initialise_db():
    try:
        mongo_client = MongoClient(MONGODB_URI)
        # Test the connection
        mongo_client.server_info()
        db = mongo_client[MONGODB_DB]
        print(f"✓ Connected to MongoDB at {MONGODB_URI}")
        print(f"✓ Using database: {MONGODB_DB}")
        return db
    except Exception as e:
        print(f"⚠️ Error connecting to MongoDB: {e}")
        print("Please ensure MongoDB is running (docker-compose up -d)")


class ChatHistoryManager:
    """Manages chat history storage in MongoDB."""

    def __init__(self, mongodb_uri: str, db_name: str):
        self.client = MongoClient(mongodb_uri)
        self.db = self.client[db_name]

    def save_message(self, agent_name: str, chat_id: str, message: dict):
        """Append a message to the chat history document."""
        self.db[agent_name].update_one(
            {"_id": chat_id},
            {"$push": {"messages": message}},
            upsert=True,
        )

    def get_history(self, agent_name: str, chat_id: str) -> List:
        """Retrieve the chat history for a specific chat."""
        doc = self.db[agent_name].find_one({"_id": chat_id})
        if not doc or "messages" not in doc:
            return []
        return doc["messages"]

    def clear_history(self, agent_name: str, chat_id: str):
        """Clear the chat history for a specific chat."""
        self.db[agent_name].update_one(
            {"_id": chat_id},
            {"$set": {"messages": []}}
        )

    def pop_message(self, agent_name: str, chat_id: str) -> Optional[dict]:
        """Remove and return the most recent message from the chat history."""
        doc = self.db[agent_name].find_one({"_id": chat_id}, {"messages": 1})
        if not doc or "messages" not in doc or not doc["messages"]:
            return None

        messages = doc["messages"]
        last_msg = messages.pop()

        self.db[agent_name].update_one(
            {"_id": chat_id},
            {"$set": {"messages": messages}}
        )
        return last_msg


print("✅ ChatHistoryManager class defined")



# Initialize the manager
db = initialise_db()
chat_history_manager = ChatHistoryManager(MONGODB_URI,  'pr_reviewer_db')
print("✓ Chat History Manager initialized")

class MongoDBSession(Session):
    """Custom session implementation backed by ChatHistoryManager."""

    def __init__(self, session_id: str, agent_name: str, history_manager: ChatHistoryManager):
        self.session_id = session_id
        self.agent_name = agent_name
        self.history_manager = history_manager

    async def get_items(self, limit: Optional[int] = None) -> List[dict]:
        """Retrieve conversation history for the session."""
        items = self.history_manager.get_history(
            self.agent_name, self.session_id)
        if limit:
            return items[-limit:]
        return items

    async def add_items(self, items: List[dict]) -> None:
        """Store new items for the session."""
        for item in items:
            self.history_manager.save_message(
                self.agent_name, self.session_id, item)

    async def pop_item(self) -> Optional[dict]:
        """Remove and return the most recent item from the session."""
        return self.history_manager.pop_message(self.agent_name, self.session_id)

    async def clear_session(self) -> None:
        """Clear all items for the session."""
        self.history_manager.clear_history(self.agent_name, self.session_id)


# Load the agent's instructions from the prompt file
prompt_file_path = "developer_agents/src/dev_agents/prompts/pull_reviewer_prompt.md"
with open(prompt_file_path, "r", encoding="utf-8") as f:
    agent_instructions = f.read()
print(f"✅ Agent instructions loaded from {prompt_file_path}")

# Create the Pull Reviewer Agent
pull_reviewer_agent = Agent(
    name="Pull Reviewer Agent",
    instructions=agent_instructions,
    model="gpt-5",
    tools=[
        validate_pr_url,
        extract_owner_repo_number_from_url,
        get_pull_request,
        get_pull_request_files,
        get_pull_request_comments,
        add_pull_request_review_comment,
    ],
)

print("✅ Pull Reviewer Agent created")
pr_url = "https: //github.com/zvitambo/DevFlow/pull/1"


async def run_agent():
    # Create a request to review the PR
    request_text = f"Please analyze this pull request and provide a code review: {pr_url}"
    # Create a new chat session
    chat_id = str(uuid.uuid4())

    session = MongoDBSession(chat_id, "PullReviewerAgent", chat_history_manager)
    # Process the request using the agent

    result = await Runner.run(pull_reviewer_agent, request_text, session=session, max_turns=20)
    print(f"Chat ID: {chat_id}")
    print(f"\nResponse:\n{result.final_output}")
