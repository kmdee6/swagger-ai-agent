import os
import json
import base64
import hashlib
import urllib
import asyncio
import requests
import aiohttp
import numpy as np
import nest_asyncio
from dotenv import load_dotenv
from playwright.async_api import async_playwright
from agents import Agent, ModelSettings, Runner, trace, function_tool
from openai import AsyncOpenAI
from openai.types import CreateEmbeddingResponse
import gradio

# Globals
swagger_agent = None
swagger_data = {}
service_names = []
USE_REAL_API = os.environ.get("USE_REAL_API", "false").lower() == "true"

# ----------------------------
# Tools
# ----------------------------
@function_tool
async def search_api_endpoints(query: str) -> list[dict]:
    """
    Search all Swagger endpoints semantically for a given user query.
    """
    client = AsyncOpenAI()
    
    with open("swagger_data.json") as f:
        data = json.load(f)

    entries = []
    texts_to_embed = []

    for service_name, swagger in data.items():
        paths = swagger.get("paths", {})
        for path, methods in paths.items():
            for method, meta in methods.items():
                summary = meta.get("summary", "")
                description = meta.get("description", "")
                full_text = f"{summary} {description} {method.upper()} {path} in {service_name}"
                entries.append({
                    "service": service_name,
                    "path": path,
                    "method": method.upper(),
                    "summary": summary,
                    "description": description,
                    "full_text": full_text
                })
                texts_to_embed.append(full_text)

    # Embed the query
    query_embedding_resp: CreateEmbeddingResponse = await client.embeddings.create(
        input=[query],
        model="text-embedding-3-small"
    )
    query_vector = np.array(query_embedding_resp.data[0].embedding)

    # Embed all endpoint texts
    endpoint_embeddings_resp: CreateEmbeddingResponse = await client.embeddings.create(
        input=texts_to_embed,
        model="text-embedding-3-small"
    )

    # Compute cosine similarity
    results = []
    for entry, record in zip(entries, endpoint_embeddings_resp.data):
        endpoint_vector = np.array(record.embedding)
        score = np.dot(query_vector, endpoint_vector) / (
            np.linalg.norm(query_vector) * np.linalg.norm(endpoint_vector)
        )
        results.append((entry, score))

    # Return top 5
    top = sorted(results, key=lambda x: x[1], reverse=True)[:5]
    return [
        {
            "service": e["service"],
            "method": e["method"],
            "path": e["path"],
            "summary": e["summary"],
            "description": e["description"]
        } for e, _ in top
    ]


# ----------------------------
# Safe get_swagger_json
# ----------------------------
async def get_swagger_json() -> dict:
    """
    Retrieves Swagger JSON for all services.
    Demo mode: loads mock Swagger data from local file.
    Private mode: real Cognito + API calls (private code not in public repo).
    """
    print(f"get_swagger_json invocation (USE_REAL_API={USE_REAL_API})")
    load_dotenv(override=True)

    if not USE_REAL_API:
        # DEMO MODE
        mock_file = "mock_swagger_data.json"
        if not os.path.exists(mock_file):
            mock_data = {
                "demo-service": {
                    "paths": {
                        "/example": {
                            "GET": {
                                "summary": "Get example data",
                                "description": "Returns a sample response for demo purposes."
                            }
                        },
                        "/users": {
                            "POST": {
                                "summary": "Create a user",
                                "description": "Adds a new user to the demo service."
                            }
                        }
                    }
                },
                "analytics-service": {
                    "paths": {
                        "/metrics": {
                            "GET": {
                                "summary": "Fetch metrics",
                                "description": "Retrieves demo analytics metrics."
                            }
                        }
                    }
                }
            }
            with open(mock_file, "w") as f:
                json.dump(mock_data, f, indent=2)

        with open(mock_file) as f:
            return json.load(f)

    # PRIVATE MODE (real implementation)
    client_id = os.environ.get("COGNITO_CLIENT_ID")
    username = os.environ.get("COGNITO_USERNAME")
    password = os.environ.get("COGNITO_PASSWORD")
    redirect_uri = os.environ.get("COGNITO_REDIRECT_URI")
    domain = os.environ.get("COGNITO_DOMAIN")
    scope = os.environ.get("COGNITO_SCOPE")

    if not all([client_id, username, password, redirect_uri, domain, scope]):
        raise RuntimeError("Missing Cognito configuration in environment variables.")

    def generate_pkce():
        code_verifier = base64.urlsafe_b64encode(os.urandom(40)).rstrip(b'=').decode()
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b'=').decode()
        return code_verifier, code_challenge

    code_verifier, code_challenge = generate_pkce()

    async def get_auth_code():
        raise NotImplementedError("Private login automation not included in public repo.")

    def exchange_code_for_token(code):
        token_url = f"https://{domain}/oauth2/token"
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        data = {
            "grant_type": "authorization_code",
            "client_id": client_id,
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier
        }
        response = requests.post(token_url, headers=headers, data=data)
        response.raise_for_status()
        return response.json()

    def get_swagger_service_names(access_token):
        raise NotImplementedError("Private Swagger service list retrieval not included in public repo.")

    async def retrieve_swagger_doc(service: str, access_token: str) -> dict:
        raise NotImplementedError("Private Swagger doc retrieval not included in public repo.")

    code = await get_auth_code()
    tokens = exchange_code_for_token(code)
    access_token = tokens["access_token"]

    services = get_swagger_service_names(access_token)
    global service_names
    service_names = [doc["name"] for doc in services["docs"]]
    tasks = [retrieve_swagger_doc(doc["name"], access_token) for doc in services["docs"]]
    results = await asyncio.gather(*tasks)

    return dict(zip(service_names, results))


# ----------------------------
# Other tools
# ----------------------------
nest_asyncio.apply()

@function_tool
async def get_available_services() -> list[str]:
    return service_names or []


# ----------------------------
# Agent preparation
# ----------------------------
async def prepare_agent():
    global swagger_agent, swagger_data

    swagger_data = await get_swagger_json()

    with open("swagger_data.json", "w") as f:
        json.dump(swagger_data, f)

    @function_tool
    async def read_swagger_snippet(service_name: str = "") -> dict:
        """
        Reads Swagger JSON for the given service from swagger_data.json.
        """
        with open("swagger_data.json") as f:
            data = json.load(f)

        return data.get(service_name, data if not service_name else {})

    tools = [get_available_services, read_swagger_snippet, search_api_endpoints]

    swagger_agent = Agent(
        name="Swagger Agent",
        instructions=(
            "You are a helpful assistant for answering questions about APIs.\n"
            "Always use the provided tools to search and fetch Swagger data.\n"
            "Steps:\n"
            "1. search_api_endpoints -> find relevant endpoints.\n"
            "2. Identify the service name.\n"
            "3. read_swagger_snippet -> fetch full details for that service.\n"
        ),
        model="gpt-4o-mini",
        tools=tools,
        model_settings=ModelSettings(tool_choice="auto")
    )


# ----------------------------
# Chat function
# ----------------------------
async def chat(message, history):
    if swagger_agent is None:
        return "Swagger agent is not ready yet. Please try again shortly."

    with trace("SwaggerBot"):
        response = await Runner.run(swagger_agent, message)
        return response.final_output


# ----------------------------
# Main
# ----------------------------
async def main():
    await prepare_agent()

    demo = gradio.ChatInterface(
        fn=chat,
        type="messages",
        title="Swagger Agent Chat",
        description="Ask questions about the demo APIs."
    )

    demo.launch(server_name="0.0.0.0", server_port=7860)


if __name__ == "__main__":
    with trace("Main thread for swagger-bot"):
        asyncio.run(main())
