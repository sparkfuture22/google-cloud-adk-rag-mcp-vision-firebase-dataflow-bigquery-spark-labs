from google.adk.agents.llm_agent import Agent


def tool1():
    return "This is tool1"

def sum_numbers(args: list[float]) -> float:
    """
    Adds multiple numbers together.

    Args:
        args: A list of numbers to add.

    Returns:
        The total sum of all numbers in the list.
    """
    return sum(args)

root_agent = Agent(
    model='gemini-3.1-flash-lite',
    name='customer_assistant1',
    description='A helpful assistant for user questions.',
    instruction="Answer user questions to the best of your knowledge. use 'sum_numbers' tool to add numbers together.",
    tools=[tool1, sum_numbers]
)
