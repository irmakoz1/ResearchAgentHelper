Initially a repo developed for devops & LLM course, however will develop further with time. A python package will come in the future with a full evaluation framework.
```

▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄
▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄
 ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄




  ▄▄▄▄                                             ▄▄▄▄   ▄▄▄▄▄
▄██▀▀██▄                    ██   ▀▀              ▄██▀▀██▄  ███
███  ███ ▄████ ▄█▀█▄ ████▄ ▀██▀▀ ██  ▄████       ███  ███  ███
███▀▀███ ██ ██ ██▄█▀ ██ ██  ██   ██  ██          ███▀▀███  ███
███  ███ ▀████ ▀█▄▄▄ ██ ██  ██   ██▄ ▀████       ███  ███ ▄███▄
            ██
          ▀▀▀

▄▄▄▄▄▄▄                                       ▄▄
███▀▀███▄                                     ██
███▄▄███▀ ▄█▀█▄ ▄█▀▀▀ ▄█▀█▄  ▀▀█▄ ████▄ ▄████ ████▄ ▄█▀█▄ ████▄
███▀▀██▄  ██▄█▀ ▀███▄ ██▄█▀ ▄█▀██ ██ ▀▀ ██    ██ ██ ██▄█▀ ██ ▀▀
███  ▀███ ▀█▄▄▄ ▄▄▄█▀ ▀█▄▄▄ ▀█▄██ ██    ▀████ ██ ██ ▀█▄▄▄ ██


▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄ ▄
▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄ ▄███▄
▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄ ▄▀█▀▄


```

<p align="center">
  <img alt="Python 3.11" src="https://img.shields.io/badge/python-3.11-blue?logo=python&logoColor=white">
  <img alt="Ollama" src="https://img.shields.io/badge/Ollama-Installed-green">
  <img alt="pdflatex" src="https://img.shields.io/badge/pdflatex-Installed-orange">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-blue">
  <img alt="Build Status" src="https://img.shields.io/badge/build-passing-brightgreen">
</p>

## Introduction

**Agentic AI Researcher** is a fully agent-based system that automates the **research → synthesis → document deployment** pipeline using **local LLMs**, tool-calling agents, and **human-in-the-loop control**.

The system workflow:

1. Refines research questions
2. Retrieves & reads arXiv papers using the **arxiv-mcp-server** tools
3. Produces a structured literature review
4. Injects the review into a **LaTeX academic template**
5. Compiles the final PDF

All LLMs run **locally via Ollama**, making the system **private, personalized, auditable, and reproducible**.

---

##  Architectural Design

| Layer                   | Role                             | Examples                  |
| ----------------------- | -------------------------------- | ------------------------- |
| **Orchestration Layer** | Decision-making & flow control   | OrchestratorAgent         |
| **Agent Layer**         | Cognitive & generative reasoning | ResearchAgent, DraftAgent |
| **Tool / Infra Layer**  | Deterministic execution          | MCP servers, pdflatex, Ollama |

---

##  Agents

| Agent Name            | Type             | Responsibility                                | Key Capabilities                                  |
| --------------------- | ---------------- | --------------------------------------------- | ------------------------------------------------- |
| **OrchestratorAgent** | Meta-Agent       | Controls global workflow & user interaction  | Intent detection, tool routing, approval handling |
| **ResearchAgent**     | Cognitive Agent  | End-to-end research pipeline                  | Query analysis, retrieval, drafting               |
| **RewriterAgent**     | Reasoning Agent  | Refines research questions                    | Formalization, arXiv query optimization           |
| **RetrievalAgent**    | Tool Agent       | Retrieves academic papers                     | arXiv search, paper download                      |
| **DraftAgent**        | Generative Agent | Produces literature review                    | Chunking, summarization, citation merging         |
| **DeploymentAgent**   | Execution Agent  | Produces final academic output                | LaTeX generation, PDF compilation                 |

---

##  Tools & Infrastructure

| Component            | Category      | Description                                     |
| -------------------- | ------------- | ----------------------------------------------- |
| **FastMCP**          | Tool Server   | Exposes structured tools to agents             |
| **arXiv MCP Server** | Retrieval     | Search, download, and read arXiv papers       |
| **LaTeX MCP Server** | Document Ops  | Insert literature, compile PDF, clean aux files |
| **Ollama**           | LLM Runtime   | Local inference for all LLM calls             |
| **LangChain-Ollama** | LLM Interface | Structured LLM invocation                     |
| **pdflatex**         | Compiler      | Converts LaTeX into academic PDFs             |
| **uvicorn**          | Server        | Runs MCP streamable servers                    |
| **Jinja2**           | Templating    | Prompt and document template rendering        |

---

##  Setup Instructions

###  Prerequisites

- **Python 3.11+**
- **Ollama CLI** installed and logged in
  
--> https://ollama.com/download
  
- **pdflatex** in system PATH (Windows: MiKTeX / TeX Live)
- Navigate to project:

```bash
cd your_path/devops_llms
set PYTHONPATH=%CD%
```

**Verify**

```bash
python --version
ollama version
pdflatex --version
```


### Environment Setup:


```bash
        python -m venv venv

        source venv/bin/activate   # macOS/Linux

        venv\Scripts\activate      # Windows
```


### Clone or download the repo in the env.
- Be sure you are in the working directory with the virtual env or conda env.

```bash
git clone https://github.com/f1atvoluntastua/devops_llms
```

### Install dependencies:

```bash

        pip install ollama
        pip install -r requirements.txt
```

###  Pull the Models:

```bash

        ollama pull qwen3:0.6b
        ollama pull qwen:1.8b
        ollama pull qwen3:1.7b
        ollama list
```
    Adjust context length depending on RAM (or in Ollama UI)

