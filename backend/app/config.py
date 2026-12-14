"""
Configuration Management
Loads configuration from .env file in project root directory
"""

import os
from dotenv import load_dotenv

# Load .env file from project root
# Path: MiroFish/.env (relative to backend/app/config.py)
project_root_env = os.path.join(os.path.dirname(__file__), '../../.env')

if os.path.exists(project_root_env):
    load_dotenv(project_root_env, override=True)
else:
    # If no .env in root, try to load environment variables (for production)
    load_dotenv(override=True)

# One key for everything: the social simulation engine (CAMEL-AI) reads OPENAI_API_KEY and
# OPENAI_API_BASE_URL; when they are not set, use the LLM ones so users only enter one key.
def apply_one_key():
    for ours, theirs in (('LLM_API_KEY', 'OPENAI_API_KEY'), ('LLM_BASE_URL', 'OPENAI_API_BASE_URL')):
        if os.environ.get(ours) and not os.environ.get(theirs):
            os.environ[theirs] = os.environ[ours]


apply_one_key()


class Config:
    """Flask configuration class"""

    # Flask configuration
    SECRET_KEY = os.environ.get('SECRET_KEY', 'mirofish-secret-key')
    # Off by default: the debug page can run code. Set FLASK_DEBUG=true only while developing.
    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

    # JSON configuration - disable ASCII escaping to display Chinese directly (not as \uXXXX)
    JSON_AS_ASCII = False

    # LLM configuration (unified OpenAI format)
    LLM_API_KEY = os.environ.get('LLM_API_KEY')
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'http://localhost:11434/v1')
    LLM_MODEL_NAME = os.environ.get('LLM_MODEL_NAME', 'qwen2.5:32b')

    # Neo4j configuration
    NEO4J_URI = os.environ.get('NEO4J_URI', 'bolt://localhost:7687')
    NEO4J_USER = os.environ.get('NEO4J_USER', 'neo4j')
    NEO4J_PASSWORD = os.environ.get('NEO4J_PASSWORD', 'mirofish')

    # Embedding configuration
    # EMBEDDING_PROVIDER: "ollama" (local /api/embed) or "openai" (any OpenAI-style /embeddings API).
    EMBEDDING_PROVIDER = os.environ.get('EMBEDDING_PROVIDER', 'ollama').strip().lower()
    _OPENAI_EMBEDDING = EMBEDDING_PROVIDER == 'openai'
    EMBEDDING_MODEL = os.environ.get(
        'EMBEDDING_MODEL', 'text-embedding-3-small' if _OPENAI_EMBEDDING else 'nomic-embed-text')
    EMBEDDING_BASE_URL = os.environ.get(
        'EMBEDDING_BASE_URL',
        os.environ.get('LLM_BASE_URL', 'https://api.openai.com/v1') if _OPENAI_EMBEDDING
        else 'http://localhost:11434')
    EMBEDDING_API_KEY = os.environ.get('EMBEDDING_API_KEY') or os.environ.get('LLM_API_KEY')
    # The Neo4j vector indexes are built for 768 dimensions; OpenAI's text-embedding-3
    # models can shorten their vectors to this size.
    EMBEDDING_DIMENSIONS = int(os.environ.get('EMBEDDING_DIMENSIONS', '768'))

    # File upload configuration
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '../uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'md', 'txt', 'markdown'}

    # Text processing configuration
    DEFAULT_CHUNK_SIZE = 500  # Default chunk size
    DEFAULT_CHUNK_OVERLAP = 50  # Default overlap size

    # OASIS simulation configuration
    OASIS_DEFAULT_MAX_ROUNDS = int(os.environ.get('OASIS_DEFAULT_MAX_ROUNDS', '10'))
    OASIS_SIMULATION_DATA_DIR = os.path.join(os.path.dirname(__file__), '../uploads/simulations')

    # OASIS platform available actions configuration
    OASIS_TWITTER_ACTIONS = [
        'CREATE_POST', 'LIKE_POST', 'REPOST', 'FOLLOW', 'DO_NOTHING', 'QUOTE_POST'
    ]
    OASIS_REDDIT_ACTIONS = [
        'LIKE_POST', 'DISLIKE_POST', 'CREATE_POST', 'CREATE_COMMENT',
        'LIKE_COMMENT', 'DISLIKE_COMMENT', 'SEARCH_POSTS', 'SEARCH_USER',
        'TREND', 'REFRESH', 'DO_NOTHING', 'FOLLOW', 'MUTE'
    ]

    # Report Agent configuration
    REPORT_AGENT_MAX_TOOL_CALLS = int(os.environ.get('REPORT_AGENT_MAX_TOOL_CALLS', '5'))
    REPORT_AGENT_MAX_REFLECTION_ROUNDS = int(os.environ.get('REPORT_AGENT_MAX_REFLECTION_ROUNDS', '2'))
    REPORT_AGENT_TEMPERATURE = float(os.environ.get('REPORT_AGENT_TEMPERATURE', '0.5'))

    @classmethod
    def validate(cls):
        """Validate required configuration"""
        errors = []
        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY not configured (set to any non-empty value, e.g. 'ollama')")
        if not cls.NEO4J_URI:
            errors.append("NEO4J_URI not configured")
        if not cls.NEO4J_PASSWORD:
            errors.append("NEO4J_PASSWORD not configured")
        if cls.EMBEDDING_PROVIDER not in ('ollama', 'openai'):
            errors.append("EMBEDDING_PROVIDER must be 'ollama' or 'openai'")
        if cls.EMBEDDING_PROVIDER == 'openai' and not cls.EMBEDDING_API_KEY:
            errors.append("EMBEDDING_PROVIDER=openai needs EMBEDDING_API_KEY or LLM_API_KEY")
        return errors
