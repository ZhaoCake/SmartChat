from mcp.server.fastmcp import FastMCP
import datetime

# Create an MCP server
mcp = FastMCP("SmartChat Internal Tools")

@mcp.tool()
def get_current_time() -> str:
    """
    Get the current system time. Useful for telling the user what time it is.
    """
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

@mcp.tool()
def perform_calculation(a: int, b: int, operation: str) -> str:
    """
    Perform a basic math calculation (add, subtract, multiply).
    """
    if operation == "add":
        return str(a + b)
    elif operation == "subtract":
        return str(a - b)
    elif operation == "multiply":
        return str(a * b)
    else:
        return "Unknown operation"

if __name__ == "__main__":
    # Run the server using stdio
    mcp.run(transport='stdio')
