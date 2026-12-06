from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool
from dotenv import load_dotenv
import sqlite3
import requests
import os

os.environ["LANGSMITH_PROJECT"] = "LangGraph ChatBot with Tools and SQLite"

load_dotenv()

# 1. LLM MODEL
llm = ChatGroq(model="openai/gpt-oss-120b")


# 2. TOOLS

# Prebuilt tool
search_tool = DuckDuckGoSearchRun(region="us-en")


# Custom tool
@tool
def clculator(first_num: float, second_num: float, operation: str) -> dict:
    """
    Perform a basic arithmetic operation on two numbers.
    Supported operations are: add, subtract, multiply, divide.
    """

    try:
        if operation == "add":
            result = first_num + second_num
        elif operation == "subtract":
            result = first_num - second_num
        elif operation == "multiply":
            result = first_num * second_num
        elif operation == "divide":
            if second_num == 0:
                return {"error": "Division by zero is not allowed."}
            result = first_num / second_num
        else:
            return {"error": f"Unsupported operation: {operation}"}

        return {
            "first_num": first_num,
            "second_num": second_num,
            "operation": operation,
            "result": result,
        }

    except Exception as e:
        return {"error": str(e)}


@tool
def get_stock_price(symbol: str) -> dict:
    """
    Fetch latest stock price for a given symbol (e.g., 'AAPL', 'TSLA')
    using alpha Vantage with API key in the URL.
    """
    url = f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol={symbol}&apikey=8LCWJBRENOZ28CHN"
    r = requests.get(url)
    return r.json()


# Make tool list
tools = [search_tool, clculator, get_stock_price]
# Make the LLM tool-aware
llm_with_tools = llm.bind_tools(tools)


# 3. STATE
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


# 4. Nodes
def chat_node(state: ChatState):
    """LLM Node that may answer or request a tool call."""
    messages = state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}


# tool_node = ToolNode(tools)  # Executes tool calls
tool_node = ToolNode(tools, handle_tool_errors=True)


# 5. CheckPointer
conn = sqlite3.connect(database="chatbot.db", check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)

# 6. Graph state
graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_node("tools", tool_node)

graph.add_edge(START, "chat_node")

graph.add_conditional_edges("chat_node", tools_condition)
graph.add_edge("tools", "chat_node")

chatbot = graph.compile(checkpointer=checkpointer)


# 7. Helper
def retrieve_all_threads():
    all_threads = set()
    for checkpoint in checkpointer.list(None):
        all_threads.add(checkpoint.config["configurable"]["thread_id"])

    return list(all_threads)


# def retrieve_all_threads():
#     all_threads = {}
#     for checkpoint in checkpointer.list(None):
#         # Extract the thread ID from the checkpoint configuration.
#         thread_id = checkpoint.config["configurable"]["thread_id"]

#         # Store the checkpoint timestamp for each thread.
#         # Repeated assignments retain the oldest checkpoint timestamp.
#         all_threads[thread_id] = checkpoint.checkpoint["ts"]

#     # Sort conversations by their creation checkpoint timestamp.
#     # Oldest conversations appear first.
#     sorted_threads = sorted(all_threads, key=all_threads.get)

#     return sorted_threads
