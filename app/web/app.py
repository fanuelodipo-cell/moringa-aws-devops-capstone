import os
import json
import uuid
import pymysql
import boto3
from flask import Flask, request, jsonify

app = Flask(__name__)

sqs = boto3.client("sqs", region_name=os.getenv("AWS_REGION", "eu-west-2"))
QUEUE_URL = os.environ["SQS_QUEUE_URL"]

def db():
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        connect_timeout=5,
        autocommit=True
    )

@app.get("/health")
def health():
    return jsonify(status="healthy"), 200

@app.post("/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    if not data.get("item"):
        return jsonify(error="item is required"), 400

    order_id = str(uuid.uuid4())

    connection = db()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id VARCHAR(36) PRIMARY KEY,
                    item VARCHAR(255) NOT NULL,
                    status VARCHAR(30) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute(
                "INSERT INTO orders (id,item,status) VALUES (%s,%s,%s)",
                (order_id, data["item"], "QUEUED")
            )
    finally:
        connection.close()

    sqs.send_message(
        QueueUrl=QUEUE_URL,
        MessageBody=json.dumps({"order_id": order_id})
    )

    return jsonify(order_id=order_id, status="QUEUED"), 202

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
