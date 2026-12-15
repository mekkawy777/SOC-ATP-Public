# Local macOS deployment

SOC-ATP runs on macOS with Python 3.12 and Node.js 22 or newer. Initial
dependency installation needs connectivity. No application hosting or
container runtime is required.

- Double-click `Start_SOC-ATP.command` or invoke it from Terminal.
- The Next.js dashboard binds to 127.0.0.1:3000 and proxies API requests to
  FastAPI on 127.0.0.1:8000. The FastAPI OpenAPI page is at
  http://127.0.0.1:8000/docs.
- Double-click `Stop_SOC-ATP.command` to stop the API, frontend and worker.
- Double-click `Start_SOC-ATP_Streamlit.command` to start the backup. Use
  `./stop.sh` to stop that backup.

The primary app reads the original model registry and prepared development
partitions. Its general and development reviews use the existing SQLite
databases. Session logs and the protected analyst credential stay under
`.runtime/`, outside the delivery archive. The training worker uses only
trusted preparation data and requires explicit authenticated review and
training actions. Promotion is a separate explicit action.

Docker is an optional future deployment method. Docker was not verified for this release.
