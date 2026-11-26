<!-- unleashedapi -->
<p align="center">
  <a href="https://unleashedapi.com/?utm_source=github&utm_medium=readme&utm_campaign=stonedmodder&utm_content=pyS4-Avatar-Maker">
    <img src="https://raw.githubusercontent.com/StonedModder/unleashedapi/main/assets/banner.png" alt="UnleashedAPI — uncensored OpenAI-compatible AI API. Free to start." width="100%">
  </a><br>
  <a href="https://unleashedapi.com/?utm_source=github&utm_medium=readme&utm_campaign=stonedmodder&utm_content=pyS4-Avatar-Maker"><strong>UnleashedAPI</strong></a> — uncensored OpenAI-compatible models. Free to start, no prompt logging.
</p>

# pyS4 Avatar Maker

A modern, Python fork of the PS4-Xplorer Avatar Maker, built with PyQt.

## Features
- Select and preview a PNG/JPG avatar image
- Export avatar package in .xavatar (ZIP) format with all required DDS/PNG sizes
- Supports both Local and Offline Activated user types
- All image processing and packaging handled natively in Python
- Robust error handling and user feedback
- Modular, testable codebase

## Setup
1. Install [rye](https://github.com/astral-sh/rye) and run `rye sync` to set up dependencies.
2. Run the app: `python -m pys4_avatar_maker`

## Project Structure
- `src/` - Main application code (models, services, controllers, UI)
- `tests/` - Pytest-based tests
- `docs/` - Documentation
- `config/` - Configuration files

## License
MIT 