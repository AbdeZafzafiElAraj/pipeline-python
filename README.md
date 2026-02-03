# EdTech Content Automation Pipeline

## Project Overview
This project is an automated ETL (Extract, Transform, Load) pipeline designed to modernize educational content. It extracts legacy data from **FileMaker**, processes it using **Python**, enhances missing information using **OpenAI (GPT-4o)**, and synthesizes high-fidelity audio using **Google Cloud TTS**.

The output is a fully interactive web module (`content.js`, `audio.mp3`, `vtt.js`) ready for deployment on LMS platforms.

## Architecture
1. **Extraction:** Connects to FileMaker API to retrieve raw questions/answers.
2. **Sanitization:** Logic layer to clean LaTeX formulas and normalize Catalan characters.
3. **AI Enhancement:** Detects empty explanations and generates pedagogical content using LLMs.
4. **Validation:** SSML validation layer to prevent malformed requests to Google Cloud.
5. **Synthesis:** Generates synchronized Audio and VTT subtitles.

## Tech Stack
* **Language:** Python 3.9
* **AI/ML:** OpenAI API, Google Cloud Text-to-Speech (Neural2)
* **DevOps:** Docker, Pytest
* **Frontend:** Alpine.js (for the interactive player)

## How to Run

### Option 1: Local Execution
```bash
# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/

# Run pipeline
python main.py