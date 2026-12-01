import { useState } from "react";
import Markdown from "react-markdown";
import Toledo from "./assets/toledo.png";
import "./index.css";

const apiUrl = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function App() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const sourceLinks = new Map();

  for (const source of result?.sources ?? []) {
    const key = `${source.url}|${source.catalog_year}`;
    const title = sourceLinks.has(key) ? "UToledo catalog" : source.title; // Show each catalog page once per year.
    sourceLinks.set(key, { ...source, title });
  }

  function resetChat() {
    setQuestion("");
    setResult(null);
    setError("");
  }

  async function handleSubmit(event) {
    event.preventDefault(); // Keep the page open when the form submits.
    const text = question.trim();
    if (!text || loading) return;

    setLoading(true);
    setResult(null);
    setError("");

    try {
      const response = await fetch(`${apiUrl}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: text }),
      });
      const data = await response.json();
      if (!response.ok) {
        setError(typeof data.detail === "string" ? data.detail : "RocketBot couldn't answer that question.");
        return;
      }
      setResult(data);
    } catch {
      setError("Couldn't reach RocketBot. Check that the backend is running and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app">
      <div className="sidebar">
        <button className="new-chat-button" onClick={resetChat} disabled={loading}>+ New Chat</button>

        <p className="history-title">HISTORY</p>
      </div>

      <div className="main-content">
        <div className="chat-container">
          <img src={Toledo} className="toledo-logo" alt="The University of Toledo" />

          <h1>Rocket Bot</h1>

          <p className="description">
            Ask about courses, prerequisites, requirements, or university
            information.
          </p>

          <form className="input-box" onSubmit={handleSubmit}>
            <textarea
              className="question-input"
              placeholder="Ask RocketBot..."
              aria-label="Question for RocketBot"
              rows="4"
              maxLength={2000}
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              disabled={loading}
            />

            <div className="send-container">
              <button className="send-button" type="submit" disabled={loading || !question.trim()}>
                {loading ? "Sending…" : "Send"}
              </button>
            </div>
          </form>

          {error && <p className="answer-panel" role="alert">{error}</p>}
          {result && (
            <section className="answer-panel" aria-label="RocketBot answer" aria-live="polite">
              <div className="answer-body">
                <Markdown skipHtml disallowedElements={["a", "img"]} unwrapDisallowed components={{ h1: "h2" }}>
                  {result.answer}
                </Markdown>
              </div>
              {sourceLinks.size > 0 && (
                <footer className="answer-sources">
                  <h2>Sources</h2>
                  <ul>
                    {Array.from(sourceLinks, ([key, source]) => (
                      <li key={key}>
                        <a href={source.url}>{source.title}</a>
                        <span>{source.catalog_year}</span>
                      </li>
                    ))}
                  </ul>
                </footer>
              )}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;
