import os

from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_groq import ChatGroq
from langgraph.graph.message import add_messages
from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
import sqlite3

os.environ["LANGSMITH_PROJECT"] = "LangGraph Chatbot with SQLite Checkpointing"

load_dotenv()

llm = ChatGroq(model="openai/gpt-oss-120b")


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


def chat_node(state: ChatState):
    messages = state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}


conn = sqlite3.connect(database="chatbot.db", check_same_thread=False)
# Checkpointer
checkpointer = SqliteSaver(conn=conn)

graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_edge(START, "chat_node")
graph.add_edge("chat_node", END)

chatbot = graph.compile(checkpointer=checkpointer)


def retrieve_all_threads():

    # Store unique threads while maintaining their order.
    all_threads = {}

    # Retrieve all checkpoints from the SQLite database.
    # Checkpoints are returned from newest to oldest.
    for checkpoint in checkpointer.list(None):
        # Extract the thread ID from the checkpoint configuration.
        thread_id = checkpoint.config["configurable"]["thread_id"]

        # Store the checkpoint timestamp for each thread.
        # Repeated assignments retain the oldest checkpoint timestamp.
        all_threads[thread_id] = checkpoint.checkpoint["ts"]

    # Sort conversations by their creation checkpoint timestamp.
    # Oldest conversations appear first.
    sorted_threads = sorted(all_threads, key=all_threads.get)

    return sorted_threads


# Test
# CONFIG = {"configurable": {"thread_id": "thread_1"}}

# response = chatbot.invoke(
#     {"messages": [HumanMessage(content="What is my name")]}, config=CONFIG
# )

# print(response)
