# 🧠 Ciel — The Manas-Class AI Assistant System

> *"Ciel is essentially an omniscient supercomputer with a personality."*
> — Inspired by Ciel from *That Time I Got Reincarnated as a Slime*

---

## Overview

Ciel is a modular, service-oriented AI assistant system designed as a local AI operating system. It processes commands through a strict layered pipeline:

```
Command → Classifier → Executor → Agent → Skill → Result
```

## Phase 1 — Foundation

Phase 1 implements the core pipeline with a single command:

| Command           | What It Does                                           |
|-------------------|--------------------------------------------------------|
| `clean downloads` | Organizes files in your Downloads folder by file type  |

### Supported Command Variations
- `clean downloads`
- `organize downloads`
- `sort files`
- `tidy up downloads`
- `arrange my files`

## Architecture

```
API Request (POST /api/v1/execute)
  ↓
Command Classifier (rule-based keyword matching)
  ↓
Executor (safety check → agent resolution → timeout enforcement)
  ↓
OS Agent (thin wrapper → delegates to skill)
  ↓
File Organizer Skill (atomic: scan → categorize → move files)
  ↓
API Response (structured JSON)
```

### Layer Responsibilities

| Layer      | Does                                      | Does NOT                  |
|-----------|-------------------------------------------|---------------------------|
| **Skill**  | Single atomic action                      | Orchestrate or plan       |
| **Agent**  | Resolve + delegate to skills              | Contain intelligence      |
| **Executor** | Safety + timeout + delegation           | Store state or learn      |
| **Classifier** | Map keywords to intents              | Use ML or LLM            |
| **API**    | HTTP interface, validation                | Business logic            |

## Quick Start

### Prerequisites
- Python 3.11+

### Installation

```bash
# Clone and enter the project
cd Ciel

# Create a virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment
copy .env.example .env
```

### Run the Server

```bash
python main.py
```

Or with uvicorn directly:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Access the API

- **Swagger UI:** http://localhost:8000/docs
- **Health Check:** `GET http://localhost:8000/api/v1/health`

### Execute a Command

```bash
curl -X POST http://localhost:8000/api/v1/execute \
  -H "Content-Type: application/json" \
  -d '{"command": "clean downloads"}'
```

### Run Tests

```bash
pytest tests/ -v
```

## File Categories

The File Organizer sorts files into these categories:

| Category      | Extensions                                      |
|--------------|------------------------------------------------|
| `images`     | .jpg, .png, .gif, .svg, .webp, ...             |
| `documents`  | .pdf, .doc, .txt, .md, .xlsx, .csv, ...        |
| `videos`     | .mp4, .mkv, .avi, .mov, ...                    |
| `audio`      | .mp3, .wav, .flac, .aac, ...                   |
| `archives`   | .zip, .rar, .7z, .tar, ...                     |
| `code`       | .py, .js, .ts, .html, .css, .json, ...         |
| `executables`| .exe, .msi, .bat, .cmd, .ps1                   |
| `other`      | Everything else                                 |

## Future Phases

- **Phase 2:** Planner + Task Decomposition
- **Phase 3:** Parallel/Sequential Execution Engine
- **Phase 4:** Memory System (ChromaDB)
- **Phase 5:** Strategic Orchestrator
- **Phase 6:** Learning + Self-Recovery

---

*Built with discipline. Evolved with purpose.*
