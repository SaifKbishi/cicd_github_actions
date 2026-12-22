docker run -d --name flask-app -p 5000:5000 19820401/cicd_github_actions:latest


git add .
git commit -m "test automated CI/CD deployment"
git push origin main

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

############################################

############################################
