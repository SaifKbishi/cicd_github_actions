# Flask CI/CD Pipeline | GitHub Actions, Docker & AWS EC2

**Author: Saif Kbishi**

An end-to-end DevOps learning project that automates testing, container image publishing, deployment to an AWS EC2 instance, and application health verification.

**Project outcome:** The test and build stages passed, SSH authentication was established, the Flask application became accessible from the browser, and health verification succeeded.

## Architecture

```mermaid
flowchart TD
    A[Local Flask application] -->|Git push| B[GitHub repository]
    B --> C[GitHub Actions: Pytest]
    C -->|Tests pass| D[Build Docker image]
    D --> E[Push image to Docker Hub]
    E -->|SSH deployment| F[AWS EC2: pull and run container]
    F --> G[HTTP health check]
    H[Browser] -->|TCP 5000| F
```

## Tech stack

| Component | Purpose |
| --- | --- |
| Python / Flask | Application and health endpoint |
| Pytest | Automated tests and CI quality gate |
| Git / GitHub | Source control and workflow triggers |
| GitHub Actions | CI/CD orchestration and secrets |
| Docker | Application containerization |
| Docker Hub | Container registry |
| AWS EC2 / Ubuntu | Application hosting |
| SSH / Security Groups | Deployment identity and network access |
| curl | Deployment health verification |

## Project structure

```text
.
├── app.py
├── test_app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .gitignore
├── README.md
└── .github/
    └── workflows/
        └── docker.yml
```

The structure is the recommended layout for this project. See the included article for the complete reference implementation, including dependency installation, Dockerfile, test code and workflow.

## Application endpoints

| Method | Route | Purpose |
| --- | --- | --- |
| GET | / | Application home page |
| GET | /health | Health verification (HTTP 200) |

Expected health response:

```json
{"status":"healthy"}
```

## Quick start

### 1. Run locally

Prerequisites: Python 3.11, Git and Docker. Clone this repository, then open the project directory.

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest -v
python app.py
```

Linux/macOS (Bash, with Python 3.11 installed):

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest -v
python app.py
```

Open http://localhost:5000/health. Stop the process (Ctrl+C) before starting a Docker container on the same host port.

### 2. Build and run locally with Docker

```bash
docker build -t flask-cicd:local .
docker run -d --name flask-local -p 5000:5000 flask-cicd:local
docker ps
docker logs --tail 50 flask-local
```

Test http://localhost:5000/health in a browser. On Bash use:

```bash
curl -fsS http://localhost:5000/health
docker rm -f flask-local
```

On PowerShell use `curl.exe` instead of `curl`.

### 3. Prepare AWS EC2 for deployment

- Launch an Ubuntu EC2 instance with network connectivity and a public IPv4 or suitable private runner connectivity.
- Allow inbound SSH (TCP 22) only from authorized administrator and deployment-runner sources. Do not permanently expose SSH to the entire internet.
- Allow inbound TCP 5000 only from intended demonstration viewers. The server-local health check does not require this inbound rule.
- Install and enable Docker; configure the deployment user with appropriate Docker access. Docker group access is equivalent to root access.
- Create a dedicated Ed25519 SSH key pair, add the public key to the deployment account's `~/.ssh/authorized_keys`, and securely store the private key as a GitHub Actions secret. Validate the exact key before deployment.
- For private images, authenticate Docker on EC2 as the deployment user with a pull-only token.

### 4. Configure the pipeline

Add repository secrets under **Settings → Secrets and variables → Actions**.

| Secret | Purpose |
| --- | --- |
| DOCKERHUB_USERNAME | Docker Hub account username |
| DOCKERHUB_TOKEN | Token with read/write permissions for publishing |
| SERVER_HOST | EC2 address |
| SERVER_USER | Remote user, e.g. ubuntu |
| SERVER_SSH_KEY | Complete dedicated SSH private key |
| SERVER_HOST_FINGERPRINT | Verified server identity for the reference workflow |

