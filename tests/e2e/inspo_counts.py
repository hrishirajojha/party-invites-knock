"""Counts of inspo sessions in the last day (fresh generations per user, analyses). Run with backend env loaded."""
import os, sys
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
since = datetime.now(timezone.utc) - timedelta(days=1)
fresh = {"first_generated_at": {"$gte": since}, "cap_reset": {"$ne": True}, "owner": {"$ne": True}}
print("total_sessions", db.inspo_sessions.count_documents({}))
print("analyses_24h", db.inspo_sessions.count_documents({"created_at": {"$gte": since}, "cap_reset": {"$ne": True}}))
for u in db.inspo_sessions.distinct("user_id", fresh):
    print("gen_24h user", u, db.inspo_sessions.count_documents({**fresh, "user_id": u}))
if len(sys.argv) > 1:
    s = db.inspo_sessions.find_one({"id": sys.argv[1]}, {"_id": 0, "brief": 1, "occasion": 1, "user_id": 1})
    print(s)
