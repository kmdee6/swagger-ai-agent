# Swagger Agent Chat

A Python-powered chatbot that can search and query Swagger/OpenAPI specifications for multiple services using OpenAI's `agents` module.  
It supports both **demo mode** (using local Swagger JSON) and **private mode** (retrieving live Swagger docs via authenticated API calls).  
The app runs a Gradio chat interface, allowing you to ask natural-language questions about your APIs.

---

## Features

- 🔍 **Semantic endpoint search** — Uses embeddings to find the most relevant API endpoints for your query.
- 🛠 **Multiple tools** — Get available services, read Swagger snippets, and search API endpoints.
- ⚙ **Customizable Swagger data** — Load your own Swagger JSON for any services.
- 🧠 **OpenAI integration** — Uses GPT models for natural language understanding and tool-based reasoning.
- 💻 **Gradio UI** — Simple web interface for chatting with your Swagger Agent.

---

## Requirements

- Python 3.10+
- OpenAI API key
- (Optional) AWS Cognito credentials for **private mode**
- `pip install` dependencies from `requirements.txt`

Example `requirements.txt`:
```
aiohttp
asyncio
base64
dotenv
gradio
nest_asyncio
numpy
openai
playwright
requests
```

---

## Setup

### 1. Clone the repository
```bash
git clone https://github.com/yourusername/swagger-agent-chat.git
cd swagger-agent-chat
```

### 2. Install dependencies (if running locally)
```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the root folder.

#### Demo mode (default)
```env
OPENAI_API_KEY=your_openai_key
USE_REAL_API=false
```

#### Private mode (Cognito + real Swagger retrieval)
```env
OPENAI_API_KEY=your_openai_key
USE_REAL_API=true
COGNITO_CLIENT_ID=xxxx
COGNITO_USERNAME=xxxx
COGNITO_PASSWORD=xxxx
COGNITO_REDIRECT_URI=https://example.com/callback
COGNITO_DOMAIN=your-domain.auth.region.amazoncognito.com
COGNITO_SCOPE=openid
```

---

## Running the App

You can run the project **locally** or using **Docker**.

---

### **Option 1: Local Execution**

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Make sure your `.env` file is configured (see **Setup** section).

3. Run:
```bash
python swagger_agent.py
```

4. The app will be available at:
```
http://0.0.0.0:7860
```

---

### **Option 2: Docker Execution** (Recommended)

The provided `Dockerfile` builds a lightweight Python 3.12 container with Playwright + Chromium for automation support.

1. **Build the Docker image**:
```bash
docker build -t swagger-agent .
```

2. **Run the container**:
```bash
docker run --rm -p 7860:7860 --env-file .env swagger-agent
```

3. Access the app at:
```
http://localhost:7860
```

---

**Note:**  
- In **demo mode**, ensure `mock_swagger_data.json` exists or let the app auto-generate it.
- In **private mode**, all required Cognito variables must be set in `.env`.
- If running in **Docker**, Playwright and Chromium are already installed for you via the Dockerfile.

---

## Customizing / Adding Swagger JSON

You can load **any Swagger/OpenAPI spec** into the chatbot.

### **Option 1: Demo Mode (local file)**

1. Place your Swagger JSONs into a single dictionary structure:
```json
{
  "my-service": {
    "paths": {
      "/example": {
        "GET": {
          "summary": "Example endpoint",
          "description": "Returns some example data."
        }
      }
    }
  },
  "another-service": {
    "paths": {
      "/users": {
        "POST": {
          "summary": "Create a new user",
          "description": "Adds a new user to the system."
        }
      }
    }
  }
}
```

2. Save it as `mock_swagger_data.json` in the project root.

3. Set in `.env`:
```env
USE_REAL_API=false
```

4. Start the app — it will load your JSON and use it for searches.

---

### **Option 2: Private Mode (fetch live Swagger docs)**

- Implement the missing private functions in `get_swagger_json()`:
  - `get_auth_code()`
  - `get_swagger_service_names()`
  - `retrieve_swagger_doc(service, access_token)`
- These should authenticate with your API gateway / documentation source and return the Swagger JSON.
- Set `USE_REAL_API=true` in `.env` and provide the Cognito details.

---

## How It Works

1. **Swagger JSON Load**  
   On startup, the app loads Swagger definitions from either:
   - `mock_swagger_data.json` (demo mode)
   - Live API calls (private mode)

2. **Embedding + Search**  
   All endpoints are embedded via OpenAI's `text-embedding-3-small` model for semantic search.

3. **Agent-Oriented Conversation**  
   The `Agent` uses tools:
   - `get_available_services` — List loaded services
   - `read_swagger_snippet` — Get the full Swagger JSON for a service
   - `search_api_endpoints` — Find relevant endpoints for a query

4. **Gradio UI**  
   Chatbot interface lets you type questions like:
   ```
   How do I create a user in analytics-service?
   ```
   and receive endpoint suggestions.

---

## Example Usage

**Query:**
```
Show me all GET endpoints for demo-service.
```

**Response:**
```
Service: demo-service
Method: GET
Path: /example
Summary: Get example data
Description: Returns a sample response for demo purposes.
```

---

MIT License — feel free to fork, modify, and share.
