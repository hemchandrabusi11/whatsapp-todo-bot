import os
import openai
from memory import session_memory
from sheets_helper import SheetsHelper
import datetime

# Initialize OpenAI Client (Compatible with OpenRouter)
client = openai.OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"),
)

MODEL_NAME = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o")

sheets = SheetsHelper()

def analyze_intent(user_id, user_message):
    # Retrieve history
    history = session_memory.get_history(user_id)
    
    # Add current message to history
    session_memory.add_message(user_id, "user", user_message)
    
    # Prepare messages for API
    messages = [
        {"role": "system", "content": f"""You are a helpful To-Do List Assistant. 
        Current Date: {datetime.date.today()}
        
        Your goal is to help the user manage their tasks in Google Sheets.
        
        Capabilities:
        1. Add Task: If the user wants to add a task, extract the task details.
        2. Get Tasks: If the user asking about what needs to be done, list the tasks.
        3. Chat: If it's general conversation, just reply politely.
        
        You have access to tools. You must decide whether to call a function or just reply.
        If you call a function, the output will be returned to you to generate the final response.
        """}
    ]
    
    # Add conversation history
    messages.extend(history)
    
    try:
        # Define tools
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "add_task",
                    "description": "Add a new task to the to-do list",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "task_text": {
                                "type": "string",
                                "description": "The task content, e.g., 'Buy milk'"
                            }
                        },
                        "required": ["task_text"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_tasks",
                    "description": "Retrieve the list of current tasks",
                     "parameters": {
                        "type": "object",
                        "properties": {},
                    }
                }
            }
        ]
        
        extra_headers = {
            "HTTP-Referer": "https://antigravity.dev", # Required by OpenRouter
            "X-Title": "WhatsApp To-Do Bot"
        }

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            extra_headers=extra_headers
        )

        response_message = response.choices[0].message
        
        # Handle function calls
        if response_message.tool_calls:
            for tool_call in response_message.tool_calls:
                function_name = tool_call.function.name
                arguments = eval(tool_call.function.arguments) # Be careful with eval in prod, simpler json.loads preferred
                import json
                arguments = json.loads(tool_call.function.arguments)

                function_response = None
                if function_name == "add_task":
                    function_response = sheets.add_task(arguments.get("task_text"))
                elif function_name == "get_tasks":
                    function_response = sheets.get_tasks()
                
                # Append tool result to messages
                messages.append(response_message)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": function_name,
                    "content": str(function_response)
                })
            
            # Get final response from model
            final_response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                extra_headers=extra_headers
            )
            bot_reply = final_response.choices[0].message.content
        else:
            bot_reply = response_message.content

        # Save bot reply to history
        session_memory.add_message(user_id, "assistant", bot_reply)
        
        return bot_reply

    except Exception as e:
        print(f"Error in analyze_intent: {e}")
        return "Sorry, I encountered an error processing your request."
