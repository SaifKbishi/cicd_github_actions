#use an oficial Python image
FROM python:3.9-slim

ARG GIT_SHA=unknown
ENV APP_VERSION=${GIT_SHA}
LABEL org.opencontainers.image.revision="${GIT_SHA}"

#set the working directory in the container
WORKDIR /app

#copy app files
COPY . .

#install dependencies
#RUN pip install Flask
RUN pip install --no-cache-dir -r requirements.txt


#run the application
CMD ["python","app.py"]
