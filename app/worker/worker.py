import os
import json
import time
import boto3
import pymysql
import redis

region = os.getenv("AWS_REGION", "eu-west-2")
sqs = boto3.client("sqs", region_name=region)
queue_url = os.environ["SQS_QUEUE_URL"]

cache = redis.Redis(
    host=os.environ["REDIS_HOST"],
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=5
)

def db():
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        connect_timeout=5,
        autocommit=True
    )

while True:
    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=1,
        WaitTimeSeconds=20
    )

    for message in response.get("Messages", []):
        try:
            order_id = json.loads(message["Body"])["order_id"]

            connection = db()
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE orders SET status=%s WHERE id=%s",
                        ("PROCESSED", order_id)
                    )
            finally:
                connection.close()

            cache.setex(f"order:{order_id}", 86400, "PROCESSED")

            sqs.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=message["ReceiptHandle"]
            )
            print(f"Processed order {order_id}")

        except Exception as error:
            print(f"Order processing failed: {error}")
            time.sleep(5)
