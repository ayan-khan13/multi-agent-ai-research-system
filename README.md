# DeepTrace AI – Multi-Agent AI Research System

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-red)
![LangChain](https://img.shields.io/badge/LangChain-Agents-green)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4.1-black)
![Tavily](https://img.shields.io/badge/Tavily-Web%20Search-orange)

DeepTrace AI turns a research question into a structured report. It searches the web, reads a selected source in depth, writes a report, and reviews the draft for gaps. You can inspect the evidence behind the report and see where the critic recommends further research.

![DeepTrace AI workspace with the question editor, interactive 3D agent sphere, and suggested topics](docs/deeptrace.png)

---

## 🚀 Features

- 🔍 Web search with source links and snippets
- 📖 Automated page selection and text extraction
- 📝 Markdown reports with numbered citations where sources are available
- 🧠 A separate critique of the report's claims and reasoning
- 🪐 Interactive 3D visualization of the four research roles
- 🗂️ Session history, editable topic suggestions, and report downloads
- 💻 Streamlit interface, command-line access, and a reusable Python function

---

## 🛠️ Tech Stack

| Technology | Purpose |
| --- | --- |
| Python 3.11 | Application and pipeline |
| Streamlit | Research workspace and session state |
| JavaScript and Canvas | Interactive 3D particle visualization |
| LangChain | Tool-calling agents and prompt chains |
| OpenAI | Language model for all four stages |
| Tavily | Web search |
| Requests and Beautiful Soup | Page retrieval and HTML text extraction |
| Python Dotenv | Local configuration |
| Pyright | Static type checking |

---

## 🧠 System Architecture

```mermaid
flowchart TD
    A[Research question] --> B[Search agent]
    B <-->|Web search| T[Tavily]
    B --> S[Search summary]
    S --> R[Reader agent]
    R <-->|Page extraction| W[Requests and Beautiful Soup]
    R --> N[Reader notes]
    A --> D[Writer chain]
    S --> D
    N --> D
    D --> P[Markdown report]
    P --> C[Critic chain]
    C --> F[Review feedback]
    S --> O[Research results]
    N --> O
    P --> O
    F --> O
```

## ⚙️ How It Works

### 1. Search

The search agent calls the `web_search` tool. Tavily returns up to five results per search, each with a title, URL, and snippet of up to 300 characters. The agent summarizes the findings and preserves source URLs.

### 2. Read

The reader receives the first 800 characters of the search summary and selects a relevant URL. The `scrape_url` tool removes scripts, styles, navigation, and footers, then returns up to 3,000 characters of page text. The reader uses that text to prepare notes.

### 3. Write

The writer receives the original question, search summary, and reader notes. Its prompt asks for a structured report, numbered citations, and an explanation of any gaps in the evidence.

### 4. Review

The critic examines the draft for unsupported claims, missing context, and weaknesses in the reasoning. It receives the report alone. Its feedback appears in the **Review** tab, and the original draft is available for download.

---

## 📁 Project Structure

```text
multi-agent-ai-research-system/
├── app2.py                # DeepTrace AI interface
├── pipeline.py            # Research orchestration and CLI
├── agents.py              # Model, agents, and prompts
├── tools.py               # Search and page extraction
├── deeptrace-topics.png   # Nine topic illustrations
├── docs/
│   └── deeptrace.png      # Workspace screenshot
├── requirements.txt        # Python dependencies
├── pyrightconfig.json     # Type checker configuration
├── .gitignore             # Local files excluded from Git
└── README.md
```

---

## 💻 Installation and Setup

**Prerequisites** — Python 3.11, Git, internet access, and API keys from [OpenAI](https://platform.openai.com/api-keys) and [Tavily](https://app.tavily.com/).

### Step 1 – Clone the repository

```bash
git clone https://github.com/ayan-khan13/multi-agent-ai-research-system.git
cd multi-agent-ai-research-system
```

### Step 2 – Create and activate a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux or macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3 – Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4 – Configure the model and API keys

Create a local `.env` file in the project root using the following placeholders. Keep your keys private. Each research run uses your API accounts and may incur charges.

```dotenv
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-4.1
TAVILY_API_KEY=your_tavily_key
```

### Step 5 – Run DeepTrace AI

```bash
python -m streamlit run app2.py
```

Open the local URL printed in the terminal, usually [http://localhost:8501](http://localhost:8501).

---

## 📖 Usage

1. Enter a question or select a suggested topic. Use **Shuffle** to see more topics.
2. Select **Start research** to run the pipeline.
3. Open **Report** and **Review** to read the findings and critique.
4. Check **Search results** and **Reader notes** against the cited pages.
5. Use **History** to revisit completed runs during the session. Select **Download report** to save a Markdown copy.

Select an agent around the sphere to see its role. Drag the sphere or use the arrow keys to rotate it. Press Space while it has focus to pause or resume rotation.

## 💬 Example Questions

- How do geopolitical conflicts affect global stock markets?
- What does the evidence say about AI tutors in classrooms?
- What are the most promising alternatives to lithium batteries?

## 🐍 Command Line and Python

Run the pipeline in a terminal to see each stage's output as it finishes.

```bash
python pipeline.py
```

To use the pipeline in another Python program, import the research function. It returns a dictionary with `search_results`, `scraped_content`, `report`, and `feedback`.

```python
from pipeline import run_research_pipeline

result = run_research_pipeline("How close are we to commercial fusion power?")
print(result["report"])
print(result["feedback"])
```

---

## 👨‍💻 Author

**Mohammad Ayan Khan** · [GitHub](https://github.com/ayan-khan13) · [LinkedIn](https://www.linkedin.com/in/ayan-khan-45439043b/)
