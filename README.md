# Autodoc

AI-powered automatic documentation generator for code repositories.

## Installation

```bash
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install autodoc
uv pip install -e .
```

## Quick Start

```bash
# Generate documentation for a repository
uv run autodoc generate /path/to/repo --output ./docs

# Specify a different model (default: gpt-4o)
uv run autodoc generate /path/to/repo --output ./docs --model gpt-4o

# Enable verbose output
uv run autodoc generate /path/to/repo --output ./docs --verbose
```

## Environment Variables

Set your OpenAI API key:

```bash
export OPENAI_API_KEY="your-api-key-here"
```

## Output

Autodoc generates:
- **README.md** - High-level repository overview
- **docs/index.md** - Documentation navigation and summary
- **docs/modules/** - Detailed documentation for each module

## Requirements

- Python 3.11+
- OpenAI API key
