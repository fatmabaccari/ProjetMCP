class ConfigurationError(ValueError):
    """Raised when an application setting is invalid."""


class MCPToolError(RuntimeError):
    """Raised when an MCP session or tool call fails."""


class ModelProviderError(RuntimeError):
    """Raised when the configured model provider cannot complete a request."""


class OllamaError(ModelProviderError):
    """Raised when Ollama cannot complete a chat request."""
