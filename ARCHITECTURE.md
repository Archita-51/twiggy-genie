# Twiggy Genie – System Architecture

## 1. Overview

Twiggy Genie is an AI-powered food ordering application that allows users to search for restaurants, explore menus, manage a shopping cart and place orders using natural-language conversations.

The application combines a React frontend, Python FastAPI services, Google Gemini and the Model Context Protocol (MCP).

## 2. High-Level Architecture

```mermaid
flowchart TD
    U[User] --> F[React Frontend]
    F -->|Generate demo token| B[FastAPI Backend]
    F -->|Chat and cart requests| W[FastAPI Web Bridge]
    W -->|Gemini API| G[Google Gemini]
    W -->|MCP Client| M[MCP Server]
    M -->|REST API requests| B
    B --> D[Restaurant and Dish Data]
    B --> C[Cart and Order Management]
    G -->|Tool selection and response| W
    W -->|Streaming responses| F
    C --> B
```

## 3. Main Components

### 3.1 Frontend – React and Vite

**Location:** `frontend/`

The frontend provides the user interface for interacting with Twiggy Genie.

Responsibilities:
- Provides the conversational chat interface.
- Sends user messages to the web bridge.
- Displays Genie responses and tool execution information.
- Displays cart information.
- Automatically requests a demo access token and establishes a session.
- Provides an interactive food-ordering experience.

Main file:
- `frontend/src/App.jsx`

### 3.2 Commerce Backend – FastAPI

**Location:** `backend/`

The commerce backend manages the application's food data and ordering operations.

Responsibilities:
- Restaurant search by city and cuisine.
- Retrieving restaurant menus.
- Managing user carts.
- Validating dietary preferences and allergens.
- Enforcing cart budget restrictions.
- Previewing and placing orders.
- Managing order-related operations.

Main files:
- `backend/main.py`
- `backend/data_loader.py`

The backend uses in-memory Python dictionaries for carts, orders and authentication-related state, with restaurant and dish information loaded through the data loader.

### 3.3 MCP Server – Model Context Protocol

**Location:** `mcp_server/`

The MCP server exposes backend functionality as tools that can be discovered and called by an AI client.

Available tools include:

- `greet`
- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

The MCP server uses Streamable HTTP transport and bearer-token authentication.

It verifies access tokens through the backend authentication endpoint before allowing authenticated tool operations.

Main file:
- `mcp_server/server.py`

### 3.4 AI Agent – Google Gemini

**Files:** `web_app.py` and `agent.py`

Google Gemini powers the conversational food assistant.

Responsibilities:
- Understands natural-language food requests.
- Selects relevant MCP tools.
- Processes tool results.
- Generates conversational responses.
- Helps users find suitable restaurants and dishes.
- Supports cart management and order confirmation.

The web bridge converts discovered MCP tool definitions into Gemini function declarations so the model can request the appropriate operations.

The application uses the configured Gemini model `gemini-3.5-flash-lite`.

### 3.5 Web Bridge – FastAPI

**File:** `web_app.py`

The web bridge connects the React frontend, Gemini and the remote MCP server.

Responsibilities:
- Establishes authenticated MCP sessions.
- Maintains conversation history for each session.
- Provides chat and cart endpoints.
- Sends user messages to Gemini.
- Executes MCP tool calls requested by Gemini.
- Streams status updates, tool information and responses to the frontend.

The bridge uses Server-Sent Events (SSE) for streaming chat responses.

## 4. Application Workflow

### Step 1 – Demo Connection

1. The user opens the React application.
2. The frontend requests a demo access token from the backend.
3. The frontend sends the token to the web bridge.
4. The bridge connects to the MCP server.
5. The MCP server verifies the token through the backend.
6. A session is created for the conversation.

### Step 2 – Food Discovery

1. The user enters a food request.
2. The frontend sends the message to the web bridge.
3. Gemini interprets the request.
4. Gemini selects an appropriate MCP tool.
5. The MCP server executes the requested operation through the backend.
6. The result is returned to Gemini.
7. Genie presents the response to the user.

### Step 3 – Cart Management

1. The user selects a dish.
2. Gemini invokes the `add_to_cart` tool.
3. The backend validates dietary preferences, allergens, restaurant availability and budget.
4. The updated cart is returned to the frontend.

### Step 4 – Order Placement

1. The user requests an order preview.
2. Genie retrieves the cart details using `preview_order`.
3. The user reviews the order.
4. Genie requires explicit confirmation before placing it.
5. The `place_order` tool submits the confirmed order.
6. The backend returns the order result.

## 5. Authentication and Security

- The application uses bearer tokens for authenticated MCP communication.
- The MCP server verifies tokens through the backend.
- User-specific cart and order operations use the authenticated user identity.
- Dietary preferences, allergen restrictions and budget limits are validated by the backend.
- The Gemini API key is configured through environment variables.
- API keys and secrets should never be committed to the public repository.

## 6. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Integration | Google GenAI SDK |
| Tool Integration | Model Context Protocol |
| Authentication | Bearer Tokens |
| API Server | Uvicorn |
| Data Validation | Pydantic |
| HTTP Client | httpx2 |
| Deployment | Render |

## 7. Project Structure

```text
twiggy-genie/
│
├── backend/
│   ├── main.py
│   └── data_loader.py
│
├── data/
│
├── frontend/
│   └── src/
│       └── App.jsx
│
├── mcp_server/
│   └── server.py
│
├── tests/
│
├── agent.py
├── web_app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── ARCHITECTURE.md
```

## 8. Deployment Architecture

The application is deployed using Render services:

- **Frontend:** React application hosted on Render.
- **Web Bridge:** FastAPI service connecting the frontend, Gemini and MCP server.
- **MCP Server:** Remote MCP service providing authenticated tools.
- **Backend:** FastAPI service managing restaurant data, carts and orders.

The frontend communicates with the deployed bridge and backend through configured service URLs.

## 9. Future Improvements

- Persistent database storage for users, carts and orders.
- User registration and account management.
- Improved error handling and monitoring.
- Real-time order status updates.
- Payment gateway integration.
- More advanced food recommendations.

---

**Twiggy Genie** demonstrates how conversational AI, FastAPI and MCP can work together to build an interactive food discovery and ordering application.
