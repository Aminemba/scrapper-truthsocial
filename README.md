# Truth Social Scraper & Viewer

This project provides tools to scrape posts and comments from Truth Social using the `truthbrush` CLI and visualize the data. It is specifically designed to export recent posts from a specific handle (default: `realDonaldTrump`) along with their comments, saving the data in a structured JSON format.

## Features

- **Data Export**: Scrape last N days of posts.
- **Comment Fetching**: Retrieve deep comment trees for each post.
- **JSON Output**: Clean, structured JSON output ready for analysis or frontend display.
- **UI Visualization**: A simple web interface to browse the scraped data.

## Prerequisites

- **Python 3.x**
- **Truthbrush**: The core scraping tool.
  ```bash
  pip install truthbrush
  ```
- **Truth Social Account**: You need a valid account to generate an access token.

## Installation

1. Clone this repository.
2. Install the required Python packages (ensure `truthbrush` is installed via pip).

## Configuration

You must set your Truth Social credentials as environment variables.

**PowerShell Example:**
```powershell
# Authentication (Choose one method)
$env:TRUTHSOCIAL_USERNAME="your_username"
$env:TRUTHSOCIAL_PASSWORD="your_password"
# OR, if you have a token:
$env:TRUTHSOCIAL_TOKEN="Pd92zK_kbn3FIz3tJi2xhGqtBrSBpxryR3thwMXLs2M"

# Recommended Python Encoding Settings (to avoid emoji/unicode errors)
$env:PYTHONUTF8="1"
$env:PYTHONIOENCODING="utf-8"
```

## Usage

### Scraping Data

The main script is `export_last2days_with_comments_v1_4.py`. It wraps `truthbrush` to fetch recent posts and their comments.

**Basic Usage:**

```bash
python .\export_last2days_with_comments_v1_4.py --handle realDonaldTrump --days 2 --max-comments 5000 --out trump_posts_2days.json
```

**Arguments:**

- `--handle`: The Truth Social username to scrape (e.g., `realDonaldTrump`).
- `--days`: Number of past days to fetch posts for (default: 2).
- `--max-comments`: Maximum number of comments to fetch per post.
- `--out`: Output JSON filename.
- `--debug-post-id`: (Optional) Scrape comments for a specific post ID only.

### Direct Truthbrush Commands

You can also run `truthbrush` commands directly for quick debugging:

```powershell
# Get status list
truthbrush statuses realDonaldTrump

# Get comments for a specific status ID
truthbrush comments 115906000981082082 --includeall --onlyfirst 50

# Search for accounts
truthbrush search --searchtype accounts realDonaldTrump
```

### Visualization

The `ui/` directory contains a web interface to view the data.
1. The scraping script generates a JSON file (e.g., `trump_posts_2days.json`).
2. To use this data in the UI, you may need to update `ui/data.js` or configure the UI to load your specific JSON file.

## Output Format

The output is a JSON object containing:

- `handle`: User handle.
- `generated_at_utc`: Timestamp of generation.
- `posts`: List of post objects, each containing:
    - `id`, `created_at`, `url`: Post metadata.
    - `content_text`: The main text of the post.
    - `replies_count`, `reblogs_count`, `favourites_count`: Engagement stats.
    - `comments`: List of comments, where each comment includes:
        - `author_username`, `author_display_name`
        - `content_text` (parsed from HTML)

## Project Structure

- `export_last2days_with_comments_v1_4.py`: Latest version of the main scraping script.
- `ui/`: Web interface folder.
    - `data.js`: Data source for the UI.
- `*.json`: Scraped data output files.
- `scrape_truthsocial.py` / `scrape_truthsocial_comments.py`: Helper or legacy scripts.