The private key must include its entire content, including the BEGIN and END lines; the matching public key belongs on EC2, not in the GitHub private-key secret. Never commit actual secrets or keys.

The reference workflow additionally validates server identity and uses commit-specific tags. If the key is encrypted, supply its passphrase via a separate secret and action input. Establish an authorized network path from the deployment runner before triggering deployment.

### 5. Trigger and validate

```bash
git add .
git commit -m "Update Flask application"
git push origin main
```

Review the latest GitHub Actions run:

1. **Test:** install dependencies and execute Pytest.
2. **Build:** build and publish a Docker image only when tests succeed.
3. **Deploy:** authenticate over SSH, pull the image, replace the container and verify health.

On EC2 (using the reference container name):

```bash
docker ps
docker logs --tail 50 flask-app
docker port flask-app
curl -fsS http://localhost:5000/health
```

Then visit `http://EC2_PUBLIC_IP:5000/health` externally from an authorized IP. The reference workflow uses a commit-specific image tag so the intended release can be traced back to its Git commit.

## Real-world troubleshooting

The project involved failures that required troubleshooting across the application, CI runner, registry, AWS network and SSH authentication layers.

| Issue encountered | Diagnostic approach / outcome |
| --- | --- |
| Missing Flask module in CI | Identified an import failure during test collection and investigated missing runtime dependencies. |
| Docker login waiting for browser | Diagnosed device authentication on a remote server; documented username and PAT-based login. |
| SSH port 22 unreachable | Separated TCP reachability from key authentication and investigated the runner's network path. Connectivity was restored. |
| SSH handshake failed, attempted methods [none] | Validated the dedicated key and GitHub secrets, including complete private-key copying and public-key authorization. SSH authentication ultimately worked. |
| Site unreachable despite deployment progress | Identified the deleted TCP 5000 inbound security group rule, restored it, and verified browser access and a successful health check. |

The exact earlier fixes were not all recorded; the last security group correction and final successful outcome were confirmed.

## Skills demonstrated

- Pipeline design and dependency-based CI/CD execution.
- Automated Flask application testing.
- Docker image building, tagging, pushing, pulling and deployment.
- AWS EC2 provisioning and security group troubleshooting.
- SSH key-based authentication and GitHub Secrets management.
- Layered diagnosis using CI logs, TCP checks, Docker inspection, and HTTP requests.
- Automated health verification and technical documentation.

## Limitations and future work

This is a single-instance learning project with a replace-container deployment strategy. Deployment can cause brief downtime, and automatic rollback is not part of the completed baseline. The Flask development server is used for the learning lab; a production public service should use a production WSGI server, HTTPS, reviewed pinned dependencies and stronger deployment controls.

Future milestones (not claimed as completed):

- Implement health-gated automatic rollback.
- Scan images and lock dependency versions.
- Use GitHub OIDC and scoped AWS IAM or Systems Manager for safer deployment access.
- Provision infrastructure with Terraform.
- Add HTTPS, monitoring and deployment metrics.

## Detailed walkthrough

Read [the project article](Flask_CICD_Project_Article.md) for the step-by-step walkthrough, complete reference workflow, key-copying instructions and troubleshooting commands. Place the article alongside this README when uploading it to GitHub.

## Acknowledgments

Inspired by [From Flask app to CI/CD pipeline with GitHub Actions & Docker Hub](https://dev.to/adeleke123/from-flask-app-to-cicd-pipeline-with-github-actions-docker-hub-aoa). Extended as a hands-on project to include automated testing, EC2 deployment, authentication, and automated health verification.


############################################
Architecture
Flask App
     ↓
GitHub
     ↓
GitHub Actions
     ↓
Pytest
     ↓
Docker Build
     ↓
Docker Hub
     ↓
AWS EC2
     ↓
Deploy Container
     ↓
Health Check

############################################
