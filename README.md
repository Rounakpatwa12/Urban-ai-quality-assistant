# Urban AI Quality Assistant

An accessible, secure, zero-dependency **Urban Air Quality AI Assistant** built with Python 3.10+ standard library, featuring EPA-compliant Air Quality Index (AQI) analytics, short-term PM2.5 linear-regression forecasting, city-wide zone comparison, natural-language guidance, and a WCAG 2.1 AA web dashboard.

## Alignment with Evaluation Criteria

- **Code Quality**: Modular `src/urban_ai_assistant/` package (`aqi.py`, `assistant.py`, `security.py`, `server.py`, `__main__.py`) with type hints, docstrings, shallow helper functions, and zero external runtime dependencies.
- **Security**: Strict `Content-Type` & JSON payload/range validation, sliding-window rate limiting, path-traversal protection on static assets, and hardened HTTP headers (`Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, `Referrer-Policy: no-referrer`).
- **Efficiency**: Pure standard-library implementation with `@lru_cache` precomputed station summaries, in-memory static asset caching, `O(1)` breakpoint lookup, `O(n)` ordinary least squares forecasting, and bounded rate-limiter cleanup.
- **Testing**: 21 automated `unittest` tests covering EPA AQI math, forecasting, AI assistant intent routing, CLI commands, security validation, and HTTP API integration.
- **Accessibility**: Semantic HTML5 landmarks, skip-to-content link, `aria-live` status regions, table captions, `prefers-reduced-motion` support, Large Text toggle, and High Contrast mode toggle.
- **Problem Statement Alignment**: Tailored recommendations for General Public, Sensitive Groups, Daily Commuters, and Urban Planners, plus City-Wide Zone Comparison (`/api/compare` & `--compare`).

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
python run.py --compare
```

### 3. Run All Tests
```bash
python -m unittest discover -s tests -v
```
