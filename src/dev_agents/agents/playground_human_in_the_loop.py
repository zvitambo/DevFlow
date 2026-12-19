from developer_agents.src.dev_agents.agents.playground_multi_agent import compute_factorial, compute_fibonacci
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command, interrupt
from langgraph.graph import MessagesState
from langgraph.prebuilt import ToolNode
from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage, SystemMessage
from langchain_core.tools import tool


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

    if n > 270:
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

    if n > 1100:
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


class State(MessagesState):
    user_approved: bool


math_llm = ChatOpenAI(model="gpt-5-mini", temperature=0)

math_tools = [compute_factorial, compute_fibonacci]

system_message = SystemMessage(content="""You are a mathematical computation specialist. 
You can calculate factorial and Fibonacci numbers. 
When the user asks for computations, use the appropriate tool:
- For factorial calculations, use `compute_factorial`
- For Fibonacci sequence numbers, use `compute_fibonacci`
""")

llm_with_tools = math_llm.bind_tools(math_tools)


def agent_node(state: State):
    messages = state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}


def human_approval_node(state: State):
    """
    Check if the last message has tool calls and request human approval based on conditions:
    - Factorial: n > 170
    - Fibonacci: n > 1000
    """
    last_message = state["messages"][-1]

    # Check if the last message is from AI and has tool calls
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        tool_call = last_message.tool_calls[0]
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        n_value = tool_args.get("n", 0)

        # Determine if approval is needed based on tool and threshold
        needs_approval = False
        threshold_msg = ""

        if tool_name == "compute_factorial" and n_value > 170:
            needs_approval = True
            threshold_msg = "n > 170"
        elif tool_name == "compute_fibonacci" and n_value > 1000:
            needs_approval = True
            threshold_msg = "n > 1000"

        if needs_approval:
            print(f"\n APPROVAL REQUIRED FOR LARGE COMPUTATION")
            print(f"Tool: {tool_name}")
            print(f"Arguments: {tool_args}")
            print(
                f"This computation may be resource-intensive ({threshold_msg})")

            approval = interrupt(f"Do you want to proceed with {tool_name}(n={n_value})? "
                                 f"This is a large computation. Type 'yes' to approve or 'no' to cancel: ")

            if approval and approval.lower() in ["yes", "y"]:
                print("✓ User approved. Proceeding with computation...")
                return {"user_approved": True}
            else:
                print("✗ User denied. Cancelling computation...")
                return {"user_approved": False}
        else:
            # Auto-approve for small values
            print(
                f"✓ Auto-approved: {tool_name}(n={n_value}) - within safe limits")
            return {"user_approved": True}

    return state



def should_continue(state: State):
    """After agent response, decide next step"""
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        return "human_approval"
    return END



def after_approval(state: State):
    """After approval check, decide whether to execute tools"""
    if state.get("user_approved", False):
        return "tools"
    else:
        return END


# Create tool node that will execute tools
tool_node = ToolNode(math_tools)

# Build the workflow
workflow = StateGraph(State)

# Add nodes
workflow.add_node("agent", agent_node)
workflow.add_node("human_approval", human_approval_node)
workflow.add_node("tools", tool_node)

# Set up edges
workflow.set_entry_point("agent")
workflow.add_conditional_edges(
    "agent", should_continue, ["human_approval", END])
workflow.add_conditional_edges(
    "human_approval", after_approval, ["tools", END])
workflow.add_edge("tools", "agent")  # After tools execute, go back to agent

# Compile with checkpointer (memory) to manage human-in-the-loop
memory = MemorySaver()
graph = workflow.compile(checkpointer=memory)



async def run_human_approval_loop():
    config_large_fib = {"configurable": {"thread_id": "1"}}


    user_input_large_fib = "What is the Fibonacci of 1500?"

    initial_state_large_fib = {
        "messages": [system_message, HumanMessage(content=user_input_large_fib)]
    }

    print("=" * 60)
    print("TEST 4: Large Fibonacci (n=1500, requires approval)")
    print("=" * 60)

    # First execution - will hit the interrupt
    for event in graph.stream(initial_state_large_fib, config_large_fib, stream_mode="values"):
        if "messages" in event:
            last_msg = event["messages"][-1]

            if isinstance(last_msg, HumanMessage) and last_msg.content:
                print(f"\nUser asked: {last_msg.content}")
            if isinstance(last_msg, ToolMessage) and last_msg.content:
                print(f"\nTool Response: {last_msg.content}")
            if isinstance(last_msg, AIMessage) and last_msg.tool_calls:
                print(
                    f"\nAgent wants to call: {last_msg.tool_calls[0]['name']}(n={last_msg.tool_calls[0]['args']['n']})")
            if isinstance(last_msg, AIMessage) and last_msg.content:
                print(f"\nAgent response: {last_msg.content}")
