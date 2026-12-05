import os
import requests

from dotenv import load_dotenv
from ddgs import DDGS
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import tool
from langchain.agents import create_agent

load_dotenv()

os.environ["LANGSMITH_PROJECT"] = "ReAct Agent"


# ------------------ Tools ------------------
@tool
def search_tool(query: str) -> str:
    """Search the internet for information about a given query."""

    results = DDGS().text(query, max_results=5)

    return str(list(results))


@tool
def get_weather_data(city: str) -> dict:
    """Fetch the current weather data for a given city."""

    url = "https://api.weatherstack.com/current"

    params = {"access_key": os.getenv("WEATHERSTACK_API_KEY"), "query": city}

    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()

    return response.json()


# ------------------ LLM ------------------
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")


# ------------------ Create Agent ------------------
agent = create_agent(
    model=llm,
    tools=[search_tool, get_weather_data],
    system_prompt=(
        "You are a helpful AI assistant. "
        "Use the available tools to answer user questions accurately."
    ),
)


# ------------------ Invoke Agent ------------------


response = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "What is the weather like in New York City today?",
            }
        ]
    }
)


# Print all messages
for message in response["messages"]:
    message.pretty_print()


# Print final response
print("\nFinal Answer:")
print(response["messages"][-1].content)
