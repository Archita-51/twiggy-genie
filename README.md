# 🍔 Twiggy Genie – AI-Powered Food Ordering Assistant

Twiggy Genie is an AI-powered food ordering application that helps users discover food through natural-language conversations. It uses Google Gemini and the Model Context Protocol (MCP) to connect an AI assistant with food discovery, cart and ordering tools.

## 🚀 Live Demo

**Live Application:** https://twiggy-frontend-p8u3.onrender.com

**GitHub Repository:** https://github.com/Archita-51/twiggy-genie

## ✨ Features

- **Conversational Food Discovery:** Find food by chatting naturally with Genie.
- **Personalized Recommendations:** Discover dishes based on dietary preferences, budget, location and spice level.
- **Allergen Filtering:** Search for food while considering allergen restrictions.
- **MCP Tool Integration:** Connect the AI agent to backend functionality using MCP.
- **Live Shopping Cart:** Add dishes and view cart contents.
- **Order Placement:** Place food orders through the integrated backend.
- **Interactive Chat Interface:** View AI responses and tool execution.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Tool Integration | Model Context Protocol (MCP) |
| Server | Uvicorn |
| Data Validation | Pydantic |
| Deployment | Render |

## 🏗️ Project Architecture

1. Users interact with the React frontend.
2. The frontend communicates with the deployed web application bridge.
3. The bridge connects the AI agent with the MCP server.
4. MCP tools communicate with the food-ordering backend.
5. Gemini processes user requests and selects relevant tools.
6. Results are displayed in the chat, with cart and order functionality available.

## 📁 Project Structure

```text
twiggy-genie/
├── backend/
│   ├── main.py
│   └── data_loader.py
├── data/
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env
├── mcp_server/
│   └── server.py
├── tests/
├── agent.py
├── web_app.py
├── requirements.txt
├── .env.example
└── README.md
```

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.12 or later
- Node.js and npm
- Google Gemini API key

### 1. Clone the repository

```bash
git clone https://github.com/Archita-51/twiggy-genie.git
cd twiggy-genie
```

### 2. Create a Python virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

Replace the placeholder with your own Gemini API key. Never commit real API keys or secrets to GitHub.

### 5. Install frontend dependencies

```bash
cd frontend
npm install
```

Configure the frontend API URL in `frontend/.env`:

```env
VITE_API_URL=http://127.0.0.1:8002
```

### 6. Run the application

Start the backend, MCP server and web bridge using their configured startup commands in separate terminals. Start the frontend with:

```bash
npm run dev
```

Open the local Vite URL shown in the terminal.

## 💬 Example Request

Try asking Genie:

"Find spicy vegetarian food under ₹300, within 30 minutes, without peanuts."

Genie searches for suitable dishes and helps users manage their cart.

## 🎯 Project Objective

Twiggy Genie demonstrates how conversational AI and MCP-based tool integration can simplify food discovery and ordering through an interactive, intelligent application.

## 👩‍💻 Developed With

Python | React | FastAPI | Google Gemini | MCP

