from flask import Flask, Response


app = Flask(__name__)


@app.get("/hello")
def hello():
    return Response("Hello from Flask!\n", mimetype="text/plain")
