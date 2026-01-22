# AI System Monitor & Self-Adapting Agent

A production-ready, fully local autonomous system monitor that uses AI to detect, analyze, and respond to system failures and anomalies.

## 🎯 Project Overview

This system monitors external systems (APIs, GitHub repositories, files), detects failures or changes, uses a local LLM (Ollama) to reason about issues, decides on corrective actions, and logs every decision transparently. All processing happens locally with no paid APIs or cloud dependencies.

## 🏗️ Architecture

### Core Components

1. **Monitor Agent**: Periodically checks external systems (APIs, GitHub) and detects anomalies
2. **Reasoning Agent**: Uses Ollama LLM to analyze incidents and determine root causes
3. **Action Agent**: Decides on and executes corrective actions (notify, retry, fix, ignore)
4. **Scheduler**: Runs background jobs for monitoring and incident processing
5. **Database**: SQLite store for incidents, reasoning outputs, and decision logs

### Agent Flow

```
Monitor Agent → Detects Issue → Creates Incident
                                    ↓
                        Reasoning Agent → Analyzes with LLM → Updates Incident
                                    ↓
                        Action Agent → Decides Action → Executes & Logs
```

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- [Ollama](https://ollama.ai/) installed and running
- LLaMA 3 model downloaded in Ollama

### Installation

1. **Clone and navigate to the project:**
   ```bash
   cd ai-system-monitor
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

4. **Set up environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

5. **Ensure Ollama is running:**
   ```bash
   ollama serve
   # In another terminal:
   ollama pull llama3
   ```

6. **Run the application:**
   ```bash
   python -m app.main
   # Or:
   uvicorn app.main:app --reload
   ```

The API will be available at `http://localhost:8000`

## 📡 API Endpoints

### Health Check
```
GET /health
```
Returns application health status.

### Get Incidents
```
GET /incidents?status=detected&limit=50
```
Retrieve list of incidents with optional filtering.

### Get Incident
```
GET /incidents/{incident_id}
```
Get details of a specific incident.

### Simulate Failure
```
POST /simulate-failure
Body: {
    "source": "api",
    "error_message": "Test failure",
    "severity": "medium",
    "source_url": "https://example.com"
}
```
Create a test incident for testing the agent pipeline.

### Analyze Incident
```
POST /incidents/{incident_id}/analyze
```
Manually trigger reasoning agent for an incident.

### Execute Action
```
POST /incidents/{incident_id}/action
```
Manually trigger action agent for an incident.

### Get Decision Logs
```
GET /decision-logs?incident_id=1&agent_type=reasoning&limit=100
```
Retrieve decision logs with optional filtering.

## 🤖 How Agents Work

### Monitor Agent

- Runs periodically (default: every 5 minutes)
- Checks configured API endpoints and GitHub repositories
- Validates response structure and status codes
- Creates `Incident` records for detected anomalies
- Logs all monitoring decisions

### Reasoning Agent

- Processes incidents with status `DETECTED`
- Calls Ollama with structured prompt from `prompts/reasoning_prompt.txt`
- Extracts root cause, explanation, and confidence score
- Updates incident with analysis results
- Handles LLM failures gracefully

### Action Agent

- Processes analyzed incidents
- Calls Ollama to decide on corrective action
- Available actions:
  - `notify`: Log notification (always safe)
  - `retry`: Retry failed operation
  - `fix`: Apply automated fix (only if safe)
  - `ignore`: Ignore false positives
- Executes action and updates incident status
- Logs all decisions for audit trail

## 📁 Project Structure

```
ai-system-monitor/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI application
│   │   ├── core/
│   │   │   ├── config.py           # Configuration management
│   │   │   └── logger.py            # Logging setup
│   │   ├── agents/
│   │   │   ├── base_agent.py       # Base agent class
│   │   │   ├── monitor_agent.py    # Monitoring logic
│   │   │   ├── reasoning_agent.py  # LLM reasoning
│   │   │   └── action_agent.py     # Action execution
│   │   ├── services/
│   │   │   ├── api_watcher.py      # API health checks
│   │   │   ├── github_service.py   # GitHub monitoring
│   │   │   └── ollama_client.py    # Ollama LLM client
│   │   ├── models/
│   │   │   ├── incident.py         # Incident model
│   │   │   └── decision_log.py     # Decision log model
│   │   ├── db/
│   │   │   ├── session.py          # DB session management
│   │   │   └── base.py             # DB base configuration
│   │   └── scheduler/
│   │       └── monitor_jobs.py    # Background jobs
│   ├── requirements.txt
│   └── README.md
├── prompts/
│   ├── reasoning_prompt.txt        # LLM reasoning prompt
│   └── action_prompt.txt           # LLM action prompt
└── .env.example
```

## 🔧 Configuration

Key configuration options in `.env`:

- `OLLAMA_BASE_URL`: Ollama API URL (default: http://localhost:11434)
- `OLLAMA_MODEL`: Model name (default: llama3)
- `MONITOR_INTERVAL_SECONDS`: Monitoring frequency (default: 300)
- `DATABASE_URL`: Database connection string
- `GITHUB_TOKEN`: Optional GitHub token for private repos

## 🧪 Testing

1. **Start the application**
2. **Simulate a failure:**
   ```bash
   curl -X POST http://localhost:8000/simulate-failure \
     -H "Content-Type: application/json" \
     -d '{"source": "api", "error_message": "Connection timeout", "severity": "high"}'
   ```
3. **Check incidents:**
   ```bash
   curl http://localhost:8000/incidents
   ```
4. **Monitor logs** to see agents processing the incident

## ⚠️ Limitations

- **No destructive actions by default**: The `fix` action is a placeholder and does not perform actual fixes
- **Single-threaded processing**: Incidents are processed sequentially
- **No authentication**: API endpoints are unprotected (add auth for production)
- **Basic error handling**: Some edge cases may need additional handling
- **No migrations**: Database schema changes require manual migration

## 🔮 Future Improvements

- [ ] Add authentication and authorization
- [ ] Implement actual automated fixes for common issues
- [ ] Add more monitoring sources (files, databases, etc.)
- [ ] Implement notification channels (email, Slack, etc.)
- [ ] Add webhook support for external integrations
- [ ] Implement incident correlation and deduplication
- [ ] Add metrics and dashboards
- [ ] Support for multiple LLM providers
- [ ] Database migrations with Alembic
- [ ] Docker containerization
- [ ] Unit and integration tests

## 📝 License

This is a resume-grade project skeleton. Customize as needed for your use case.

## 🤝 Contributing

This is a minimal skeleton. Extend it based on your specific requirements while maintaining the core architecture and separation of concerns.

