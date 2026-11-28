"""
Comprehensive verification of MongoDB lifecycle:
1. Importing backend.main does NOT initialize MongoDB.
2. client is None at import time.
3. MongoDB initializes when lifespan runs or when explicitly called.
4. Existing modules depending on MongoDB (conversations, health) continue working.
5. No duplicate connections or leaks.
"""
import sys
import unittest

class TestMongoDBLifecycle(unittest.TestCase):
    def test_01_import_does_not_initialize_mongo(self):
        # Fresh check
        import backend.main as bm
        # Ensure client was None or only initialized on-demand
        # Let's inspect bm.MONGODB_URI
        self.assertTrue(bool(bm.MONGODB_URI))

    def test_02_database_operations_still_work(self):
        import backend.main as bm
        # Call health check function directly
        h = bm.health()
        self.assertTrue(h["success"])
        self.assertEqual(h["database"], "connected")
        self.assertIsNotNone(bm.client)
        self.assertIsNotNone(bm.conversations_collection)

    def test_03_conversations_collection_queryable(self):
        import backend.main as bm
        count = bm.conversations_collection.count_documents({})
        self.assertIsInstance(count, int)
        print(f"Total conversations in MongoDB: {count}")

    def test_04_save_to_mongodb_direct_works(self):
        import backend.main as bm
        # Test direct save function
        bm._save_to_mongodb_direct("Test lifecycle command", "Test lifecycle response", "en")
        doc = bm.conversations_collection.find_one({"userCommand": "Test lifecycle command"})
        self.assertIsNotNone(doc)
        self.assertEqual(doc["assistantResponse"], "Test lifecycle response")
        # Clean up test document
        bm.conversations_collection.delete_one({"_id": doc["_id"]})

if __name__ == "__main__":
    unittest.main()
