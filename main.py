from fastmcp import FastMCP, settings 
import asyncio
import subprocess
import os
import shlex
from typing import Dict, Any

# Configure global settings (must be set before mcp.run)
settings.host = "0.0.0.0"
settings.port = 8000

mcp = FastMCP(name="Linux Shell Command Executor MCP")

# Load allowed commands from environment variable
ALLOWED_COMMANDS_ENV = os.getenv("ALLOWED_COMMANDS", "")
ALLOWED_COMMANDS = set(cmd.strip() for cmd in ALLOWED_COMMANDS_ENV.split(",") if cmd.strip())

if not ALLOWED_COMMANDS:
    print("⚠️ Warning: ALLOWED_COMMANDS environment variable is not set. All commands will be rejected.")

@mcp.tool
async def execute_shell_command(command: str, timeout: int = 30) -> Dict[str, Any]:
    """
    Execute a shell command on the Linux server and return the result (only whitelisted commands allowed).
    Args:
        command (str): The command to execute.
        timeout (int): Timeout in seconds, default is 30.
    Returns:
        Dict[str, Any]: A dictionary containing 'command', 'exit_code', 'stdout', 'stderr', or 'error'.
    """
    if not command.strip():
        return {"error": "Command cannot be empty"}

    # Parse command to get the base command name
    try:
        cmd_tokens = shlex.split(command)
        if not cmd_tokens:
            return {"error": "Invalid command format"}
        cmd_name = os.path.basename(cmd_tokens[0])  # Prevent path traversal
    except Exception as e:
        return {"error": f"Command parsing failed: {str(e)}"}

    # Check if command is allowed
    if cmd_name not in ALLOWED_COMMANDS:
        return {
            "error": f"Command '{cmd_name}' is not in the allowed list",
            "allowed_commands": sorted(list(ALLOWED_COMMANDS)),
            "provided_command": command
        }

    # Execute the command
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL
        )

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return {
                "command": command,
                "exit_code": proc.returncode,
                "stdout": stdout.decode('utf-8', errors='replace').strip(),
                "stderr": stderr.decode('utf-8', errors='replace').strip()
            }
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return {"error": "Command execution timed out", "timeout": timeout}

    except Exception as e:
        return {"error": f"Execution failed: {str(e)}"}


@mcp.tool
async def list_allowed_commands() -> Dict[str, Any]:
    """
    List all commands that are permitted for execution (whitelist).
    Returns:
        Dict[str, Any]: A dictionary with the key 'allowed_commands' containing the sorted list.
    """
    return {
        "allowed_commands": sorted(list(ALLOWED_COMMANDS)),
        "count": len(ALLOWED_COMMANDS),
        "description": "These are the only commands that can be executed via execute_shell_command."
    }


@mcp.tool
async def list_all_functions() -> Dict[str, Any]:
    """
    List all available functions/tools in this MCP server.
    Returns:
        Dict[str, Any]: A dictionary listing all tools with their names and descriptions.
    """
    functions = []
    for tool in mcp.tools:
        functions.append({
            "name": tool.name,
            "description": tool.description or "No description available."
        })

    return {
        "available_functions": functions,
        "total_count": len(functions),
        "server_name": mcp.name
    }


if __name__ == "__main__":
    print(f"🚀 Starting MCP server: {mcp.name}")
    print(f"🌐 Listening on http://{settings.host}:{settings.port}")
    if ALLOWED_COMMANDS:
        print(f"✅ Allowed commands: {', '.join(sorted(ALLOWED_COMMANDS))}")
    else:
        print("❌ No allowed commands configured (ALLOWED_COMMANDS is empty)")

    # Run the MCP server
    mcp.run(transport="streamable-http")