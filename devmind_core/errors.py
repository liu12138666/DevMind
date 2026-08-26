"""Domain errors exposed by the deterministic core and CLI."""


class DevMindError(Exception):
    """Base class for expected, user-actionable DevMind failures."""


class ConfigError(DevMindError):
    """Raised for missing or invalid global configuration."""


class VaultError(DevMindError):
    """Raised when a Vault path or layout is unsafe or invalid."""


class FrontmatterError(DevMindError):
    """Raised when canonical Markdown frontmatter cannot be parsed."""


class RegistryError(DevMindError):
    """Raised when canonical assets cannot be indexed safely."""
