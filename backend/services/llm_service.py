import logging
import operator
import os
from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.output_parsers import JsonOutputParser, PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.store.memory import InMemoryStore
from pydantic import BaseModel, Field

load_dotenv()

logger = logging.getLogger(__name__)


# Define the state for our LangGraph agent
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]
    sql: Optional[str]
    chart_type: Optional[str]
    explanation: Optional[str]
    thinking: Optional[str]
    error: Optional[str]
    attempts: int
    schema_context: str
    gathered_context: Annotated[List[str], operator.add]


# Pydantic model for structured output guardrails
class SQLResponse(BaseModel):
    sql: str = Field(description="The valid DuckDB SQL query")
    chart_type: str = Field(
        description="The recommended chart type (BarChart, LineChart, PieChart, AreaChart, ComposedChart)"
    )
    explanation: str = Field(description="A brief explanation for the user")
    thinking: str = Field(
        description="Detail your step-by-step logic. VALIDATION RULE: Ensure you are NOT using logic from Past Patterns if they don't match the CURRENT query."
    )


class LLMService:
    def __init__(self):
        self.model = ChatGoogleGenerativeAI(
            model=os.getenv("MODEL_NAME", "gemini-2.5-flash"),
            temperature=0,
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model=os.getenv("EMBEDDING_MODEL_NAME", "models/gemini-embedding-001"),
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )
        self.pydantic_parser = PydanticOutputParser(pydantic_object=SQLResponse)
        self.parser = JsonOutputParser()  # Fallback or for simpler nodes

        # Persistent Async SQLite Memory Path
        os.makedirs("data", exist_ok=True)
        self.checkpoint_db = "data/checkpoints.db"

        self.store = InMemoryStore(
            index={"embed": self.embeddings, "dims": 768, "fields": ["nl", "sql"]}
        )
        self.builder = self._build_builder()
        self.analysis_rules = self._load_analysis_rules()

    def _load_analysis_rules(self):
        try:
            rules_path = os.path.join(
                os.path.dirname(__file__), "..", "config", "analysis_rules.json"
            )
            if os.path.exists(rules_path):
                import json

                with open(rules_path, "r") as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load analysis rules: {e}")
        return {}

    def _build_builder(self):
        builder = StateGraph(AgentState)

        # Define Tools
        @tool
        def get_database_schema():
            """Returns the table schema, column names, and sample values of the dataset."""
            from services.data_processor import data_processor

            return data_processor.get_schema_description()

        @tool
        def search_entities(term: str):
            """Searches for existing categorical values that match a potentially misspelled term (e.g., 'Fashn' -> 'Fashion')."""
            from services.data_processor import data_processor

            matches = data_processor.entity_search(term, n_results=1)
            if matches:
                return "\n".join(
                    [
                        f"Found valid entity: {m['value']} in column {m['column']}"
                        for m in matches
                    ]
                )
            return "No matching entities found."

        @tool
        def get_analysis_rules():
            """Returns the business rules, Top-N constraints, and visualization best practices."""
            import json

            return json.dumps(self.analysis_rules, indent=2)

        self.tools = [get_database_schema, search_entities, get_analysis_rules]
        self.tool_node = ToolNode(self.tools)

        # Add Nodes
        builder.add_node("planner", self.planner_node)
        builder.add_node("tools", self.tool_node)
        builder.add_node("generator", self.generator_node)
        builder.add_node("validator", self.validator_node)

        # Define Edges
        builder.add_edge(START, "planner")

        builder.add_conditional_edges(
            "planner",
            self.should_call_tools,
            {"call_tools": "tools", "generate": "generator"},
        )

        builder.add_edge("tools", "planner")  # Planner can ask for more if needed
        builder.add_edge("generator", "validator")

        # Conditional edge for retries
        builder.add_conditional_edges(
            "validator", self.should_continue, {"retry": "planner", "end": END}
        )

        return builder

    def should_call_tools(self, state: AgentState):
        """Checks if the last message from the assistant is a tool call."""
        last_message = state["messages"][-1]
        if last_message.tool_calls:
            return "call_tools"
        return "generate"

    async def planner_node(self, state: AgentState):
        """Planner Node: Decides what information is needed to answer the query."""
        logger.info("Planner Node: Analyzing query requirements...")

        planner_prompt = """
        You are a Data Analysis Planner. Your goal is to gather ONLY the necessary information 
        required to convert the user's query into SQL.
        
        Available Tools:
        1. get_database_schema: Use this if you are unsure of the column names or table structure.
        2. search_entities: Use this if the user uses specific names (e.g., categories, regions) that might be misspelled or need exact matching.
        3. get_analysis_rules: Use this to check for Top-N limits, naming preferences, or chart rules (e.g. ComposedChart requirements).
        
        Strategy:
        - If you don't know the schema, call get_database_schema.
        - If there are specific values mentioned (e.g. 'Nrth Amerca'), call search_entities for those values.
        - ALWAYS call get_analysis_rules once per query to ensure compliance.
        - Once you have all the facts, stop calling tools and provide a final internal acknowledgement.
        """

        model_with_tools = self.model.bind_tools(self.tools)
        prompt = ChatPromptTemplate.from_messages(
            [("system", planner_prompt), *state["messages"]]
        )

        chain = prompt | model_with_tools
        response = await chain.ainvoke({})
        return {"messages": [response]}

    async def get_long_term_memory(self, user_query: str):
        """Retrieves relevant memories/patterns from the store."""
        try:
            # Simple search for similar patterns
            memories = self.store.search(("patterns",), query=user_query, limit=2)
            if memories:
                return "\n".join(
                    [
                        f"--- STRUCTURAL SQL EXAMPLE ONLY ---\nNL: {m.value['nl']}\nSQL: {m.value['sql']}"
                        for m in memories
                    ]
                )
        except Exception:
            pass
        return "None"

    async def generator_node(self, state: AgentState):
        """Generator Node: Uses gathered context to build the SQL."""
        user_query = state["messages"][0].content
        logger.info(f"Generator Node: Generating SQL (Attempt {state['attempts'] + 1})")

        # Extract tool outputs
        context_parts = []
        for msg in state["messages"]:
            if msg.type == "tool":
                context_parts.append(f"Source {msg.name}:\n{msg.content}")

        gathered_context = "\n\n".join(context_parts)

        error_context = (
            f"\nPrevious Error: {state['error']}. Please fix the SQL."
            if state["error"]
            else "None"
        )

        # Past Memory Patterns
        past_patterns = await self.get_long_term_memory(user_query)
        memory_context = past_patterns if past_patterns else "None"

        system_prompt = """
        You are an expert Data Analyst and SQL assistant. 
        Your task is to convert the natural language query into a valid SQL query for DuckDB.
        
        Using the GATHERED CONTEXT provided:
        - Identify the correct column names.
        - Use the specific 'valid' entities found in entity search results.
        - Follow all Business Rules (e.g., LIMIT for Top-N, preferred names).

         IMPORTANT: NO CONTEXT CONTAMINATION 
        - You may see 'REFERENCE PATTERNS' below. These are ONLY for SQL syntax inspiration.
        - DO NOT USE categorires, product names, or metrics from 'REFERENCE PATTERNS' if they don't match the 'CURRENT QUERY'.
        - Even if you see a past query about 'Revenue Share', if the CURRENT query is about 'Ratings', you MUST generate a Rating query.

        Guidelines:
        1. Only use table name 'df'. 
        2. Ensure the SQL is compatible with DuckDB.
        3. Recommend the best chart type: 'BarChart', 'LineChart', 'PieChart', 'AreaChart', or 'ComposedChart'.
        4. Use 'ComposedChart' when the user wants to see the same metric as both a Bar and a Line simultaneously for better trend/detail comparison.
        5. For comparisons over time, use 'pivoted' SQL (CASE statements).
        6. DATA NAMING: Prefer descriptive columns over ID columns for labels. Use IDs for labels only if names are unavailable. NEVER use IDs as metrics (Y-axis).
        
        {format_instructions}

        GATHERED CONTEXT:
        {gathered_context}

        REFERENCE PATTERNS:
        {memory_context}

        PREVIOUS ERRORS:
        {error_context}
        """

        prompt = ChatPromptTemplate.from_messages(
            [("system", system_prompt), ("user", "{user_query}")]
        )

        # Proper Tool-based orchestration: Pass variables to the chain
        chain = prompt | self.model | self.pydantic_parser

        try:
            response = await chain.ainvoke(
                {
                    "user_query": user_query,
                    "gathered_context": gathered_context,
                    "memory_context": memory_context,
                    "error_context": error_context,
                    "format_instructions": self.pydantic_parser.get_format_instructions(),
                }
            )

            return {
                "sql": response.sql,
                "chart_type": response.chart_type,
                "explanation": response.explanation,
                "thinking": response.thinking,
                "attempts": state["attempts"] + 1,
                "error": None,
            }
        except Exception as e:
            logger.error(f"Pydantic parsing failed: {e}")
            # Fallback to simple parser if pydantic gives trouble in extreme cases
            return {"error": str(e), "attempts": state["attempts"] + 1}

    async def validator_node(self, state: AgentState):
        """Validates the generated SQL using DuckDB EXPLAIN."""
        sql = state["sql"]
        logger.info(f"Validator Node: Validating SQL: {sql}")
        if not sql:
            logger.warning("Validator Node: No SQL to validate.")
            return {"error": "No SQL generated"}

        try:
            from services.data_processor import data_processor

            data_processor.execute_query(f"EXPLAIN {sql}")
            logger.info("Validator Node: SQL validation successful.")
            return {"error": None}
        except Exception as e:
            logger.error(f"Validator Node: SQL validation failed: {str(e)}")
            return {"error": str(e)}

    def should_continue(self, state: AgentState) -> Literal["retry", "end"]:
        """Decides whether to retry or end the graph."""
        if state["error"] is None or state["attempts"] >= 3:
            return "end"
        return "retry"

    async def generate_sql_and_chart(
        self,
        user_query: str,
        schema_context: str,
        data_proc: Any,
        thread_id: str = "default",
    ) -> Dict[str, Any]:
        """Entry point for the LangGraph agent."""
        logger.info(
            f"Starting LangGraph execution for query: '{user_query}' (thread_id: {thread_id})"
        )
        config = {"configurable": {"thread_id": thread_id}}

        initial_state = {
            "messages": [HumanMessage(content=user_query)],
            "sql": None,
            "chart_type": None,
            "explanation": None,
            "thinking": None,
            "error": None,
            "attempts": 0,
            "schema_context": schema_context,
            "gathered_context": [],
        }

        # If there's existing history for this thread, LangGraph handles it via MemorySaver.
        # We just need to invoke the graph.
        try:
            async with AsyncSqliteSaver.from_conn_string(self.checkpoint_db) as saver:
                # Compile the graph with the active saver instance
                graph = self.builder.compile(checkpointer=saver, store=self.store)
                final_state = await graph.ainvoke(initial_state, config=config)
                logger.info("LangGraph execution finished.")

                # Save successful pattern to long-term memory
                if final_state.get("sql") and not final_state.get("error"):
                    try:
                        self.store.put(
                            ("patterns",),
                            user_query,  # Use query as key (oversimplified but functional for demo)
                            {"nl": user_query, "sql": final_state["sql"]},
                        )
                    except Exception as e:
                        logger.error(f"Failed to save pattern to long-term memory: {e}")

        except Exception as e:
            logger.exception(f"Error during LangGraph execution: {str(e)}")
            return {"error": f"Graph execution error: {str(e)}"}

        if final_state["error"] and final_state["attempts"] >= 3:
            logger.error(
                f"Graph failed after max attempts. Last error: {final_state['error']}"
            )
            return {
                "error": f"Failed after 3 attempts. Last error: {final_state['error']}",
                "sql": final_state["sql"],
                "chart_type": final_state["chart_type"],
            }

        return {
            "sql": final_state["sql"],
            "chart_type": final_state["chart_type"],
            "explanation": final_state["explanation"],
            "thinking": final_state["thinking"],
        }


llm_service = LLMService()
