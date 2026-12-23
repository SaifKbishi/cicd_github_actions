# From a Flask App to an Automated CI/CD Pipeline

**A hands-on DevOps project by Saif Kbishi**

*Build, test, publish, deploy and troubleshoot a Flask application using GitHub Actions, Docker Hub and AWS EC2.*

## Introduction: turning a tutorial into a working system

I started with a simple goal: take a Flask application from my local workstation all the way to a working instance in AWS, without having to manually rebuild and redeploy it every time I changed the code.

My starting point was [From Flask app to CI/CD pipeline with GitHub Actions & Docker Hub](https://dev.to/adeleke123/from-flask-app-to-cicd-pipeline-with-github-actions-docker-hub-aoa), published on DEV Community. I extended the idea with automated tests, an AWS EC2 server, SSH-based deployment and automated health verification.

The most valuable part was not just getting a green workflow. I encountered real dependency, authentication and network issues and learned to isolate them layer by layer. In the completed project, the test and build jobs succeeded, SSH authentication worked, the health check succeeded and the website became reachable again after restoring the application port in the EC2 security group.

**About this guide:** The conversation confirmed the outcomes and several errors, but the actual repository files and full command history were not provided. The code and commands below are a coherent, reproducible reference implementation based on that project, not a verbatim transcript of the original repository. Where the exact fix was not confirmed, I describe the diagnostic approach rather than claim a particular change was made. Optional hardening is clearly marked.

### What you will build

```text
Workstation: Flask code + tests
              |
              v
GitHub: push to main triggers Actions
              |
              v
Runner: Pytest --> Build image --> Push to Docker Hub
                                                |
                                                v
EC2: SSH --> Pull published image --> Run container --> GET /health

Browser ---- TCP 5000 ----> EC2 ----> Flask container
```

CI (continuous integration) validates changes and builds an artifact. CD (continuous deployment in this lab) automatically releases that artifact after CI succeeds. Docker Hub is the registry; EC2 is the runtime host. The health check is the final validation gate.

### Tools and prerequisites

- Local workstation: Python 3.11, Git, Docker Desktop or Docker Engine running, an editor such as VS Code, and OpenSSH.
- Accounts: GitHub, Docker Hub and AWS with permissions to launch an EC2 instance and manage its security group.
- AWS: Ubuntu Server 24.04 LTS on an x86-64 instance such as t2.micro or t3.micro, depending on availability and budget. Do not assume the instance is free; compute, storage and public IPv4 can incur charges.
- A Docker Hub repository. This project uses the image name `19820401/cicd_github_actions`. If reproducing it under another account, replace this name everywhere.
- Commands use Windows PowerShell for workstation examples, and Bash for Linux/macOS, GitHub's Ubuntu runner and EC2. Replace placeholders such as `EC2_PUBLIC_IP` with your own values (do not include angle brackets).

### Roadmap

1. Set up the local project and Python environment.
2. Create the Flask application and tests.
3. Containerize, test and publish the image.
4. Set up GitHub and continuous integration.
5. Provision EC2 and confirm manual deployment.
6. Configure SSH keys, secrets and runner connectivity.
7. Automate deployment and health verification.
8. Troubleshoot, validate and document the working system.

## 1. Set up a project folder

On my workstation, start with a directory dedicated to the application. Keeping application code, tests and configuration together makes the result straightforward to version and reproduce.

**Workstation (PowerShell or Bash):**

```bash
mkdir cicd_github_actions
cd cicd_github_actions
git init
```

Open the folder in your editor. Create the files and directories as the guide progresses:

```text
cicd_github_actions/
  app.py
  test_app.py
  requirements.txt
  Dockerfile
  .dockerignore
  .gitignore
  README.md
  .github/
    workflows/
      docker.yml
```

Create a `.gitignore` in the repository root before generating or staging any files.

```gitignore
.venv/
venv/
__pycache__/
.pytest_cache/
*.py[cod]
.env
.env.*
*.pem
*.key
id_ed25519*
github_actions_ec2*
```

Keep SSH keys outside the repository in your workstation's SSH directory. Ignore rules help prevent mistakes, but do not protect secrets already committed to Git. If a credential is ever committed, revoke or rotate it rather than merely deleting the file.

## 2. Create a Python virtual environment

A virtual environment isolates the project's Python packages from the global Python installation. This prevents unrelated projects from silently changing dependencies.

**Windows PowerShell:**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip --version
```

If PowerShell blocks activation, you can avoid changing your execution policy by calling `.\.venv\Scripts\python.exe -m pip` directly, or use Command Prompt and run `.venv\Scripts\activate.bat`.

**Linux/macOS Bash (with Python 3.11 installed):**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python --version
python -m pip --version
```

When activated, the prompt often displays `(.venv)`. Verify the actual interpreter location:

```bash
python -c "import sys; print(sys.executable)"
```

It should point inside the project virtual environment. Create `requirements.txt`:

```text
Flask>=3.1,<4
```

Install the runtime dependency and test dependency:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest
```

Flask is necessary at runtime. Pytest is only required for development and CI. The version range keeps this learning example simple; a production project should use reviewed, pinned or locked dependencies to make builds reproducible.

When finished working locally, the command `deactivate` leaves the environment. Reactivate it before your next Python session.

## 3. Create the Flask application

Create `app.py`. This example exposes the home page and a separate health endpoint.

```python
from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "Hello from my CI/CD pipeline!"

@app.route("/health")
def health():
    return {"status": "healthy"}, 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
```

- `/` displays the application.
- `/health` returns JSON with HTTP status 200, allowing automation to tell whether the web process is ready to respond.
- Binding to `0.0.0.0` makes Flask listen on all interfaces inside the container. Binding only to the container's loopback interface would prevent Docker's port forwarding from reaching it.

Start the app from the activated virtual environment:

```bash
python app.py
```

Open `http://localhost:5000/` and `http://localhost:5000/health` in your local browser. From a second terminal, use:

```powershell
curl.exe -i http://localhost:5000/health
```

On Bash, use `curl -i http://localhost:5000/health`.

Expected: HTTP 200 and a response similar to:

```json
{"status":"healthy"}
```

Stop the app with Ctrl+C before running a Docker container on the same host port. The built-in Flask server is fine for this restricted learning lab; use a production WSGI server and HTTPS for an internet-facing application.

## 4. Add automated tests with Pytest

Create `test_app.py` alongside `app.py`.

```python
from app import app

def test_home():
    client = app.test_client()
    response = client.get("/")
    assert response.status_code == 200

def test_health():
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "healthy"
```

Flask's test client simulates HTTP requests without starting a live web server. These tests check both the main route and the health contract.

**Workstation:**

```bash
python -m pytest -v
```

Expected:

```text
test_app.py::test_home PASSED
test_app.py::test_health PASSED
2 passed
```

### Pitfall: Flask is missing in GitHub Actions

An actual earlier CI failure was:

```text
ModuleNotFoundError: No module named 'flask'
```

Pytest could not import `app.py`, so it failed during test collection. My local environment and the GitHub runner were separate environments; locally installed dependencies are not automatically installed on the runner.

Troubleshooting:

1. Check that `requirements.txt` contains Flask and is committed to Git.
2. Install that file before executing Pytest, both locally and in CI.
3. Make sure the job runs in the directory containing the files.
4. Use the same interpreter for pip and pytest.

```bash
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pip show Flask
python -m pytest -v --tb=long
```

A generic "Process completed with exit code 1" is not the root cause. Expand the red step in GitHub Actions and read the detailed error above it. If a test fails, the build and deployment must not run.

## 5. Containerize the application

A Docker image packages the application's runtime and files. A container is a running instance of an image.

Create the `Dockerfile`:

```dockerfile
FROM python:3.11-slim
WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app.py .
EXPOSE 5000
CMD ["python", "app.py"]
```

Copying the dependency file before application code allows Docker to reuse the dependency-installation layer when only the application changes. `EXPOSE` documents a container port; it does not publish that port to the host.

Create `.dockerignore`:

```text
.venv
venv
.git
.github
__pycache__
.pytest_cache
.env
.env.*
*.pem
*.key
id_ed25519*
github_actions_ec2*
```

**Workstation:** Start Docker and build the image from the repository root.

```bash
docker version
docker build -t flask-cicd:local .
docker images
docker run -d --name flask-local -p 5000:5000 flask-cicd:local
docker ps
docker logs --tail 50 flask-local
docker port flask-local
```

In a browser, open `http://localhost:5000/health`. A correct port mapping looks like `0.0.0.0:5000->5000/tcp`.

Clean up the local test container:

```bash
docker stop flask-local
docker rm flask-local
```

Alternative: `docker rm -f flask-local` stops and removes it in one command. Run removal commands only against the intended container.

### Docker pitfalls to recognize

- Port already allocated: stop the other process/container using host port 5000, or test with `-p 5001:5000` and visit port 5001.
- Container exits: run `docker ps -a` and `docker logs flask-local` to see the actual exception.
- Browser cannot connect: verify `docker port flask-local`, the Flask binding and the published host port.
- Docker daemon unavailable: start Docker Desktop or the Docker service and check `docker version`.

## 6. Publish the initial image to Docker Hub

Create a repository named `cicd_github_actions` in Docker Hub, under your account. A public repository allows anonymous pulls subject to registry limits. A private repository requires pull credentials on EC2.

Create access tokens from Docker Hub account settings > Personal access tokens. For GitHub's build job, use a token with read/write repository access (without delete permission). For EC2 pulling a private image, use a distinct read-only token with access to the repository.

On the workstation, authenticate using a token with push access:

```bash
docker login -u 19820401
```

When prompted for a password, paste the Docker Hub token. It will not appear as you type or paste it. Never place the token in a Dockerfile, Git commit or command-line password argument.

For the assumed x86-64 EC2 host, build and tag a compatible image (Docker Desktop with Linux containers, or a Linux Docker engine):

```bash
docker build --platform linux/amd64 -t flask-cicd:local .
docker tag flask-cicd:local 19820401/cicd_github_actions:latest
docker push 19820401/cicd_github_actions:latest
```

Verify the tag on Docker Hub. Test manual deployment using this first image before enabling the CD job. Later, GitHub Actions will build and push images automatically.

### Pitfall: Docker login waits for a browser on EC2

The actual message I encountered on EC2 was:

```text
Waiting for authentication in the browser...
```

Docker Hub can use a device authentication flow when the command omits the username. A remote terminal has no local browser to complete it. Cancel with Ctrl+C; alternatively, finish the device flow on a trusted local browser.

The simpler approach for EC2 is:

```bash
docker login -u 19820401
docker pull 19820401/cicd_github_actions:latest
```

Paste the read-only token at the password prompt. The successful login message is `Login Succeeded`. If the repository is public, login on EC2 can be skipped for an anonymous pull. Use the same Linux account that will run deployment so its Docker credentials are available. Use a credential helper where possible; without one, Docker may store reusable credentials in its local configuration.

## 7. Publish source code to GitHub and configure CI

Create an empty GitHub repository (do not initialize it with another README if using these commands). Create the workflow directory in your editor, or run `mkdir -p .github/workflows` in Bash. In PowerShell use `New-Item -ItemType Directory -Force .github/workflows`.

Start with this CI-only workflow in `.github/workflows/docker.yml`:

```yaml
name: Flask CI

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install dependencies
        run: |
          python -m pip install -r requirements.txt
          python -m pip install pytest
      - name: Run tests
        run: python -m pytest -v
```

Before the first push, inspect what will be committed.

```bash
git status
git add .
git diff --cached --name-only
git commit -m "Add Flask application and automated tests"
git branch -M main
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git push -u origin main
```

If the repository already exists or was cloned, skip `git init` and the remote-add command as appropriate. Use your usual GitHub authentication (never embed credentials in the remote URL).

In GitHub, go to Actions > Flask CI > test > Run tests. Confirm the test output shows both tests passing. A fresh runner installs dependencies each time, so a green local test is only the first checkpoint.

The final workflow adds Docker publishing after tests via `needs: test`; deployment then depends on a successful build via `needs: build`.

## 8. Provision the AWS EC2 instance

In the AWS Console, go to EC2 > Instances > Launch instances.

| Setting | Example |
| --- | --- |
| Name | flask-cicd |
| AMI | Ubuntu Server 24.04 LTS |
| Architecture | 64-bit x86 |
| Instance type | t2.micro or t3.micro, as available |
| Key pair | Create/download an EC2 key pair, e.g. mykey.pem |
| Network | Public subnet with internet gateway route and public IPv4 |
| Storage | 8-16 GiB for a small lab |

Configure security group inbound rules:

| Type / port | Source |
| --- | --- |
| SSH / TCP 22 | My IP (your workstation's public IPv4 /32) |
| SSH / TCP 22 | Authorized deployment runner IPv4 /32 or approved static range |
| Custom TCP / 5000 | My IP (or explicitly permitted demo viewers) |

The two SSH rules admit different sources. Do not leave SSH open to all internet addresses. Standard hosted runners can have changing egress IPs, so establish a safe runner allowlisting method before using the final workflow (see Step 12). The port 5000 rule is for browser access, not SSH and not an EC2-local health check.

Keep outbound connectivity available for Docker Hub image downloads and DNS. Ensure the subnet route table has an internet gateway default route, and the instance has a current public address. Security groups are stateful; a restrictive network ACL also needs to permit return traffic.

### Connect using the EC2 launch key

Download the EC2-created private key `mykey.pem` once and store it outside your Git repository. The public half is installed automatically when the instance is launched.

**Bash workstation:**

```bash
chmod 400 ~/mykey.pem
ssh -i ~/mykey.pem ubuntu@EC2_PUBLIC_IP
```

**Windows PowerShell (example location):**

```powershell
ssh -i "$HOME\.ssh\mykey.pem" ubuntu@EC2_PUBLIC_IP
```

If Windows rejects the private-key permissions, use the file's Security properties to restrict access to your account. Verify the server host key via a trusted AWS/administrator channel before accepting a first-time SSH fingerprint. Confirm the instance is running and that `ubuntu` matches the Ubuntu AMI.

## 9. Install Docker and manually deploy to EC2

All commands in this section run inside the EC2 SSH terminal, as the Ubuntu user.

```bash
sudo apt update
sudo apt install -y docker.io curl
sudo systemctl enable --now docker
sudo usermod -aG docker ubuntu
```

Disconnect and reconnect using the original EC2 launch key. Group membership is applied on a new login.

```bash
docker --version
docker ps
groups
```

The last command should include `docker`. Docker group access is effectively root-level access. This is convenient for the lab; use a dedicated, controlled deployment identity in a production system.

If the image is private, log in to Docker Hub with the pull token described in Step 6. Pull and run the initial image:

```bash
docker pull 19820401/cicd_github_actions:latest
docker run -d \
  --name flask-app \
  -p 5000:5000 \
  --restart unless-stopped \
  19820401/cicd_github_actions:latest
```

If the container already exists, use `docker ps -a` to identify it. Remove only the intended container with `docker rm -f flask-app` before recreating it. In earlier experiments the name `cicd_github_actions` was also used; choose one name consistently. This guide uses `flask-app`.

Verify directly from EC2:

```bash
docker ps
docker logs --tail 50 flask-app
docker port flask-app
curl -i --max-time 10 http://localhost:5000/
curl -i --max-time 10 http://localhost:5000/health
```

Then visit `http://EC2_PUBLIC_IP:5000/` and `/health` from your workstation browser. If the local curl works but the browser fails, investigate the inbound rule and public IP before changing Flask or rebuilding Docker.

## 10. Create a dedicated SSH key for GitHub Actions

The deployment runner needs its own SSH credentials. Do not reuse your EC2 launch private key if a separate deployment key can be used. Generating a distinct key makes it possible to revoke CI access without losing administrator access.

### A. Generate the key pair on the workstation

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force "$HOME\.ssh"
ssh-keygen -t ed25519 -C "github-actions" -f "$HOME\.ssh\github_actions_ec2"
```

**Linux/macOS Bash:**

```bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -C "github-actions" -f ~/.ssh/github_actions_ec2
```

If the filename already exists, do not overwrite the working key. Choose a new name or use the existing dedicated key if appropriate. For the simple non-interactive example, press Enter twice at the passphrase prompts to leave the dedicated key unencrypted, keep it in a protected location, and limit access to it. A stronger alternative is a protected key plus the action's passphrase input stored as an additional secret.

You now have two separate files:

| File | What to do with it |
| --- | --- |
| github_actions_ec2.pub | Copy the entire single-line PUBLIC key to EC2 authorized_keys. |
| github_actions_ec2 | Copy the entire PRIVATE key to the GitHub secret SERVER_SSH_KEY. |
| mykey.pem | Original EC2 launch private key; keep securely on your workstation. |

### B. Copy the public key to EC2

**Workstation PowerShell:**

```powershell
Get-Content "$HOME\.ssh\github_actions_ec2.pub"
Get-Content -Raw "$HOME\.ssh\github_actions_ec2.pub" | Set-Clipboard
```

**Workstation Bash (copy the entire displayed line locally):**

```bash
cat ~/.ssh/github_actions_ec2.pub
```

The public key looks like the following (illustrative, not a real key):

```text
ssh-ed25519 AAAA... github-actions
```

Connect to EC2 using the original working launch key. Run these commands **on EC2 as ubuntu**:

```bash
whoami
mkdir -p ~/.ssh
chmod 700 ~/.ssh
touch ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
nano ~/.ssh/authorized_keys
```

Go to the end of the file, add a new line, and paste the entire public key (one line beginning with ssh-ed25519). Keep any existing keys. In nano, press Ctrl+O, Enter to save, then Ctrl+X to exit.

Check ownership and permissions:

```bash
ls -ld ~/.ssh
ls -l ~/.ssh/authorized_keys
```

If ownership is wrong and the login account is ubuntu:

```bash
sudo chown ubuntu:ubuntu ~/.ssh ~/.ssh/authorized_keys
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
```

### C. Test the exact new key before involving GitHub

Open another workstation terminal, keeping the original EC2 session available.

**PowerShell:**

```powershell
ssh -o IdentitiesOnly=yes -i "$HOME\.ssh\github_actions_ec2" ubuntu@EC2_PUBLIC_IP
```

**Bash:**

```bash
ssh -o IdentitiesOnly=yes -i ~/.ssh/github_actions_ec2 ubuntu@EC2_PUBLIC_IP
```

`IdentitiesOnly=yes` prevents another SSH identity from masking a problem with the new key. If the login succeeds, execute `whoami` and `docker ps` to validate the correct account and Docker access, then exit. If it fails, troubleshoot the public key on EC2 and key permissions before creating the GitHub secret.

## 11. Configure GitHub Secrets

Navigate to GitHub repository > Settings > Secrets and variables > Actions > New repository secret.

| Name | Value |
| --- | --- |
| DOCKERHUB_USERNAME | 19820401 (or your Docker Hub username) |
| DOCKERHUB_TOKEN | Token with read/write access for building and pushing |
| SERVER_HOST | EC2 public IPv4 or DNS name, no http:// or port |
| SERVER_USER | ubuntu |
| SERVER_SSH_KEY | Full dedicated private key, not the .pub file |
| SERVER_HOST_FINGERPRINT | Verified server SSH host key SHA256 fingerprint (hardening in reference workflow) |

The last secret is a server identity check, not a user authentication key. Obtain the fingerprint from the trusted existing EC2 console/session; for an Ed25519 host key use:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Copy only the SHA256 fingerprint (for example, `SHA256:...`). Use the fingerprint corresponding to the actual host key negotiated by the SSH action; Ubuntu may also expose RSA or ECDSA host keys. If a mismatch occurs, verify with the trusted server before making any change, not from an untrusted key-scan result alone.

### The private key copying step is critical

On your workstation, read the file **without the .pub extension**.

**PowerShell (copy exact multiline content directly):**

```powershell
Get-Content -Raw "$HOME\.ssh\github_actions_ec2" | Set-Clipboard
```

**Bash (view privately, then copy all lines):**

```bash
cat ~/.ssh/github_actions_ec2
```

The private key has this structure (do not use this example as a real key):

```text
-----BEGIN OPENSSH PRIVATE KEY-----
[all the original encoded key lines]
-----END OPENSSH PRIVATE KEY-----
```

**Copy the entire content, including the BEGIN and END lines, into SERVER_SSH_KEY.** Preserve line breaks. Do not paste the public key, a file path, surrounding quotes or a literal backslash-n string. Save the repository secret. Clear your clipboard when done, and never share this key in a chat, screenshot or workflow log.

If a passphrase was used, store it in a separate `SERVER_SSH_PASSPHRASE` secret and supply the SSH action's `passphrase:` input. Never use your AWS account password for SSH.

## 12. Solve SSH connectivity before authentication

An actual earlier deployment error was:

```text
dial tcp ***:22: i/o timeout
FAILED: EC2 port 22 is unreachable
```

I could SSH from my computer, but the hosted runner could not reach EC2. A successful local connection does not prove runner connectivity. They are different network sources.

### Check the network path

1. In AWS, check the EC2 instance is running and that SERVER_HOST matches its current public IPv4/DNS. Auto-assigned public IPv4 addresses can change after stop/start.
2. Confirm inbound TCP 22 permits the runner source, not only the workstation IP.
3. Confirm the subnet's internet gateway route, any restrictive network ACL rules and host firewall.
4. On EC2 check that SSH is listening:

```bash
sudo systemctl status ssh
sudo ss -tlnp | grep ':22'
sudo ufw status
```

### Test from the runner, not from the workstation

Temporarily add this step in the deploy job, immediately before the SSH deployment action:

```yaml
- name: Diagnose SSH reachability
  env:
    SERVER_HOST: ${{ secrets.SERVER_HOST }}
  run: |
    echo "Checking EC2 port 22..."
    if nc -zv -w 10 "$SERVER_HOST" 22; then
      echo "SUCCESS: EC2 port 22 is reachable"
    else
      echo "FAILED: EC2 port 22 is unreachable"
      exit 1
    fi
```

If netcat is not available, install `netcat-openbsd` on the Ubuntu runner. A successful TCP connection confirms reachability, but does not prove that the private key is valid.

### Safe runner access for a learning lab

Standard GitHub-hosted runners have changing shared outbound addresses. GitHub recommends a runner with a fixed IP or a self-hosted runner rather than allowlisting its entire broad IP range. For a one-off learning run, an authorized operator can temporarily permit only the current runner's public IPv4 /32.

Use this temporary diagnostic instead of the immediate check above. It prints the current runner's observed IPv4 and waits up to roughly four minutes for the port to become reachable, giving time to add the rule.

```yaml
- name: Wait for authorized SSH access (lab only)
  env:
    SERVER_HOST: ${{ secrets.SERVER_HOST }}
  run: |
    curl -4 -fsS --max-time 10 https://api.ipify.org
    echo
    for i in $(seq 1 36); do
      if nc -z -w 3 "$SERVER_HOST" 22; then
        echo "SSH port reachable"
        exit 0
      fi
      sleep 3
    done
    echo "FAILED: EC2 port 22 is unreachable"
    exit 1
```

While that same deploy job is running, add its observed IP /32 as a temporary inbound SSH rule on the attached security group. The observed IP must match the runner's actual EC2-bound egress. Remove the temporary rule when deployment finishes or fails; do not remove your own SSH rule or port 5000 rule. A retry in a new job can use a different IP. This is a troubleshooting workaround, not unattended deployment; a static allowed runner, isolated self-hosted runner, dynamically authorized access with scoped IAM/OIDC and guaranteed cleanup, or AWS Systems Manager are better long-term options. Avoid opening port 22 to 0.0.0.0/0.

In my project, the connectivity problem was overcome and later SSH handshake messages confirmed the runner could reach SSH. The precise network rule used to resolve the earlier timeout was not recorded.

## 13. Solve SSH handshake and key authentication failures

After test and build succeeded, deployment failed with:

```text
ssh: handshake failed: ssh: unable to authenticate,
attempted methods [none], no supported methods remain
```

This was progress: the SSH server was reachable, but the connection could not authenticate. The message alone does not prove the exact cause; an empty, unparsable or encrypted key without a passphrase is a common possibility, along with a missing matching public key or incorrect username.

### A. Inspect the deployment job and secrets

Verify the action uses `key:`, the raw private-key input, not a file path or `key_path:`.

```yaml
with:
  host: ${{ secrets.SERVER_HOST }}
  username: ${{ secrets.SERVER_USER }}
  key: ${{ secrets.SERVER_SSH_KEY }}
  port: 22
```

Confirm that repository secret names exactly match the workflow and the current workflow context can access them. Secrets from forked pull requests are restricted; the deployment example runs only on trusted main branch commits.

Temporarily add this step immediately before the deployment action. It confirms presence without exposing contents.

```yaml
- name: Validate SSH secrets
  env:
    SERVER_HOST: ${{ secrets.SERVER_HOST }}
    SERVER_USER: ${{ secrets.SERVER_USER }}
    SERVER_SSH_KEY: ${{ secrets.SERVER_SSH_KEY }}
  run: |
    for secret in SERVER_HOST SERVER_USER SERVER_SSH_KEY; do
      if [ -z "${!secret}" ]; then
        echo "ERROR: $secret is missing"
        exit 1
      fi
      echo "SUCCESS: $secret is configured"
    done
```

A present secret can still contain an invalid key. Do not print it to confirm the format. Follow Step 11 to copy the private key again, including both boundary lines.

### B. Validate the key and remote account

1. Test with the exact private key using the workstation command in Step 10.
2. Check the matching public key is a complete single line in ubuntu's `~/.ssh/authorized_keys`.
3. Confirm the filesystem permissions (700 for .ssh, 600 for authorized_keys) and ownership.
4. If the key is encrypted, provide the dedicated passphrase secret or generate a new dedicated deployment key under your organization's policy.
5. Recheck `SERVER_USER` is the Linux user whose authorized_keys contains the public key.

To compare fingerprints without exposing private material, run `ssh-keygen -lf ~/.ssh/github_actions_ec2.pub` locally and `ssh-keygen -lf ~/.ssh/authorized_keys` on EC2. Compare the relevant fingerprint.

### C. Isolate SSH from Docker

Temporarily replace the content of the deployment action's remote script with:

```yaml
script: |
  whoami
  hostname
  docker ps
```

If those commands succeed, authentication and Docker access work; the remaining problems belong to the deployment commands or application. Restore the full deployment script afterwards.

EC2 logs can help explain refusals:

```bash
sudo journalctl -u ssh --since "10 minutes ago"
sudo journalctl -u ssh -f
```

The second command follows the log live while you rerun the workflow. Exit with Ctrl+C. In my journey, SSH authentication was ultimately successful. Copying the complete private key, with its opening and closing lines, was a particularly important instruction.

## 14. Enable the complete CI/CD workflow

Replace the CI-only workflow with the following example after the image, EC2 access, tokens and SSH secrets are ready. It is a reference workflow, not the original repository export. It adds commit-specific image tags, deployment serialization and verified server identity to the earlier lab setup. The build tag containing the Git commit SHA avoids ambiguity about which image is deployed, although a tag is not inherently immutable. In production, pin the image by digest and pin actions to reviewed full commit SHAs.

```yaml
name: Flask CI/CD Pipeline

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: flask-production
  cancel-in-progress: false

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install dependencies
        run: |
          python -m pip install -r requirements.txt
          python -m pip install pytest
      - name: Run tests
        run: python -m pytest -v

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - name: Login to Docker Hub
        uses: docker/login-action@v3
        with:
          username: ${{ secrets.DOCKERHUB_USERNAME }}
          password: ${{ secrets.DOCKERHUB_TOKEN }}
      - name: Build and push image
        uses: docker/build-push-action@v6
        with:
          context: .
          platforms: linux/amd64
          push: true
          tags: |
            19820401/cicd_github_actions:latest
            19820401/cicd_github_actions:${{ github.sha }}

  deploy:
    needs: build
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - name: Deploy to EC2 and verify health
        uses: appleboy/ssh-action@v1.0.3
        with:
          host: ${{ secrets.SERVER_HOST }}
          username: ${{ secrets.SERVER_USER }}
          key: ${{ secrets.SERVER_SSH_KEY }}
          fingerprint: ${{ secrets.SERVER_HOST_FINGERPRINT }}
          port: 22
          script: |
            set -e

            IMAGE="19820401/cicd_github_actions:${{ github.sha }}"
            docker pull "$IMAGE"
            docker rm -f flask-app 2>/dev/null || true

            docker run -d \
              --name flask-app \
              -p 5000:5000 \
              --restart unless-stopped \
              "$IMAGE"

            for i in $(seq 1 12); do
              if response=$(curl -fsS --max-time 5 \
                http://localhost:5000/health) &&
                printf '%s' "$response" | python3 -c \
                  'import json,sys; assert json.load(sys.stdin)["status"] == "healthy"'
              then
                echo "Deployment healthy"
                exit 0
              fi
              sleep 5
            done

            echo "Health check failed"
            docker logs --tail 50 flask-app
            exit 1
```

### How the workflow works

- **Test:** checks out the source, sets up Python 3.11, installs dependencies and runs Pytest. Failure stops the build.
- **Build:** runs only after tests pass, authenticates to Docker Hub and publishes two tags: latest for convenience and the commit SHA for release traceability.
- **Deploy:** runs only after build success, uses the dedicated SSH credentials and verifies the server host fingerprint. Private images require EC2's Docker login to be prepared. If the key is protected, add the passphrase input documented earlier. Restore the authorized runner path from Step 12.
- **Pull before removal:** the existing container remains in place if pulling the new image fails.
- **Replace and restart:** remove the old container, start the exact new image with port mapping and restart policy.
- **Health gate:** on EC2, retry the HTTP request and verify the JSON status. curl fails on HTTP errors and has a bounded timeout. If all attempts fail, print Docker logs and return a nonzero exit code.

The example keeps the action versions used in the original learning setup. Review supported releases and pin verified commit SHAs before using it outside a lab. It is single-host deployment: there is a short downtime window and a failed release will not automatically restore the previous image. Automatic rollback is intentionally a later milestone, not a capability I claim here.

## 15. Resolve the final website access issue

After resolving SSH authentication, the website unexpectedly stopped being reachable although it had worked the previous day. This was a different problem.

Start with the application on the server and work outward. Do not change keys or rebuild the image until you know which layer failed.

**On EC2:**

```bash
docker ps -a
docker logs --tail 50 flask-app
docker port flask-app
curl -v --max-time 10 http://localhost:5000/health
sudo ss -tlnp | grep ':5000'
```

If the container is up, its port is published and localhost returns healthy, check the external route. Verify the EC2 public IP address and use an HTTP URL, not HTTPS unless TLS has been configured.

**On the Windows workstation:**

```powershell
Test-NetConnection -ComputerName EC2_PUBLIC_IP -Port 5000
curl.exe -v --max-time 10 http://EC2_PUBLIC_IP:5000/health
```

If localhost works while external TCP fails, inspect the attached security group and external network path. In my case, the confirmed root cause was that I had deleted the inbound TCP 5000 rule while working on the security group.

### The confirmed fix

1. Go to AWS Console > EC2 > Instances, select the server.
2. Open Security and click the attached security group.
3. Select Inbound rules > Edit inbound rules > Add rule.
4. Select Custom TCP, port range 5000, source My IP (or the authorized demo viewer CIDR).
5. Save changes and reload `http://EC2_PUBLIC_IP:5000/`.
6. Check `http://EC2_PUBLIC_IP:5000/health` and the workflow's health result.

After restoring the rule, I confirmed that the site worked and the health check was successful.

**Key lesson:** an EC2-local health check and external browser access test different things. A green internal check proves the application responds on the host; it does not prove internet reachability. Keep SSH access (22) and application access (5000) independently controlled.

## 16. Validate the end-to-end system

Make a small, visible change to the home page, for example change its greeting. Keep the tests and health endpoint valid. Run:

```bash
python -m pytest -v
git status
git add app.py
git commit -m "Verify automated deployment"
git push origin main
```

In GitHub Actions, open the latest run. Verify test, build, and deploy jobs. In Docker Hub, check the newly published tag. On EC2, confirm the running image and health:

```bash
docker ps
docker inspect --format '{{.Config.Image}}' flask-app
curl -fsS http://localhost:5000/health
```

From your workstation, open the website and confirm the greeting changed. Compare the commit SHA with the image tag if using the reference workflow.

### Prove that the CI gate works (optional demonstration)

On a temporary test branch or controlled lab run, introduce a failing assertion and confirm Pytest returns nonzero. If using only the main-branch workflow, temporarily run a dedicated test-only workflow on that branch, rather than pushing bad code to a real production branch. Revert the test change. With a failure in the test job of the full workflow, build and deploy are skipped because of job dependencies.

Capture evidence for the GitHub portfolio: a screenshot of the green workflow, Docker Hub image tags, a healthy application response, and a sanitized EC2 `docker ps`. Do not include actual secrets, keys, account identifiers or unnecessary infrastructure addresses. The README accompanying this article summarizes the architecture, skills and troubleshooting results.

## 17. Docker and troubleshooting quick reference

Use commands on the machine that owns the relevant Docker daemon. A local container is not the EC2 container.

| Command | Why and where |
| --- | --- |
| docker version | Verify CLI and daemon, workstation/EC2. |
| docker build -t NAME . | Build image from local Dockerfile. |
| docker images | List locally stored images. |
| docker tag SOURCE TARGET | Create an additional image tag before pushing. |
| docker login -u USER | Authenticate to registry using a token. |
| docker push IMAGE:TAG | Publish an image from workstation or CI. |
| docker pull IMAGE:TAG | Retrieve an image on EC2. |
| docker run -d -p 5000:5000 IMAGE | Start a detached container with a published port. |
| docker ps | List running containers. |
| docker ps -a | Include exited/stopped containers. |
| docker logs --tail 50 flask-app | Diagnose startup or application errors. |
| docker logs -f flask-app | Follow live application logs (Ctrl+C exits). |
| docker port flask-app | Check host/container port mapping. |
| docker inspect flask-app | Inspect image, state and configuration; sanitize output before sharing. |
| docker stop flask-app | Stop only the named container. |
| docker rm flask-app | Remove the stopped container. |
| docker rm -f flask-app | Stop/remove named container before replacement. |
| docker system df | Check Docker disk usage on EC2. |
| docker logout | Remove saved registry login when no longer needed. |

### Troubleshooting decision table

| Symptom | First check | Next action |
| --- | --- | --- |
| No module named flask | requirements.txt; pip show Flask | Install dependencies before tests. |
| Exit code 1 | Exact failed step | Read preceding logs rather than assume Pytest failed. |
| Browser authentication waiting | docker login mode | Use -u and a PAT, or complete device login. |
| Port 22 timeout/unreachable | Runner TCP test | Check current IP, security group, route, NACL and ssh service. |
| Handshake authentication error | Secret/key correctness | Test exact key; copy full private key; check public key and permissions. |
| Docker pull access denied | Image/tag and registry token | Authenticate as deployment user, verify read permissions. |
| Container exits | docker ps -a; docker logs | Fix the runtime error and rebuild. |
| Local health fails | Port mapping, logs, Flask bind | Validate container and endpoint from EC2. |
| Local health succeeds but website fails | Public IP, inbound 5000 | Restore authorized browser access (confirmed fix). |

## Conclusion: what this project taught me

I began with a Flask tutorial and progressed to an automated deployment on AWS. I learned that each stage is a separate system with its own failure modes: a Python environment, CI runner, container registry, cloud network, SSH identity, container runtime and application.

The project strengthened my ability to separate symptoms from root causes. I learned to read logs, validate connectivity independently of authentication, protect credentials, test the exact key, inspect Docker state and distinguish local health from public access.

The working baseline is a single EC2 host with automated testing, image publishing, SSH deployment and health verification. It is a strong foundation for further DevOps learning, not a claim of a production-grade, highly available service. I will retain this baseline before implementing automatic rollback, vulnerability scanning, infrastructure as code, HTTPS and safer private deployment mechanisms.

**Cost and cleanup:** when the lab is no longer needed, remove temporary SSH access and unused credentials; stop or terminate EC2 as appropriate, and review EBS volumes and public IPv4 allocation. Stopping an instance does not necessarily eliminate all charges. Retain the project source and sanitized evidence.

## References and further reading

- Original inspiration: [DEV Community tutorial](https://dev.to/adeleke123/from-flask-app-to-cicd-pipeline-with-github-actions-docker-hub-aoa).
- Python: [Virtual environments](https://docs.python.org/3/library/venv.html).
- Docker: [docker login](https://docs.docker.com/reference/cli/docker/login/) and [personal access tokens](https://docs.docker.com/security/access-tokens/personal-access-tokens/).
- GitHub: [Hosted runner networking](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) and [secure use of Actions](https://docs.github.com/en/actions/reference/security/secure-use).
- AWS: [EC2 security group rules](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html) and [changing security groups](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/changing-security-group.html).
- SSH deployment action: [appleboy/ssh-action](https://github.com/appleboy/ssh-action).
