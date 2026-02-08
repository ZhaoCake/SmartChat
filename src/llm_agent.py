import asyncio
import os
import sys
from typing import List, Optional, Dict, Any

from openai import AsyncOpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from src import config

class LLMAgent:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=config.LLM_API_KEY,
            base_url=config.LLM_BASE_URL
        )
        # MiniMax model, adjust if needed
        self.model = "MiniMax-M2.1" 
        
        # We will keep a session context
        self.history: List[Dict[str, str]] = [
            {"role": "system", "content": "You are a helpful smart home assistant. You answer concisely. You can use available tools like checking time."}
        ]
        
    async def _run_chat_loop(self, user_input: str) -> str:
        # Prepare server parameters for the internal tools server
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[os.path.join(os.path.dirname(__file__), "tools_server.py")],
            env=None
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                
                # 1. Get available tools
                mcp_tools = await session.list_tools()
                
                # 2. Convert to OpenAI format
                openai_tools = []
                for tool in mcp_tools.tools:
                    openai_tools.append({
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.inputSchema
                        }
                    })

                # 3. Add user input to history
                self.history.append({"role": "user", "content": user_input})

                # 4. First call to LLM
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=self.history,
                    tools=openai_tools if openai_tools else None,
                    tool_choice="auto" if openai_tools else None
                )

                choice = response.choices[0]
                message = choice.message

                # If no tool call, return content
                if not message.tool_calls:
                    if message.content:
                        self.history.append({"role": "assistant", "content": message.content})
                        return message.content
                    return "I'm not sure what to say."

                # 5. Handle Tool Calls
                self.history.append(message) # Add the assistant's tool_call message to history
                
                for tool_call in message.tool_calls:
                    # Execute tool
                    tool_name = tool_call.function.name
                    tool_args = tool_call.function.arguments
                    
                    # Parse args
                    import json
                    try:
                        args_dict = json.loads(tool_args)
                    except:
                        args_dict = {}

                    # Call MCP tool
                    result = await session.call_tool(tool_name, arguments=args_dict)
                    
                    # Add result to history
                    # MiniMax/OpenAI expects the tool output
                    content_str = ""
                    if result.content:
                        for c in result.content:
                            if c.type == 'text':
                                content_str += c.text
                    
                    self.history.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": content_str
                    })

                # 6. Second call to LLM (with tool results)
                second_response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=self.history
                    # Typically don't need tools here unless multi-step, but can keep them
                )
                
                final_msg = second_response.choices[0].message
                if final_msg.content:
                    self.history.append({"role": "assistant", "content": final_msg.content})
                    return final_msg.content
                
                return "Task completed."

    def chat_sync(self, user_input: str) -> str:
        """Synchronous wrapper for main.py"""
        try:
            return asyncio.run(self._run_chat_loop(user_input))
        except Exception as e:
            return f"Error connecting to AI: {e}"

if __name__ == "__main__":
    agent = LLMAgent()
    print("User: What time is it?")
    print("AI:", agent.chat_sync("What time is it?"))
