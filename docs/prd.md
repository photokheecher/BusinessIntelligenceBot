# PRD: Conversational AI for Instant Business Intelligence Dashboards

## 1. Executive Summary
The **Conversational BI Dashboard** is an intelligent system designed to bridge the gap between complex data repositories and non-technical business leaders. By utilizing Large Language Models (LLMs), specifically Google Gemini, the system translates natural language queries into executable data operations and visualizes the results in real-time thru interactive, aesthetically pleasing dashboards.

## 2. Target Persona
**The Non-Technical Executive (CXO)**
*   **Goal**: Quick data-driven decisions without waiting for data analysts.
*   **Pain Point**: Lack of SQL knowledge and inability to navigate complex BI tools (Tableau, PowerBI).
*   **Need**: A simple "Google-like" search bar that returns charts and insights.

## 3. Product Goals & Objectives
*   **Accessibility**: Empower non-technical users to query data using plain English.
*   **Agility**: Reduce the turnaround time for data visualization from days to seconds.
*   **Accuracy**: Ensure the AI correctly interprets the schema and selects the right visualization type.
*   **Experience**: Provide a premium, responsive, and minimalist dashboard UI.

## 4. Technical Specifications

### 4.1 Backend (Python & FastAPI)
*   **Framework**: FastAPI for high-performance, asynchronous API endpoints.
*   **LLM Integration**: Google Gemini API for core generation.
*   **Prompting Strategy**: **Few-Shot Learning** and **Schema-based RAG** to ensure architectural alignment.
*   **Vector Engine**: **Milvus** or **ChromaDB** for hybrid entity search (BM25 + Vector).
*   **Data Handling**: `pandas` for processing; support for direct `CSV` querying.
*   **Security**: Dry-run validation using `EXPLAIN` or safe-parsing before execution.

### 4.2 Frontend (React & Vite)
*   **Framework**: React (Vite) - chosen for its lightweight footprint and high performance.
*   **Visualization**: **Recharts** - provides responsive, customizable, and high-quality charts (Line, Bar, Pie, etc.).
*   **Styling**: Vanilla CSS with modern variables (Glassmorphism, Dark Mode support).
*   **State Management**: React Context or Zustand (if needed).

### 4.3 Key Features
*   **Hybrid Entity Correction**: Combining keyword (BM25) and semantic search to fix typos in user queries (e.g., "arioona" -> "Arizona").
*   **Schema-based RAG**: Dynamically injecting only relevant table contexts into the prompt to stay within token limits and improve focus.
*   **Iterative SQL Validation**: A "try-correct-verify" loop that uses database error messages to self-correct generated SQL.
*   **Contextual Chart Selection**: LLM-driven logic to map data types to optimal chart types.
*   **CSV Upload**: "Data Format Agnostic" feature for immediate querying.
*   **Interactive Dashboard**: Real-time rendering with hover tooltips and dynamic filters.
*   **Conversational Logic (Bonus)**: State-aware chat to allow follow-up "filtering" questions (e.g., "Now filter this for the East Coast").

## 5. System Architecture
1.  **Client**: React UI takes user query (text) and optional file upload.
2.  **API**: FastAPI receives request, manages file state, and communicates with Gemini.
3.  **LLM Processor**:
    *   Synthesizes Schema/CSV columns.
    *   Generates SQL or Pandas query.
    *   Suggests the best Chart Type and UI config.
4.  **Executor**: Runs the query against the data source and returns JSON formatted for Recharts.

## 6. Implementation Roadmap
*   **Phase 1 (MVP)**: Core Text-to-SQL + Static CSV querying + Single Chart display.
*   **Phase 2 (Dashboarding)**: Multi-chart "Assortment" view + Better CSS aesthetics.
*   **Phase 3 (Agnostic Data)**: Robust CSV Upload management + Dynamic Schema mapping.
*   **Phase 4 (Advanced)**: Follow-up chat context (Chat-with-Dashboard).

## 7. Success Metrics
*   **Accuracy**: >90% correct SQL generation for standard business queries.
*   **Latency**: Dashboards should render within < 5 seconds.
*   **User Satisfaction**: Aesthetic WOW factor and ease of use.
