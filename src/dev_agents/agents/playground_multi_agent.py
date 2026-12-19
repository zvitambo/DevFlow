from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from typing import TypedDict, Literal
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import create_agent
from langchain_core.tools import tool


class State(TypedDict):
    user_input: str
    result: str


SONG_DB = {
    "yesterday": "The Beatles",
    "hey jude": "The Beatles",
    "bohemian rhapsody": "Queen",
    "stairway to heaven": "Led Zeppelin",
    "hotel california": "Eagles",
    # ... more songs
}


@tool
def compute_factorial(n: int) -> dict:
    """Calculates the factorial of a non-negative integer.
    
    Args:
        n (int): The non-negative integer to compute factorial for
        
    Returns:
        dict: Computation status and result
    """
    print(f"🔧 TOOL CALLED: compute_factorial")
    print(f"   INPUT: n = {n}")

    if n < 0:
        result = {
            "status": "error",
            "error_message": "Factorial is not defined for negative numbers."
        }
        print(f"   OUTPUT: {result}")
        return result

    if n > 170:
        result = {
            "status": "error",
            "error_message": "Number too large. Factorial computation limited to n <= 170."
        }
        print(f"   OUTPUT: {result}")
        return result

    try:
        factorial_result = 1
        for i in range(2, n + 1):
            factorial_result *= i

        result = {
            "status": "success",
            "result": f"The factorial of {n} is {factorial_result}"
        }
        print(f"   OUTPUT: {result}")
        return result
    except Exception as e:
        result = {
            "status": "error",
            "error_message": f"Error computing factorial: {str(e)}"
        }
        print(f"   OUTPUT: {result}")
        return result


@tool
def compute_exponential(base: float, exponent: float) -> dict:
    """Calculates base raised to the power of exponent.
    
    Args:
        base (float): The base number
        exponent (float): The exponent
        
    Returns:
        dict: Computation status and result
    """
    print(f"🔧 TOOL CALLED: compute_exponential")
    print(f"   INPUT: base = {base}, exponent = {exponent}")

    try:
        result_value = base ** exponent

        if abs(result_value) > 1e308:
            result = {
                "status": "error",
                "error_message": "Result too large to compute."
            }
            print(f"   OUTPUT: {result}")
            return result

        result = {
            "status": "success",
            "result": f"{base} raised to the power of {exponent} is {result_value}"
        }
        print(f"   OUTPUT: {result}")
        return result
    except Exception as e:
        result = {
            "status": "error",
            "error_message": f"Error computing exponential: {str(e)}"
        }
        print(f"   OUTPUT: {result}")
        return result


@tool
def compute_fibonacci(n: int) -> dict:
    """Calculates the nth Fibonacci number (0-indexed).
    
    Args:
        n (int): The position in the Fibonacci sequence (0-indexed)
        
    Returns:
        dict: Computation status and result
    """
    print(f"🔧 TOOL CALLED: compute_fibonacci")
    print(f"   INPUT: n = {n}")

    if n < 0:
        result = {
            "status": "error",
            "error_message": "Fibonacci is not defined for negative positions."
        }
        print(f"   OUTPUT: {result}")
        return result

    if n > 1000:
        result = {
            "status": "error",
            "error_message": "Position too large. Fibonacci computation limited to n <= 1000."
        }
        print(f"   OUTPUT: {result}")
        return result

    try:
        if n == 0:
            fib_result = 0
        elif n == 1:
            fib_result = 1
        else:
            a, b = 0, 1
            for _ in range(2, n + 1):
                a, b = b, a + b
            fib_result = b

        result = {
            "status": "success",
            "result": f"The {n}th Fibonacci number is {fib_result}"
        }
        print(f"   OUTPUT: {result}")
        return result
    except Exception as e:
        result = {
            "status": "error",
            "error_message": f"Error computing Fibonacci: {str(e)}"
        }
        print(f"   OUTPUT: {result}")
        return result



@tool
def lookup_song_artist(song_name: str) -> str:
    """Look up the artist of a song"""
    print(f"🔧 TOOL CALLED: lookup_song_artist")
    print(f"   INPUT: song_name = '{song_name}'")

    key = song_name.lower().strip()
    result = SONG_DB.get(key, "Unknown Song")

    print(f"   OUTPUT: {result}")
    return result


router_llm = ChatOpenAI(model="gpt-5-mini", temperature=0)

router_prompt = ChatPromptTemplate.from_messages([
    ("system", """
You are a request classifier. Respond with ONLY ONE WORD:
- "math_agent" for mathematical requests
- "music_agent" for music requests  
- "unclassified" for other requests
Examples:
- "What is the factorial of 5?" → math_agent
- "Who sings Shape of You?" → music_agent
- "Who starred in Inception?" → unclassified
"""),
    ("user", "{query}")
])


def router(state: State) -> Literal["math_agent", "music_agent", "unclassified"]:
    """Route requests using LLM classification"""
    print(f"\n ROUTER CALLED")
    print(f"   INPUT: '{state['user_input']}'")

    query = state["user_input"]
    messages = router_prompt.invoke({"query": query})
    response = router_llm.invoke(messages)
    decision = response.content.strip().lower()

    print(f"   DECISION: {decision}")
    return decision


math_system_message = [(
    "system",
    """You are a numeric computation specialist.
    Use the appropriate tool:
    - compute_factorial for factorials
    - compute_exponential for powers
    - compute_fibonacci for Fibonacci numbers
    
    If you can't solve it, tell the user politely."""
)]

math_tools = [compute_factorial, compute_exponential, compute_fibonacci]
math_agent = create_agent(
    model=ChatOpenAI(model="gpt-5-mini"),
    tools=math_tools
)


def math_agent_graph(state: State):
    print(f"\n MATH AGENT CALLED")
    print(f"   INPUT: '{state['user_input']}'")

    result = math_agent.invoke({
        "messages": math_system_message + [("user", state["user_input"])]
    })

    final_message = result["messages"][-1].content
    print(f"   RESPONSE: {final_message}")

    return {"result": final_message}


music_system_message = [(
    "system",
    """You are a helpful music assistant.
    Use lookup_song_artist to find song artists.
    If a song isn't found, politely inform the user."""
)]

music_tools = [lookup_song_artist]
music_agent = create_agent(
    model=ChatOpenAI(model="gpt-5-mini"),
    tools=music_tools
)


def music_agent_graph(state: State):
    print(f"\n MUSIC AGENT CALLED")
    print(f"   INPUT: '{state['user_input']}'")

    result = music_agent.invoke({
        "messages": music_system_message + [("user", state["user_input"])]
    })

    final_message = result["messages"][-1].content
    print(f"   RESPONSE: {final_message}")

    return {"result": final_message}


def unclassified_handler(state: State):
    print("   RESPONSE: I'm not sure how to help with that.")
    return {"result": "I'm not sure how to help with that."}


builder = StateGraph(State)

# Add nodes
builder.add_node("math_agent", math_agent_graph)
builder.add_node("music_agent", music_agent_graph)
builder.add_node("unclassified", unclassified_handler)

# Set conditional entry point (router)
builder.set_conditional_entry_point(router)

# Connect to END
builder.add_edge("math_agent", END)
builder.add_edge("music_agent", END)
builder.add_edge("unclassified", END)

# Compile
graph = builder.compile()





async def run_multi_agents():
    result = graph.invoke({
        "user_input": "What is fibonacci of 8?",
        "result": None
    })
    print("FINAL RESULT", result)

