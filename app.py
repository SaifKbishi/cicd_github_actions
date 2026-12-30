import os

from flask import Flask

app = Flask(__name__)

@app.route('/')
def hello():
    return "Hello, World! "

@app.route('/holland', methods=['GET'])
def holland():
    print("hello Holland")
    return "Hello, Holland!\n\n </br> Holland is a region in the Netherlands, known for its windmills, tulips, and canals.\n\n"

@app.route('/canada', methods=['GET'])
def canada():
    print("hello world 02")
    return "Hello, Canada!"

@app.route('/israel', methods=['GET'])
def israel():
    return "Hello, Israel!\n\n </br> Israel is a country in the Middle East, known for its rich history and culture.\n\n"

@app.route('/version', methods=['GET'])
def version():
    version = os.getenv("APP_VERSION")
    print(version)
    return f"Version: {version}!"

@app.route("/health")
def health():
    return {"status": "healthy"}, 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)