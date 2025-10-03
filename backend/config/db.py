from pymongo import MongoClient
MONGO_URI ="mongodb+srv://divitc2004_db_user:picture123@cluster0.l7f8nyg.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"
DB_NAME="hacknova"
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
