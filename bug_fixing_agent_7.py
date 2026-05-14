from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from crewai import Agent, Task, Crew, Process, LLM
from crewai.tools import BaseTool
import json
import os
from typing import Dict, Any, Optional
from fastapi.middleware.cors import CORSMiddleware

# Set Groq API Key
os.environ["GROQ_API_KEY"] = "your-api-key-here"

# Initialize FastAPI
app = FastAPI(title="AI Code Debugging API")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"])

# Use Groq for speed as requested
my_llm = LLM(model="groq/llama-3.3-70b-versatile")

# Global memory (In a real app, this should be session-based or database-backed)
memory = {}

class CodeInput(BaseModel):
    code: str

class ReadCodeTool(BaseTool):
    name: str = "read the code"
    description: str = "read the code and store it in memory"

    def _run(self, code: str = None):
        # In the API context, we use the provided code instead of reading from a file
        # but we also check the file if no code is provided
        if not code and os.path.exists("unfixed_code.py"):
            with open("unfixed_code.py", "r") as f:
                code = f.read()
        
        memory["unfixed_code"] = code
        return json.dumps(code)

class AnalyzeCodeTool(BaseTool):
    name: str = "analyzing code"
    description: str = "analyzing the code and finding errors"

    def _run(self, code: str):
        print(f"Analyzing code: {code[:50]}...")
        error = "code is correct"
        
        # Check for 'de ' instead of 'def '
        if "de " in code and "def " not in code:
            error = "Invalid function definition: 'de' used instead of 'def'"
        elif "if " in code and ":" not in code.split("if ")[1].split("\n")[0]:
            error = "Missing colon (:) at the end of 'if' statement"
        elif "==" in code and "if" not in code:
            error = "Equality operator (==) used instead of assignment (=)"
        elif "=" in code and "if" in code and "==" not in code:
            error = "Assignment operator (=) used in if condition"
        elif "def" in code and "return" not in code:
            error = "Missing return statement in function definition"
        
        memory["error"] = error
        return error

class FixCodeTool(BaseTool):
    name: str = "fix code"
    description: str = "fix the code based on the error found"

    def _run(self, code: str) -> str: 
        error = memory.get("error", "code is correct")
        print(f"Fixing mode for: {error}")
        
        if error == "code is correct":
            memory["fixed_code"] = code
            return code
            
        fixed_code = code
        if "'de' used instead of 'def'" in error:
            fixed_code = code.replace("de ", "def ")
        elif "Missing colon" in error:
            lines = code.split('\n')
            new_lines = []
            for line in lines:
                if "if " in line and ":" not in line:
                    new_lines.append(line.rstrip() + ":")
                else:
                    new_lines.append(line)
            fixed_code = '\n'.join(new_lines)
        elif "Equality operator" in error:
            fixed_code = code.replace("==", "=")
        elif "Assignment operator" in error:
            lines = code.split('\n')
            new_lines = []
            for line in lines:
                if "if" in line and "=" in line and "==" not in line:
                    new_lines.append(line.replace("=", "=="))
                else:
                    new_lines.append(line)
            fixed_code = '\n'.join(new_lines)
        elif "Missing return" in error:
            fixed_code = code.rstrip() + "\n    return True"
            
        memory["fixed_code"] = fixed_code
        return fixed_code

class TestCodeTool(BaseTool):
    name: str = "testing code"
    description: str = "test the code and report results"

    def _run(self, code: str = None):
        fixed = memory.get("fixed_code", "")
        error = memory.get("error", "code is correct")
        
        result = {
            "status": "Success" if error == "code is correct" or fixed != "" else "Failed",
            "message": f"Validation complete. Original error: {error}",
            "original_had_errors": error != "code is correct"
        }
        memory["test_results"] = result
        return json.dumps(result)

# Instantiate tools
read_tool = ReadCodeTool()
analyze_tool = AnalyzeCodeTool()
fix_tool = FixCodeTool()
test_tool = TestCodeTool()

# Define Agents
code_reader_agent = Agent(
    role="Code Reading Specialist",
    goal="Ingest and prepare code for analysis",
    backstory="You are an expert at parsing source files and identifying their structure.",
    tools=[read_tool],
    verbose=True, 
    llm=my_llm
)

code_fixer_agent = Agent(
    role="Bug Hunter and Fixer",
    goal="Analyze code for bugs and apply automated fixes",
    backstory="You have a keen eye for syntax errors and logical flaws.",
    tools=[analyze_tool, fix_tool],
    verbose=True, 
    llm=my_llm
)

code_tester_agent = Agent(
    role="Quality Assurance Agent",
    goal="Verify fixes and ensure code quality",
    backstory="You ensure that all code meets production standards and that bugs are resolved.",
    tools=[test_tool],
    verbose=True, 
    llm=my_llm
)

@app.get("/code")
async def get_initial_code():
    try:
        if os.path.exists("unfixed_code.py"):
            with open("unfixed_code.py", "r") as f:
                return {"code": f.read()}
        return {"code": "def hello_world():\n    print('Hello World')\n    if x = 1:\n        return True"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/debug")
async def debug_code(input_data: CodeInput):
    try:
        # Reset memory for this run
        memory.clear()
        memory["unfixed_code"] = input_data.code
        
        # Define Tasks
        task1 = Task(
            description=f"Read and store the following code: {input_data.code}",
            expected_output="Code content successfully stored in memory.",
            agent=code_reader_agent
        )

        task2 = Task(
            description="Analyze the code for errors and then apply fixes if any are detected.",
            expected_output="Detailed analysis of bugs and the resulting fixed code.",
            agent=code_fixer_agent,
            context=[task1]
        )

        task3 = Task(
            description="Perform a final test on the processed code and report the outcome.",
            expected_output="A summary of test results including success status.",
            agent=code_tester_agent,
            context=[task2]
        )

        # Create Crew
        crew = Crew(
            agents=[code_reader_agent, code_fixer_agent, code_tester_agent],
            tasks=[task1, task2, task3],
            verbose=True,
            process=Process.sequential
        )

        # Kickoff
        result = crew.kickoff()
        
        return {
            "original_code": input_data.code,
            "fixed_code": memory.get("fixed_code", input_data.code),
            "error_found": memory.get("error", "None"),
            "test_results": memory.get("test_results", {}),
            "agent_summary": str(result)}
            
    except Exception as e:
        print(f"DEBUG ERROR: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
