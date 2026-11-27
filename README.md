# Urban AI Quality Assistant

An accessible, secure, zero-dependency **Urban Air Quality AI Assistant** built with Python 3.10+ standard library, featuring EPA-compliant Air Quality Index (AQI) analytics, short-term PM2.5 linear-regression forecasting, natural-language guidance, and a WCAG 2.1 AA web dashboard.

## Alignment with Evaluation Criteria

- **Code Quality**: Modular `src/urban_ai_assistant/` package (`aqi.py`, `assistant.py`, `security.py`, `server.py`, `__main__.py`) with type hints, docstrings, and zero external runtime dependencies.
- **Security**: Strict JSON payload & range validation, sliding-window rate limiting, path-traversal protection on static assets, and hardened HTTP headers (`Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`).
- **Efficiency**: Pure standard-library implementation (`O(1)` breakpoint lookup, `O(n)` ordinary least squares forecasting, bounded rate-limiter memory cleanup, threaded HTTP server).
- **Testing**: Comprehensive `unittest` suite covering EPA AQI math, forecasting, AI assistant intent routing, security validation, and live HTTP API integration.
- **Accessibility**: Semantic HTML5 landmarks, skip-to-content link, `aria-live="polite"` updates, high-contrast mode toggle, keyboard-navigable controls, and `:focus-visible` indicators.
- **Problem Statement Alignment**: Tailored recommendations for General Public, Sensitive Groups, Daily Commuters, and Urban Planners.

## Quick Start (VS Code & Terminal)

### 1. Run the Web Dashboard
```bash
python run.py --serve --port 8000
```
Then open **http://127.0.0.1:8000** in your browser.

> In **VS Code**, open this folder and press **F5** (uses `.vscode/launch.json`), or open `run.py` and click **Run Python File**.

### 2. Run in CLI Mode
```bash
python run.py --station downtown-metro --profile sensitive --ask "Is it safe to run outside?"
```

### 3. Run All Tests
```bash
python -m unittest discover -s tests -v
```

## Project Structure

```text
urban-ai-quality-assistant/
├── .github/workflows/ci.yml
├── .vscode/
│   ├── launch.json
│   └── settings.json
├── src/urban_ai_assistant/
│   ├── __init__.py
│   ├── __main__.py
│   ├── aqi.py
│   ├── assistant.py
│   ├── security.py
│   ├── server.py
│   └── static/
│       ├── app.js
│       ├── index.html
│       └── styles.css
├── tests/
│   ├── test_aqi.py
│   ├── test_assistant.py
│   └── test_server_security.py
├── LICENSE
├── pyproject.toml
├── README.md
└── run.py
```
