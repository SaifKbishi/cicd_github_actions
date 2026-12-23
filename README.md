Build the image:
	docker build -t 19820401/cicd_github_actions:v1.01 .
Run:
	docker run -d --pull=always --name cicd_github_actions -p 5000:5000 19820401/cicd_github_actions:v1.01
docker push 19820401/cicd_github_actions:v1.01


docker pull 19820401/cicd_github_actions:v1.01

docker run -d --pull=always --name cicd_github_actions -p 5000:5000 19820401/cicd_github_actions:latest
docker run -d --name cicd_github_actions -p 5000:5000 19820401/cicd_github_actions:v1.01
curl localhost:5000/canada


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
update 03