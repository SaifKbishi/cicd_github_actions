docker pull 19820401/cicd_github_actions:latest

docker run -d --name cicd_github_actions -p 5000:5000 19820401/cicd_github_actions:latest
curl localhost:5000/canada


git add . \n
git commit -m "test automated CI/CD deployment" \n
git push origin main \n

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
