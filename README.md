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
- DDS textures use real DXT1/BC1 compression with a legacy header, matching
  the format the PS4 itself writes (verified byte-for-byte against a file
  pulled from a jailbroken console's `/data/AVATARS/` folder)
- Avatars are rendered round with a circular alpha mask, matching the look
  of PSN's own stock avatars, instead of a plain square
- Upload straight to your PS4 over FTP (GoldHEN's built-in FTP server),
  from the GUI or the CLI, with no separate install/PKG step
- Supports both Local and Offline Activated user types
- All image processing and packaging handled natively in Python
- Robust error handling and user feedback
- Modular, testable codebase

## Setup
1. Install [rye](https://github.com/astral-sh/rye) and run `rye sync` to set up dependencies.
2. Run the app: `python -m pys4_avatar_maker`

## Command-line usage
For headless/scripted use without the Qt GUI:

```bash
# Build a .xavatar next to the source image
python -m pys4_avatar_maker.cli --image kratos.png

# Build and upload straight to the PS4's Avatar Changer folder over FTP
python -m pys4_avatar_maker.cli --image kratos.png --ps4-ip 192.168.2.163

# Whole folder of jpg/png files, uploaded straight to the PS4
python -m pys4_avatar_maker.cli --image-dir ./my_avatars --ps4-ip 192.168.2.163
```

Run `python -m pys4_avatar_maker.cli --help` for all options (FTP port/dir/
credentials, keeping a local copy alongside the FTP upload, offline-activated
packages, etc).

## Project Structure
- `src/` - Main application code (models, services, controllers, UI)
- `tests/` - Pytest-based tests
- `docs/` - Documentation
- `config/` - Configuration files

## License
MIT 