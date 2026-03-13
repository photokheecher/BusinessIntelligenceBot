import logging
import os
import shutil
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from services.data_processor import data_processor
from services.history_service import history_service
from services.llm_service import llm_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Conversational BI Dashboard API")

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(DATA_DIR, exist_ok=True)


class QueryRequest(BaseModel):
    dataset: str
    query: str
    thread_id: Optional[str] = "default"


@app.get("/")
async def root():
    return {"message": "Welcome to the Conversational BI API"}


@app.get("/datasets")
async def list_datasets():
    files = [f for f in os.listdir(DATA_DIR) if f.endswith(".csv")]
    return {"datasets": files}


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):  # noqa: B008
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are allowed")

    file_path = os.path.join(DATA_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return {"filename": file.filename, "status": "uploaded"}


@app.get("/history")
async def get_chat_history(dataset: Optional[str] = None):
    return {"history": history_service.get_history(dataset=dataset)}


@app.post("/query")
async def process_query(request: QueryRequest):
    logger.info(
        f"Received query: '{request.query}' for dataset: '{request.dataset}' (thread_id: {request.thread_id})"
    )
    try:
        # 1. Load the dataset
        logger.info(f"Loading dataset: {request.dataset}")
        data_processor.load_dataset(request.dataset)

        # 2. Get schema context
        schema_context = data_processor.get_schema_description()
        logger.debug(f"Schema context: {schema_context}")

        # 3. Generate SQL and Chart Recommendaton
        logger.info("Generating SQL and chart recommendation...")
        ai_response = await llm_service.generate_sql_and_chart(
            request.query, schema_context, data_processor, thread_id=request.thread_id
        )

        if "error" in ai_response:
            err_msg = ai_response["error"]
            logger.error(f"AI Response error: {err_msg}")
            status = 429 if "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg else 500
            raise HTTPException(status_code=status, detail=err_msg)

        sql = ai_response.get("sql")
        chart_type = ai_response.get("chart_type")
        thinking = ai_response.get("thinking")
        logger.info(f"Generated SQL: {sql}")
        logger.info(f"Recommended Chart: {chart_type}")

        # 4. Execute the SQL
        logger.info("Executing SQL...")
        result_data = data_processor.execute_query(sql)
        logger.info(f"Execution successful, returned {len(result_data)} rows.")

        # 5. Save to History
        history_service.add_insight(
            request.dataset,
            request.query,
            sql,
            chart_type,
            ai_response.get("explanation"),
            thinking,
            result_data,
        )

        return {
            "query": request.query,
            "sql": sql,
            "chart_type": chart_type,
            "data": result_data,
            "explanation": ai_response.get("explanation"),
            "thinking": thinking,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Exception occurred while processing query: {str(e)}")
        status = 429 if "RESOURCE_EXHAUSTED" in str(e) or "429" in str(e) else 500
        raise HTTPException(status_code=status, detail=str(e)) from e


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
