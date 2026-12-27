
import { useState } from "react";
import {
  ShoppingCart, Send, Utensils, Bot, User, RefreshCw,
  CheckCircle, LoaderCircle, Plug, Package
} from "lucide-react";
import "./App.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8002";
const BACKEND = "https://twiggy-backend-2l7o.onrender.com";

export default function App() {
  const [sessionId, setSessionId] = useState("");
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [cart, setCart] = useState(null);
  const [sending, setSending] = useState(false);
  const [status, setStatus] = useState("");

  const suggestions = [
    "Find vegetarian restaurants in Hyderabad",
    "Show me spicy food under ₹300",
    "Find restaurants that deliver quickly",
    "Show my cart"
  ];

  async function refreshCart(id = sessionId) {
    if (!id) return;

    try {
      const response = await fetch(`${API}/api/cart/${id}`);
      if (response.ok) {
        setCart(await response.json());
      }
    } catch (error) {
      console.error("Cart refresh failed:", error);
    }
  }

  async function connect() {
    setConnecting(true);
    setStatus("Generating demo access...");

    try {
      // Step 1: Generate a demo access token from the backend
      const tokenResponse = await fetch(
        `${BACKEND}/api/eval/token`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            diet: "veg",
            allergens: [],
            city: "Hyderabad",
            budget: 500
          })
        }
      );

      const tokenData = await tokenResponse.json();

      if (!tokenResponse.ok) {
        throw new Error(
          tokenData.detail || "Could not generate demo access"
        );
      }

      const accessToken = tokenData.access_token;

      if (!accessToken) {
        throw new Error("Access token was not received");
      }

      // Step 2: Connect through the existing bridge
      setStatus("Connecting to Twiggy Genie...");

      const response = await fetch(`${API}/api/connect`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          token: accessToken
        })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Connection failed");
      }

      setSessionId(data.session_id);
      setConnected(true);

      setMessages([{
        role: "assistant",
        text: "Hello! I'm Twiggy Genie. What would you like to eat today?"
      }]);

      setStatus("Connected successfully");

      await refreshCart(data.session_id);

    } catch (error) {
      console.error("Connection failed:", error);
      setStatus(error.message);
    } finally {
      setConnecting(false);
    }
  }

  async function sendMessage(message = input) {
    const text = message.trim();

    if (!text || !connected || sending) return;

    setInput("");
    setSending(true);
    setStatus("Genie is thinking...");

    const userMessage = {
      role: "user",
      text
    };

    const assistantMessage = {
      role: "assistant",
      text: "",
      tools: []
    };

    setMessages(prev => [
      ...prev,
      userMessage,
      assistantMessage
    ]);

    const updateLast = (update) => {
      setMessages(prev => {
        const copy = [...prev];
        const last = copy.length - 1;

        copy[last] = {
          ...copy[last],
          ...update(copy[last])
        };

        return copy;
      });
    };

    try {
      const response = await fetch(`${API}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          session_id: sessionId,
          message: text
        })
      });

      if (!response.ok || !response.body) {
        throw new Error("Could not connect to the chat service.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();

        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split("\n\n");
        buffer = events.pop() || "";

        for (const eventBlock of events) {
          const lines = eventBlock.split("\n");

          const eventName = lines.find(line =>
            line.startsWith("event:")
          )?.slice(6).trim();

          const dataLine = lines.find(line =>
            line.startsWith("data:")
          );

          if (!eventName || !dataLine) continue;

          let data;

          try {
            data = JSON.parse(dataLine.slice(5).trim());
          } catch {
            continue;
          }

          if (eventName === "status") {
            setStatus(data.message || "");
          }

          if (eventName === "text") {
            updateLast(old => ({
              text: old.text + (data.text || "")
            }));
          }

          if (eventName === "tool_start") {
            updateLast(old => ({
              tools: [
                ...(old.tools || []),
                {
                  name: data.name,
                  arguments: data.arguments,
                  running: true
                }
              ]
            }));
          }

          if (eventName === "tool_result") {
            updateLast(old => ({
              tools: (old.tools || []).map((tool, index) =>
                index === (old.tools || []).length - 1
                  ? {
                      ...tool,
                      result: data.result,
                      running: false
                    }
                  : tool
              )
            }));
          }

          if (eventName === "cart_refresh") {
            await refreshCart();
          }

          if (eventName === "error") {
            updateLast(old => ({
              text: old.text + `\n\nError: ${data.message}`
            }));
          }

          if (eventName === "done") {
            setStatus(
              data.success ? "Ready" : "Something went wrong"
            );

            await refreshCart();
          }
        }
      }

    } catch (error) {
      updateLast(old => ({
        text: old.text ||
          `Sorry, something went wrong: ${error.message}`
      }));

      setStatus("Connection error");

    } finally {
      setSending(false);
    }
  }

  function cartItems() {
    if (!cart) return [];
    if (Array.isArray(cart)) return cart;
    if (Array.isArray(cart.items)) return cart.items;
    if (Array.isArray(cart.cart?.items)) return cart.cart.items;

    return [];
  }

  function money(value) {
    const number = Number(value);

    return Number.isFinite(number)
      ? `₹${number}`
      : "—";
  }

  return (
    <div className="app-shell">

      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">
            <Utensils size={22} />
          </div>

          <div>
            <h1>Twiggy Genie</h1>
            <span>Your AI food ordering assistant</span>
          </div>
        </div>

        <div className={`connection ${connected ? "online" : ""}`}>
          <span className="connection-dot" />
          {connected ? "Connected" : "Not connected"}
        </div>
      </header>

      {!connected ? (

        <main className="connect-screen">
          <div className="connect-card">

            <div className="large-icon">
              <Plug size={30} />
            </div>

            <h2>Connect to Twiggy Genie</h2>

            <p>
              Get started instantly with a secure demo session.
              No registration or manual access token required.
            </p>

            <button
              onClick={connect}
              disabled={connecting}
            >
              {connecting
                ? <LoaderCircle className="spin" />
                : <Plug size={18} />
              }

              {connecting
                ? "Connecting..."
                : "Start Demo"
              }
            </button>

            {status && (
              <p className="status-message">{status}</p>
            )}

          </div>
        </main>

      ) : (

        <main className="workspace">

          <section className="chat-panel">

            <div className="panel-heading">
              <div>
                <h2>
                  <Bot size={21} /> Chat with Genie
                </h2>

                <p>
                  Discover food, explore menus and place orders.
                </p>
              </div>
            </div>

            <div className="messages">

              {messages.map((message, index) => (

                <div
                  className={`message-row ${message.role}`}
                  key={index}
                >

                  <div className="avatar">
                    {message.role === "user"
                      ? <User size={18} />
                      : <Bot size={18} />
                    }
                  </div>

                  <div className="message-content">

                    <div className="message-bubble">
                      {message.text ||
                        (sending && index === messages.length - 1
                          ? " "
                          : "")
                      }

                      {sending &&
                        index === messages.length - 1 &&
                        !message.text && (
                          <LoaderCircle
                            className="spin"
                            size={16}
                          />
                        )
                      }
                    </div>

                    {message.tools?.map((tool, i) => (

                      <div className="tool-card" key={i}>

                        <div className="tool-title">

                          {tool.running
                            ? <LoaderCircle
                                className="spin"
                                size={15}
                              />
                            : <CheckCircle size={15} />
                          }

                          <strong>{tool.name}</strong>

                          <span>
                            {tool.running
                              ? "Running"
                              : "Completed"
                            }
                          </span>

                        </div>

                        <details>
                          <summary>View tool details</summary>

                          <pre>
                            {JSON.stringify({
                              arguments: tool.arguments,
                              result: tool.result
                            }, null, 2)}
                          </pre>
                        </details>

                      </div>

                    ))}

                  </div>
                </div>

              ))}

            </div>

            {messages.length <= 1 && (

              <div className="suggestions">
                <p>Try asking</p>

                {suggestions.map(item => (
                  <button
                    key={item}
                    onClick={() => sendMessage(item)}
                  >
                    {item}
                  </button>
                ))}

              </div>

            )}

            <form
              className="chat-input"
              onSubmit={e => {
                e.preventDefault();
                sendMessage();
              }}
            >

              <input
                value={input}
                onChange={e => setInput(e.target.value)}
                placeholder="Tell Genie what you're craving..."
                disabled={sending}
              />

              <button
                type="submit"
                disabled={sending || !input.trim()}
              >
                <Send size={19} />
              </button>

            </form>

            <div className="chat-status">
              {status}
            </div>

          </section>

          <aside className="cart-panel">

            <div className="cart-heading">

              <h2>
                <ShoppingCart size={21} /> Your cart
              </h2>

              <button
                onClick={() => refreshCart()}
                title="Refresh cart"
              >
                <RefreshCw size={17} />
              </button>

            </div>

            {cartItems().length === 0 ? (

              <div className="empty-cart">
                <Package size={38} />
                <h3>Your cart is empty</h3>
                <p>Ask Genie to find something delicious!</p>
              </div>

            ) : (

              <div className="cart-items">

                {cartItems().map((item, index) => (

                  <div
                    className="cart-item"
                    key={item.dish_id || item.id || index}
                  >

                    <div>
                      <strong>
                        {item.dish_name ||
                          item.name ||
                          item.dish ||
                          "Food item"
                        }
                      </strong>

                      <span>
                        Qty: {item.quantity || 1}
                      </span>
                    </div>

                    <strong>
                      {money(
                        item.total_price ??
                        item.subtotal ??
                        item.price
                      )}
                    </strong>

                  </div>

                ))}

              </div>

            )}

            <div className="cart-total">
              <span>Total</span>

              <strong>
                {money(
                  cart?.total_price ??
                  cart?.total ??
                  cart?.cart?.total_price ??
                  0
                )}
              </strong>
            </div>

            <p className="cart-note">
              Review your order with Genie before confirming your purchase.
            </p>

          </aside>

        </main>

      )}

    </div>
  );
}
