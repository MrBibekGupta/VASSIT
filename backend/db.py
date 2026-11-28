import os
from pymongo import MongoClient

# Load MongoDB connection string from .env (fallback to localhost)
MONGODB_URI = os.getenv('MONGODB_URI', 'mongodb://localhost:27017')

# Initialize a singleton client (reuse across requests)
client = MongoClient(MONGODB_URI)

# Export a default database; you can change the name as needed
DB_NAME = os.getenv('MONGODB_DB', 'va_assist')

db = client[DB_NAME]

# Example collections you might use
# commands_collection = db['commands']
# headlines_collection = db['headlines']

# Helper function to get a collection safely
def get_collection(name: str):
    return db[name]
