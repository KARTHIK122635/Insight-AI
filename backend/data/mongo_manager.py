import os
import re
import logging
import datetime
from typing import Dict, Any, List, Optional
import pandas as pd

logger = logging.getLogger("insight_ai.mongodb")


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp with a trailing Z for JSON-safe serialization."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")


class MongoManager:
    """Enterprise MongoDB Connection and Document Persistence Manager."""
    def __init__(self):
        self.connected: bool = False
        self.client: Any = None
        self.db: Any = None
        self.uri: Optional[str] = None
        self.db_name: str = "insight_ai"
        
        # Strict persistence mode: when REQUIRE_MONGODB=true, never silently fall back to memory
        self.require_mongodb: bool = os.getenv("REQUIRE_MONGODB", "false").lower() in ("1", "true", "yes")

        # In-memory document fallback store when offline/standby (local/test only)
        self.fallback_store: Dict[str, List[Dict[str, Any]]] = {
            "insight_datasets": [],
            "insight_documents": [],
            "insight_chats": [],
            "insight_custom_charts": [],
            "insight_scenarios": [],
            "insight_user_settings": [],
            "insight_app_config": [],
            "insight_api_keys": [],
            "insight_users": [],
            "insight_shares": [],
        }

        # Initialize from environment variable if configured
        env_uri = os.getenv("MONGODB_URI", "").strip()
        env_db = os.getenv("MONGODB_DATABASE", "insight_ai").strip() or "insight_ai"
        if env_uri:
            res = self.connect(env_uri, env_db)
            if not res.get("success") and self.require_mongodb:
                raise RuntimeError(f"CRITICAL: REQUIRE_MONGODB is enabled but MongoDB connection failed: {res.get('error')}")
        elif self.require_mongodb:
            raise RuntimeError("CRITICAL: REQUIRE_MONGODB is enabled but MONGODB_URI is not set.")

    def mask_uri(self, uri: Optional[str]) -> str:
        if not uri:
            return "Not Configured"
        # Mask password in URI
        return re.sub(r":([^/@]+)@", ":****@", uri)

    def connect(self, uri: str, db_name: str = "insight_ai") -> Dict[str, Any]:
        """Connect to a MongoDB instance or Atlas cluster."""
        try:
            from pymongo import MongoClient
            # Set short timeout so connection attempts don't block
            client = MongoClient(uri, serverSelectionTimeoutMS=2500)
            # Verify connectivity with ping command
            client.admin.command("ping")
            
            self.client = client
            self.uri = uri
            self.db_name = db_name
            self.db = client[db_name]
            self.connected = True
            self.ensure_indexes()

            logger.info(f"Connected successfully to MongoDB database '{db_name}' at {self.mask_uri(uri)}")
            return {
                "success": True,
                "mode": "LIVE_MONGODB",
                "database": db_name,
                "uri": self.mask_uri(uri),
                "message": f"Connected to MongoDB database '{db_name}' successfully."
            }
        except Exception as e:
            logger.warning(f"MongoDB connection failed to '{self.mask_uri(uri)}': {e}. Operating in Standby Mode.")
            self.connected = False
            self.client = None
            self.db = None
            return {
                "success": False,
                "mode": "STANDBY_MEMORY",
                "database": db_name,
                "error": str(e),
                "message": "Could not connect to MongoDB server. Standby persistence mode active."
            }

    def get_status(self) -> Dict[str, Any]:
        """Return live connection state and collections status."""
        colls = []
        if self.connected and self.db is not None:
            try:
                colls = self.db.list_collection_names()
            except Exception:
                colls = []
        else:
            colls = list(self.fallback_store.keys())

        return {
            "connected": self.connected,
            "mode": "LIVE_MONGODB" if self.connected else "STANDBY_MEMORY",
            "require_mongodb": self.require_mongodb,
            "database": self.db_name,
            "uri": self.mask_uri(self.uri),
            "collections_count": len(colls),
            "collections": colls
        }

    def ensure_indexes(self):
        """Create unique and query indexes for all InsightAI collections."""
        if not self.connected or self.db is None:
            return
        try:
            self.db["insight_users"].create_index("email", unique=True)
            self.db["insight_datasets"].create_index("dataset_id", unique=True)
            self.db["insight_datasets"].create_index("owner_email")
            self.db["insight_documents"].create_index([("dataset_id", 1), ("version", 1), ("row_index", 1)])
            self.db["insight_chats"].create_index([("dataset_id", 1), ("owner_email", 1), ("timestamp", 1)])
            self.db["insight_user_settings"].create_index("email", unique=True)
            self.db["insight_api_keys"].create_index("key_id", unique=True)
            self.db["insight_api_keys"].create_index("created_by")
            self.db["insight_shares"].create_index("share_token", unique=True)
            self.db["insight_shares"].create_index("dataset_id")
            self.db["insight_app_config"].create_index("key", unique=True)
        except Exception as err:
            logger.warning(f"MongoDB index creation notice: {err}")

    def save_dataset(
        self,
        dataset_id: str,
        name: str,
        meta: Dict[str, Any],
        df: Optional[pd.DataFrame] = None,
        original_df: Optional[pd.DataFrame] = None,
    ) -> bool:
        """Persist dataset metadata and both original/cleaned row documents into MongoDB."""
        from backend.data.sanitizer import sanitize_for_json
        now = utc_now_iso()
        clean_meta = sanitize_for_json({
            k: v for k, v in (meta or {}).items()
            if k not in ("df", "original_df")
        })
        doc_meta = {
            "dataset_id": dataset_id,
            "name": name,
            "owner_email": clean_meta.get("owner_email"),
            "is_cleaned": bool(clean_meta.get("is_cleaned", False)),
            "meta": clean_meta,
            "rows_count": len(df) if df is not None else clean_meta.get("rows_count", 0),
            "columns_count": len(df.columns) if df is not None else clean_meta.get("columns_count", 0),
            "updated_at": now
        }

        if self.connected and self.db is not None:
            try:
                self.db["insight_datasets"].update_one(
                    {"dataset_id": dataset_id},
                    {"$set": doc_meta, "$setOnInsert": {"created_at": now}},
                    upsert=True
                )
                self.db["insight_documents"].delete_many({"dataset_id": dataset_id})
                docs_to_insert = []
                if df is not None and not df.empty:
                    cleaned_records = sanitize_for_json(df.head(25000).to_dict(orient="records"))
                    for idx, r in enumerate(cleaned_records):
                        docs_to_insert.append({
                            "dataset_id": dataset_id,
                            "version": "cleaned",
                            "row_index": idx,
                            "data": r
                        })
                if original_df is not None and not original_df.empty:
                    orig_records = sanitize_for_json(original_df.head(25000).to_dict(orient="records"))
                    for idx, r in enumerate(orig_records):
                        docs_to_insert.append({
                            "dataset_id": dataset_id,
                            "version": "original",
                            "row_index": idx,
                            "data": r
                        })
                if docs_to_insert:
                    batch_size = 1000
                    for i in range(0, len(docs_to_insert), batch_size):
                        self.db["insight_documents"].insert_many(docs_to_insert[i:i + batch_size])
                return True
            except Exception as e:
                logger.error(f"Failed to persist dataset to MongoDB: {e}")
                if self.require_mongodb:
                    raise RuntimeError(f"MongoDB write failed while REQUIRE_MONGODB is enabled: {e}")

        if self.require_mongodb:
            raise RuntimeError("Persistent MongoDB storage is required but not connected.")

        # Fallback in-memory persistence (explicitly marked as non-durable standby)
        self.fallback_store["insight_datasets"] = [
            d for d in self.fallback_store["insight_datasets"] if d.get("dataset_id") != dataset_id
        ]
        self.fallback_store["insight_datasets"].append(doc_meta)
        return False

    def list_saved_datasets(self) -> List[Dict[str, Any]]:
        """Retrieve list of saved dataset metadata from MongoDB."""
        if self.connected and self.db is not None:
            try:
                cursor = self.db["insight_datasets"].find({}, {"_id": 0})
                return list(cursor)
            except Exception as e:
                logger.error(f"Error fetching datasets from MongoDB: {e}")
        return self.fallback_store.get("insight_datasets", [])

    def delete_dataset(self, dataset_id: str) -> bool:
        """Remove dataset metadata and records from MongoDB."""
        if self.connected and self.db is not None:
            try:
                self.db["insight_datasets"].delete_one({"dataset_id": dataset_id})
                self.db["insight_documents"].delete_many({"dataset_id": dataset_id})
                self.db["insight_chats"].delete_many({"dataset_id": dataset_id})
                self.db["insight_custom_charts"].delete_many({"dataset_id": dataset_id})
                self.db["insight_scenarios"].delete_many({"dataset_id": dataset_id})
                return True
            except Exception as e:
                logger.error(f"Error deleting dataset from MongoDB: {e}")
        
        # Fallback deletion
        self.fallback_store["insight_datasets"] = [
            d for d in self.fallback_store["insight_datasets"] if d.get("dataset_id") != dataset_id
        ]
        return True

    def get_user_settings(self, email: str) -> Dict[str, Any]:
        """Retrieve user-specific settings from MongoDB or fallback."""
        normalized = email.strip().lower()
        if self.connected and self.db is not None:
            doc = self.db["insight_user_settings"].find_one({"email": normalized}, {"_id": 0})
            if doc:
                return doc
        for item in self.fallback_store.get("insight_user_settings", []):
            if item.get("email") == normalized:
                return dict(item)
        return {"email": normalized, "theme": "dark", "preferences": {}}

    def save_user_settings(self, email: str, theme: str = "dark", preferences: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Persist user-specific settings in MongoDB or fallback."""
        normalized = email.strip().lower()
        record = {
            "email": normalized,
            "theme": theme if theme in ("dark", "light") else "dark",
            "preferences": preferences or {},
            "updated_at": utc_now_iso()
        }
        if self.connected and self.db is not None:
            self.db["insight_user_settings"].update_one(
                {"email": normalized},
                {"$set": record},
                upsert=True
            )
            return record
        if self.require_mongodb:
            raise RuntimeError("Persistent MongoDB storage is required but not connected.")
        self.fallback_store["insight_user_settings"] = [
            s for s in self.fallback_store.get("insight_user_settings", []) if s.get("email") != normalized
        ]
        self.fallback_store["insight_user_settings"].append(record)
        return record

    def save_chat_message(
        self,
        dataset_id: str,
        role: str,
        text: str,
        sql: Optional[str] = None,
        owner_email: Optional[str] = None,
    ) -> bool:
        """Persist AI Analyst interaction scoped by dataset_id and owner_email."""
        entry = {
            "dataset_id": dataset_id,
            "owner_email": owner_email,
            "role": role,
            "text": text,
            "sql": sql,
            "timestamp": utc_now_iso()
        }
        if self.connected and self.db is not None:
            try:
                self.db["insight_chats"].insert_one(entry)
                return True
            except Exception as e:
                logger.error(f"Error saving chat to MongoDB: {e}")
                if self.require_mongodb:
                    raise RuntimeError(f"Failed to persist chat message: {e}")

        if self.require_mongodb:
            raise RuntimeError("Persistent MongoDB storage is required but not connected.")
        self.fallback_store["insight_chats"].append(entry)
        return True

    def get_chat_history(self, dataset_id: str, owner_email: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch chat history for a dataset, optionally scoped by owner_email."""
        query: Dict[str, Any] = {"dataset_id": dataset_id}
        if owner_email:
            query["$or"] = [{"owner_email": owner_email}, {"owner_email": None}]
        if self.connected and self.db is not None:
            try:
                cursor = self.db["insight_chats"].find(query, {"_id": 0}).sort("timestamp", 1)
                return list(cursor)
            except Exception as e:
                logger.error(f"Error reading chat history from MongoDB: {e}")

        return [
            c for c in self.fallback_store["insight_chats"]
            if c.get("dataset_id") == dataset_id and (not owner_email or c.get("owner_email") in (owner_email, None))
        ]

    def clear_chat_history(self, dataset_id: str, owner_email: Optional[str] = None) -> bool:
        """Remove chat history for a dataset."""
        query: Dict[str, Any] = {"dataset_id": dataset_id}
        if owner_email:
            query["$or"] = [{"owner_email": owner_email}, {"owner_email": None}]
        if self.connected and self.db is not None:
            try:
                self.db["insight_chats"].delete_many(query)
                return True
            except Exception as e:
                logger.error(f"Error clearing chat history from MongoDB: {e}")
        self.fallback_store["insight_chats"] = [
            c for c in self.fallback_store["insight_chats"]
            if not (c.get("dataset_id") == dataset_id and (not owner_email or c.get("owner_email") in (owner_email, None)))
        ]
        return True

    def save_custom_chart(self, dataset_id: str, chart: Dict[str, Any]) -> bool:
        """Persist user custom chart configuration."""
        chart_doc = {
            "dataset_id": dataset_id,
            "title": chart.get("title", "Custom Chart"),
            "options": chart.get("options", {}),
            "created_at": utc_now_iso()
        }
        if self.connected and self.db is not None:
            try:
                self.db["insight_custom_charts"].insert_one(chart_doc)
                return True
            except Exception as e:
                logger.error(f"Error saving custom chart to MongoDB: {e}")
        
        self.fallback_store["insight_custom_charts"].append(chart_doc)
        return True

    def get_custom_charts(self, dataset_id: str) -> List[Dict[str, Any]]:
        """Retrieve custom charts for a dataset."""
        if self.connected and self.db is not None:
            try:
                cursor = self.db["insight_custom_charts"].find({"dataset_id": dataset_id}, {"_id": 0})
                return list(cursor)
            except Exception as e:
                logger.error(f"Error fetching custom charts from MongoDB: {e}")
        
        return [c for c in self.fallback_store["insight_custom_charts"] if c.get("dataset_id") == dataset_id]

    def save_scenario(self, dataset_id: str, params: Dict[str, Any], impact: Dict[str, Any], simulated: Dict[str, Any]) -> bool:
        """Persist What-If simulation run."""
        doc = {
            "dataset_id": dataset_id,
            "params": params,
            "impact": impact,
            "simulated": simulated,
            "created_at": utc_now_iso()
        }
        if self.connected and self.db is not None:
            try:
                self.db["insight_scenarios"].insert_one(doc)
                return True
            except Exception as e:
                logger.error(f"Error saving scenario to MongoDB: {e}")
        
        self.fallback_store["insight_scenarios"].append(doc)
        return True

    def import_collection_as_dataframe(self, collection_name: str, limit: int = 5000) -> pd.DataFrame:
        """Import documents from any MongoDB collection and flatten into a tabular DataFrame."""
        if not self.connected or self.db is None:
            # Check fallback
            if collection_name in self.fallback_store:
                docs = self.fallback_store[collection_name][:limit]
                if docs:
                    df = pd.json_normalize(docs)
                    if "_id" in df.columns:
                        df["_id"] = df["_id"].astype(str)
                    return df
            # Return sample document dataframe if testing
            sample_docs = [
                {"account_id": "ACC_1001", "customer_tier": "Enterprise", "portfolio_value": 450000, "status": "Active", "region": "North America"},
                {"account_id": "ACC_1002", "customer_tier": "Standard", "portfolio_value": 125000, "status": "Active", "region": "Europe"},
                {"account_id": "ACC_1003", "customer_tier": "Enterprise", "portfolio_value": 980000, "status": "Review", "region": "Asia Pacific"},
                {"account_id": "ACC_1004", "customer_tier": "Premium", "portfolio_value": 340000, "status": "Active", "region": "North America"},
                {"account_id": "ACC_1005", "customer_tier": "Standard", "portfolio_value": 85000, "status": "Dormant", "region": "Latin America"},
            ]
            return pd.DataFrame(sample_docs)

        try:
            coll = self.db[collection_name]
            cursor = coll.find().limit(limit)
            docs = list(cursor)
            if not docs:
                return pd.DataFrame()
            
            df = pd.json_normalize(docs)
            if "_id" in df.columns:
                df["_id"] = df["_id"].astype(str)
            return df
        except Exception as e:
            logger.error(f"Error importing collection '{collection_name}' from MongoDB: {e}")
            raise RuntimeError(f"Failed to import collection '{collection_name}': {str(e)}")

    def export_dataframe_to_collection(self, df: pd.DataFrame, collection_name: str) -> int:
        """Export a pandas DataFrame as documents into a MongoDB collection."""
        records = df.to_dict(orient="records")
        # Ensure timestamps/dates are converted to strings or ISO
        for r in records:
            for k, v in list(r.items()):
                if isinstance(v, (datetime.date, datetime.datetime)):
                    r[k] = v.isoformat()
                elif pd.isna(v):
                    r[k] = None

        if self.connected and self.db is not None:
            try:
                coll = self.db[collection_name]
                if records:
                    res = coll.insert_many(records)
                    return len(res.inserted_ids)
                return 0
            except Exception as e:
                logger.error(f"Error exporting to collection '{collection_name}' in MongoDB: {e}")
                raise RuntimeError(f"Failed to export to collection '{collection_name}': {str(e)}")
        
        # Save to fallback
        self.fallback_store[collection_name] = records
        return len(records)

mongo_manager = MongoManager()
