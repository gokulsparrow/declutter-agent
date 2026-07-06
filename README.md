# Declutter Agent

Declutter Agent is an intelligent, agent-driven desktop application designed to automatically scan, analyze, and optimize local file storage. Built using a 6-agent AI pipeline powered by Google's Gemini models, it semantically understands the contents, duplicates, and relevance of files on your hard drive, proposing comprehensive action plans to free up space while strictly enforcing user safety.

## 🚀 Features

- **Semantic AI Classification**: Uses Gemini to understand file context and generate human-readable rationales for why a file should be kept, deleted, or compressed.
- **Smart Duplicate Detection**: Identifies exact cryptographic duplicates as well as visually similar near-duplicate photos.
- **Strict Safety Gates**: No files are ever deleted autonomously. The AI only *proposes* an Action Plan. Deletions are moved to a local Quarantine (`.declutter_trash`) and can be restored for up to 30 days.
- **Preference Learning**: The agent learns from your actions. If you reject deleting `.psd` files, it remembers this rule for future scans.
- **Standalone Desktop App**: Bundled as an Electron app with a packaged PyInstaller backend.

## 🧠 The 6-Agent AI Pipeline Workflow

The core intelligence is broken down into a specialized pipeline of six distinct AI sub-agents to allow for complex reasoning without overwhelming a single LLM context window.

```mermaid
graph TD
    User([User Selects Folder]) --> Scan[Scanner Agent]
    Scan --> Hash[Duplicate Detection Agent]
    
    Hash -->|Metadata & Dup Groups| Class[Classifier Agent]
    
    subgraph "AI Classification & Planning"
        Class -->|Verdict & Rationale| Plan[Planner Agent]
    end
    
    Plan --> UI{User Review Gate}
    
    UI -->|Reject/Modify| Pref[Preference Learning]
    Pref -.->|Learned Rules| Class
    
    UI -->|Approve| Exec[Executor Agent]
    
    subgraph "Safe Execution"
        Exec -->|Quarantine| Trash[(.declutter_trash)]
        Exec -->|Compress| Media[(Optimized Media)]
    end
    
    Exec --> Rep[Reporter Agent]
    Rep --> Dashboard([Final Savings Report])
```

1. **Scanner Agent**: Fast filesystem scanning to extract metadata (size, MIME type) and log files to a local SQLite database.
2. **Duplicate Detection Agent**: Employs exact cryptographic hashing and perceptual image hashing to group identical and similar files.
3. **Classifier Agent**: Evaluates metadata, duplicates, and user preferences. Applies rapid heuristics for standard files (<2MB or system files) to bypass the LLM, and uses Gemini to classify the rest with a verdict (`keep`, `delete`, `review`) and a rationale.
4. **Planner Agent**: Synthesizes the classifications into a structured JSON Action Plan, estimating total space savings.
5. **Executor Agent (Safety Gate)**: A strictly deterministic, non-AI agent that executes the approved plan by compressing media and moving deleted files to the quarantine folder.
6. **Reporter Agent**: Analyzes the execution results to generate a plain-language summary report for the user.

## 🛠️ Detailed Setup Guide

### Prerequisites
- [Node.js](https://nodejs.org/) (for the Electron frontend)
- [Python 3.10+](https://www.python.org/) (for the FastAPI backend)
- [Ollama](https://ollama.com/) (installed locally for AI classification)
- **FFmpeg**: Must be installed and accessible in your system PATH for video compression features.

### 1. Backend Setup

```bash
cd backend
python -m venv .venv

# On Windows:
.venv\Scripts\activate
# On Mac/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Frontend Setup

```bash
cd electron
npm install
```

### 3. Running the App in Development

First, ensure Ollama is running and has the required model (`phi3:mini` or your configured model) pulled.

Then, start the application:

```bash
cd electron
npm start
```
*The Electron app will automatically spawn the development python backend on port 8765.*

### 4. Building for Production

To bundle the Python backend into a standalone executable and package the Electron app:

```bash
# 1. Build the backend executable
cd backend
pyinstaller --clean backend.spec

# 2. Copy the executable to the electron folder
cp dist/backend.exe ../electron/backend.exe

# 3. Package the electron app
cd ../electron
npx electron-packager . "Declutter Agent" --platform=win32 --arch=x64 --out=dist --overwrite --ignore="^/dist.*"
```

## 🔒 Safety First
This application touches your local filesystem. It has been strictly designed so that the AI cannot issue `os.remove()` commands. All deletions are routed through a 30-day quarantine mechanism. Always review the Action Plan carefully before clicking Apply.
