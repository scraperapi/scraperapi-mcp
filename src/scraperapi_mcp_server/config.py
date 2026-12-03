from dotenv import load_dotenv
from pydantic_settings import BaseSettings


load_dotenv()


class ApiKeyEnvVarNotSetError(Exception):
    """Raised when the API key environment variable is not set."""

    pass


class Settings(BaseSettings):
    """ScraperAPI MCP Server settings."""

    API_KEY: str = ""
    API_URL: str = "https://api.scraperapi.com"
    CRAWLER_URL: str = "https://crawler.scraperapi.com"
    AIPARSER_URL: str = "https://aiparser.scraperapi.com"
    SCRAPER_SDK: str = "mcp-server"
    API_TIMEOUT_SECONDS: int = 200
    RATE_LIMIT_MAX_CALLS: int = 10
    RATE_LIMIT_WINDOW_SECONDS: float = 60.0
    IMAGE_SIZE_LIMIT_BYTES: int = (
        700_000  # ~700KB raw → ~933KB base64, stays under 1MB transport limit
    )

    def validate_api_key(self):
        """Validate that API_KEY is set. Call before making API requests."""
        if not self.API_KEY:
            raise ApiKeyEnvVarNotSetError(
                "API_KEY environment variable is not set. Please set it when installing the MCP server. Check the README for more information."
            )


settings = Settings()