```bash

        $env:OLLAMA_CONTEXT_LENGTH=8000
```


###  Running the System:
```bash

        python chat.py
```


###  Testing:
(Not working right now- you can skip this step)
```bash

        cd devops_llms
        set PYTHONPATH=%CD%
        pytest tests -v --asyncio-mode=auto --cov=agents --cov-report=term-missing

```

### Workflow:

    - Enter your preference (summary,deployment or both)

    - Enter a research question

    - Approve or reject rewritten query

    - Approve or edit draft

    - Draft saved to summaries.

    - Type the document type you want.

    - Type the summary file "sample.txt". This should exist in the /summaries folder.

    - Receive .tex and .pdf output

### Outputs:

    Downloaded papers:

        - arxiv_storage/

    Literature summaries:

        - summaries/

    Final LaTeX & PDF:

        - output/


### Limitations:

- LLM hallucinations remain possible

- arXiv metadata quality varies

- PDF compilation depends on system LaTeX install and llm output.

- No citation ranking or impact scoring yet

- Single-user workflow (no multi-session support)


###  Issues:

- Rewrite agent was looping recursively. Now fixed as user input after rejection is final.

- Research summary takes ~7 minutes for 6 papers. This should be further optimized while keeping the summary quality.

- Unittest module while served us in the development, does not correspond to the final project phase. The test script should be updated with full coverage.

- Sometimes depending on the LLM output, pdf file is not generated. Need to find a way to automatize the llms evaluation and correction. Probably pass through another LLM (Orchestrator) for evaluation of output.

- LLM prompt for the latex output should be more clear, longer and more detailed to prevent hallucinations.

- Switch DeploymentAgent input collection to more automatised version in OrchestratorAgent.

- Latex template saves even though user does not approve at all. No verification before saving, it is after. This should be fixed.

### Future Improvements:

- Addition of other sources like PubMed etc.
  
- Citation analysis / ranker agent

- Multi-document deployment

- GUI / Web interface for chat

- Multi-user option

- LLM model upgrade

- CI/CD pipeline for Git.



**Project Structure:**

```
📦devops_llms
 ┣ 📂.git
 ┣ 📂agents                #all agents
 ┃ ┣ 📂research_agent_modules        #agents accessed by research agent
 ┃ ┃ ┣ 📜agents_retrieval.py
 ┃ ┃ ┣ 📜typesmodels.py
 ┃ ┃ ┗ 📜__init__.py
 ┃ ┣ 📜deployment_agent.py
 ┃ ┣ 📜researchagent.py
 ┃ ┗ 📜__init__.py
 ┣ 📂arxiv-mcp-server        #python package with little changes
 ┃ ┣ 📂arxiv_storage
 ┃ ┃ ┣ 📜2409.18827v1.md
 ┃ ┃ ┣ 📜2409.18827v1.pdf
 ┃ ┃ ┣ 📜2410.12096v1.md
 ┃ ┃ ┣ 📜2410.12096v1.pdf
 ┃ ┃ ┣ 📜2509.16679v1.md
 ┃ ┃ ┗ 📜2509.16679v1.pdf
 ┃ ┣ 📂src
 ┃ ┃ ┗ 📂arxiv_mcp_server
 ┃ ┃ ┃ ┣ 📂prompts
 ┃ ┃ ┃ ┣ 📂resources
 ┃ ┃ ┃ ┣ 📂tools
 ┃ ┃ ┃ ┃ ┣ 📜download.py
 ┃ ┃ ┃ ┃ ┣ 📜list_papers.py
 ┃ ┃ ┃ ┃ ┣ 📜read_paper.py
 ┃ ┃ ┃ ┃ ┣ 📜search.py
 ┃ ┃ ┃ ┃ ┗ 📜__init__.py
 ┃ ┣ 📂tests
 ┃ ┃ ┣ 📂tools
 ┣ 📂core                # Agentic Researcher singleton llm and orchestrator with fallback scripts
 ┃ ┣ 📜llm.py
 ┃ ┣ 📜orchestrator_fallaback.py
 ┃ ┣ 📜orchestrator_fallback2.py
 ┃ ┣ 📜orchestrator_main.py
 ┃ ┗ 📜__init__.py
 ┣ 📂infra                 # MCP Servers
 ┃ ┣ 📜mcp_research_Server.py
 ┃ ┣ 📜mcp_wrapper.py
 ┃ ┣ 📜server_deployment_MCP.py
 ┃ ┗ 📜__init__.py
 ┣ 📂output                 # laTeX output.
 ┃ ┣ 📜master thesis_20251216_122343.log
 ┃ ┣ 📜master thesis_20251216_122343.pdf
 ┃ ┣ 📜master thesis_20251216_122343.tex
 ┣ 📂summaries              #llm summary output
 ┃ ┣ 📜agentic_summary_1765726715.txt
 ┃ ┣ 📜llms_summary_1765752265.txt
 ┃ ┣ 📜orchestrator_draft.txt
 ┃ ┣ 📜reinforcement_summary_1765722208.txt
 ┃ ┗ 📜summary_20251216_034815.txt
 ┣ 📂tests                  # test files (legacy)
 ┃ ┃ ┣ 📜.gitignore
 ┃ ┣ 📂__pycache__
 ┃ ┣ 📜pytest.ini
 ┃ ┣ 📜test_orchestrator.py
 ┃ ┗ 📜__init__.py
 ┣ 📜.coverage
 ┣ 📜.gitignore
 ┣ 📜chat.py                #chat command line interface
 ┣ 📜README.md
 ┗ 📜requirements.txt
```


