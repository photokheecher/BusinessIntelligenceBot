# Aura Analytics 📊

Aura Analytics is a next-generation, agentic Business Intelligence platform that transforms natural language into actionable insights. Powered by **LangGraph** and **Gemini**, it automatically translates your questions into valid **DuckDB** SQL queries, executes them against your uploaded datasets, and renders professional-grade, interactive charts—all without you needing to know a single line of SQL.

## ✨ Key Features

1. **Agentic Tool-Calling Architecture**: The AI doesn't just guess. It actively plans its research, utilizing specialized tools to fetch database schema, search for entities, and retrieve business rules before generating SQL.
2. **Hybrid Entity Correction**: Includes a built-in spell-checker and entity matcher powered by **ChromaDB**. It automatically maps typos like *"Fashn"* to actual database values like *"Fashion"*.
3. **Persistent Reasoning Memory**: Utilizing an asynchronous SQLite checkpointer, the agent remembers previous query structures and incorporates past interactions, preventing hallucinations via strict context-isolation.
4. **Dynamic Visualizations**: Automatically determines the best chart type (Bar, Line, Pie, Area, or Dual-View Composed Charts). It intelligently differentiates between Dimension (Labels) and Metric (Values) columns, preventing IDs from being plotted as numerical metrics.
5. **Business Rule Engine**: Easily configurable `analysis_rules.json` that enforces Top-N limits, formatting standards, and visual best practices across the entire platform.

## 🏗️ Tech Stack

*   **Backend**: Python, FastAPI, LangGraph, LangChain, Google Gemini, DuckDB, ChromaDB.
*   **Frontend**: React, Vite, Recharts, TailwindCSS/Vanilla CSS, Lucide Icons.

---

## 🛠️ Step-by-Step Setup Guide

### 1. Prerequisites
Ensure you have the following installed on your machine:
*   [Node.js](https://nodejs.org/) (v16 or higher)
*   [Python](https://www.python.org/downloads/) (3.10+ recommended)
*   A Google Gemini API Key. Get one from [Google AI Studio](https://aistudio.google.com/).

### 2. Backend Setup
The backend runs the LangGraph engine and the FastAPI server.

1. Open a terminal and navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   # On macOS/Linux
   python3 -m venv .venv
   source .venv/bin/activate
   
   # On Windows
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. Install the required Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Configure Environment Variables:
   Duplicate the `.env.example` file and rename it to `.env`:
   ```bash
   cp .env.example .env
   ```
   Open the `.env` file and add your Google API key.
   ```env
   GOOGLE_API_KEY=your_actual_gemini_api_key_here
   MODEL_NAME=gemini-2.5-flash
   EMBEDDING_MODEL_NAME=models/gemini-embedding-001
   ```

### 3. Frontend Setup
The frontend hosts the Chat GUI and Chart dashboards.

1. Open a new terminal window and navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install the necessary Node dependencies:
   ```bash
   npm install
   ```

---

## 🚀 Running the Application

To run the full platform, you need to start both the Backend and Frontend servers simultaneously (in two separate terminal windows).

### Start the Backend
Make sure your virtual environment is activated!
```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload
```
*The backend API will run on `http://localhost:8000`.*

### Start the Frontend
```bash
cd frontend
npm run dev
```
*The frontend dashboard will run on `http://localhost:5173`.*

---

## 💡 How to Use

1. **Upload Dataset**: Once the frontend is running, drag-and-drop a CSV file (e.g., `Amazon Sales.csv`) into the uploader in the bottom-left corner of the sidebar.
2. **Ask a Question**: Type a natural language query into the chat bar. 
   * *Example*: `"Which products in the Fashion category have the highest rating?"*
3. **View Reasoning**: Click the purple `<> Reasoning` button in the top right of the generated insight card to see exactly how the AI planned its execution, corrected typos, applied business rules, and generated the SQL!
