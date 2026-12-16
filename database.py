import os
import time
import threading
import logging
from pathlib import Path
from types import SimpleNamespace

import certifi
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

load_dotenv(Path(__file__).resolve().with_name(".env"))
load_dotenv(Path.home() / ".env", override=False)

MONGO_DB_NAME = "DiscordBotDB"
RECONNECT_COOLDOWN_SECONDS = 15
log = logging.getLogger(__name__)

uri = os.getenv("MONGO_URI")
client = None
db = None

_db_online = False
_last_offline_reason = None
_last_reconnect_try = 0.0
_reconnect_lock = threading.Lock()
_index_lock = threading.Lock()
_index_initialization_started = False
_indexes_initialized = False
_failure_generation = 0
_failure_generation_lock = threading.Lock()


def _note_db_failure():
    global _failure_generation
    with _failure_generation_lock:
        _failure_generation += 1


def get_db_failure_generation() -> int:
    """Monotonic failure marker: reconnecting must not erase a request's failure."""
    with _failure_generation_lock:
        return _failure_generation


class _NullCursor:
    def sort(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def skip(self, *args, **kwargs):
        return self

    def max_time_ms(self, *args, **kwargs):
        return self

    def __iter__(self):
        return iter(())

    def __next__(self):
        raise StopIteration


class _SafeCursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def _mark_failed(self, error):
        global db, client
        db = None
        client = None
        _set_online_status(False, str(error))
        self._cursor = None

    def sort(self, *args, **kwargs):
        if self._cursor is None:
            return self
        try:
            self._cursor = self._cursor.sort(*args, **kwargs)
        except (PyMongoError, OSError) as e:
            self._mark_failed(e)
        return self

    def limit(self, *args, **kwargs):
        if self._cursor is None:
            return self
        try:
            self._cursor = self._cursor.limit(*args, **kwargs)
        except (PyMongoError, OSError) as e:
            self._mark_failed(e)
        return self

    def skip(self, *args, **kwargs):
        if self._cursor is None:
            return self
        try:
            self._cursor = self._cursor.skip(*args, **kwargs)
        except (PyMongoError, OSError) as e:
            self._mark_failed(e)
        return self

    def max_time_ms(self, *args, **kwargs):
        if self._cursor is None:
            return self
        try:
            self._cursor = self._cursor.max_time_ms(*args, **kwargs)
        except (PyMongoError, OSError) as e:
            self._mark_failed(e)
        return self

    def __iter__(self):
        if self._cursor is None:
            return iter(())

        def safe_iter():
            try:
                for item in self._cursor:
                    yield item
            except (PyMongoError, OSError) as e:
                self._mark_failed(e)

        return safe_iter()

    def __next__(self):
        if self._cursor is None:
            raise StopIteration
        try:
            return next(self._cursor)
        except StopIteration:
            raise
        except (PyMongoError, OSError) as e:
            self._mark_failed(e)
            raise StopIteration


def _result_stub(**kwargs):
    base = {"acknowledged": False}
    base.update(kwargs)
    return SimpleNamespace(**base)


def _default_for_method(method_name: str):
    if method_name == "find":
        return _NullCursor()
    if method_name in {"aggregate", "distinct"}:
        return []
    if method_name in {"find_one", "find_one_and_update", "find_one_and_delete", "find_one_and_replace"}:
        return None
    if method_name == "count_documents":
        return 0
    if method_name.startswith("insert"):
        return _result_stub(inserted_id=None, inserted_ids=[])
    if method_name.startswith("update") or method_name.startswith("replace"):
        return _result_stub(matched_count=0, modified_count=0, upserted_id=None)
    if method_name.startswith("delete"):
        return _result_stub(deleted_count=0)
    return None


def _set_online_status(is_online: bool, reason: str | None = None):
    global _db_online, _last_offline_reason
    if not is_online:
        _note_db_failure()
    if _db_online == is_online:
        if not is_online and reason and reason != _last_offline_reason:
            _last_offline_reason = reason
            log.warning("mongodb_unavailable reason=%s", reason)
        return
    _db_online = is_online
    if is_online:
        _last_offline_reason = None
        log.info("mongodb_reconnected")
    else:
        _last_offline_reason = reason
        msg = "MongoDB indisponivel. Entrando em modo degradado."
        if reason:
            msg += f" Motivo: {reason}"
        log.warning("mongodb_degraded reason=%s", reason or "-")


def is_db_online() -> bool:
    return _db_online


def _build_client() -> MongoClient | None:
    if not uri:
        return None
    return MongoClient(
        uri,
        tlsCAFile=certifi.where(),
        connectTimeoutMS=15000,
        socketTimeoutMS=30000,
        serverSelectionTimeoutMS=8000,
        retryReads=True,
        retryWrites=True,
    )


def _connect_once() -> bool:
    global client, db
    if not uri:
        log.error("MONGO_URI ausente.")
        _set_online_status(False, "MONGO_URI ausente")
        return False

    try:
        new_client = _build_client()
        if new_client is None:
            _set_online_status(False, "cliente nao criado")
            return False
        new_client.admin.command("ping")
        client = new_client
        db = client.get_database(MONGO_DB_NAME)
        _set_online_status(True)
        initializer = globals().get("initialize_indexes_safely")
        if initializer:
            initializer()
        return True
    except Exception as e:
        client = None
        db = None
        _set_online_status(False, str(e))
        return False


def _ensure_connection() -> bool:
    global _last_reconnect_try
    if db is not None:
        return True
    if not uri:
        return False

    now = time.time()
    if now - _last_reconnect_try < RECONNECT_COOLDOWN_SECONDS:
        return False

    with _reconnect_lock:
        now = time.time()
        if db is not None:
            return True
        if now - _last_reconnect_try < RECONNECT_COOLDOWN_SECONDS:
            return False
        _last_reconnect_try = now
        return _connect_once()


class ResilientCollection:
    def __init__(self, collection_name: str):
        self.collection_name = collection_name

    def _get_collection(self):
        if db is None and not _ensure_connection():
            return None
        if db is None:
            return None
        return db[self.collection_name]

    def __getattr__(self, method_name):
        def safe_method(*args, **kwargs):
            # Transactions must abort on errors, never convert failed writes or
            # lazy cursor failures into the degraded-mode defaults.
            session = kwargs.get("session")
            if session is not None:
                col = session.client[MONGO_DB_NAME][self.collection_name]
                return getattr(col, method_name)(*args, **kwargs)
            col = self._get_collection()
            if col is None:
                _note_db_failure()
                return _default_for_method(method_name)
            try:
                method = getattr(col, method_name)
                result = method(*args, **kwargs)
                _set_online_status(True)
                if method_name in {"find", "aggregate"}:
                    return _SafeCursor(result)
                return result
            except (PyMongoError, OSError) as e:

                global db, client
                db = None
                client = None
                _set_online_status(False, str(e))
                return _default_for_method(method_name)

        return safe_method


class TransactionUnavailable(RuntimeError):
    """A financial operation could not be confirmed atomically."""


def run_transaction(callback):
    """Run a synchronous, retryable DB-only callback on the shared client.

    No Discord calls or other external side effects may occur in callback.
    Session-bound resilient collections deliberately propagate driver errors.
    Standalone MongoDB deployments fail closed: no non-atomic fallback.
    """
    if not _ensure_connection() or client is None:
        raise TransactionUnavailable("Banco indisponível para confirmar a operação.")
    try:
        with client.start_session() as session:
            return session.with_transaction(
                callback, read_concern=ReadConcern("snapshot"),
                write_concern=WriteConcern("majority"), max_commit_time_ms=10000,
            )
    except (PyMongoError, OSError) as error:
        _note_db_failure()
        log.warning("mongodb_transaction_failed error_type=%s", type(error).__name__)
        raise TransactionUnavailable("Não foi possível confirmar a operação no banco.") from error


log.info("mongodb_connecting")
if _connect_once():
    log.info("mongodb_connected")
else:
    log.warning("mongodb_starting_degraded")


msg_col = ResilientCollection("contador")
event_col = ResilientCollection("evento_data")
vip_col = ResilientCollection("vip_roles")
vip_recovery_logs_col = ResilientCollection("vip_recovery_logs")
vip_role_presets_col = ResilientCollection("vip_role_presets")
temp_col = ResilientCollection("temproles")
voice_col = ResilientCollection("voice_data")
guilds_col = ResilientCollection("guilds")
updates_col = ResilientCollection("updates")
welcome_dm_logs_col = ResilientCollection("welcome_dm_logs")
eco_users_col = ResilientCollection("eco_users")
eco_settings_col = ResilientCollection("eco_settings")
eco_shop_col = ResilientCollection("eco_shop")
eco_limits_col = ResilientCollection("eco_limits")
eco_logs_col = ResilientCollection("eco_logs")
eco_admin_logs_col = ResilientCollection("eco_admin_logs")
eco_vip_transactions_col = ResilientCollection("eco_vip_transactions")
admin_audit_logs_col = ResilientCollection("admin_audit_logs")
profiles_col = ResilientCollection("member_profiles")
profile_ideas_col = ResilientCollection("profile_ideas")
profile_beta_col = ResilientCollection("profile_beta")
profile_finals_col = ResilientCollection("profile_finals")
guild_contributions_col = ResilientCollection("guild_contributions")
guild_history_col = ResilientCollection("guild_history")
guild_reward_receipts_col = ResilientCollection("guild_reward_receipts")


def _initialize_indexes():
    global _indexes_initialized, _index_initialization_started
    try:
        if db is None and not _ensure_connection():
            return
        specs = {
            "guild_history": [
                ([("guild_id", 1), ("updated_at", -1)], "guild_history_guild_updated"),
                ([("guild_id", 1), ("type", 1)], "guild_history_funding"),
            ],
            "guild_contributions": [
                ([("server_id", 1), ("user_id", 1)], "contributions_server_member"),
            ],
            "profile_finals": [
                ([("guild_id", 1), ("winners", 1)], "profile_finals_winners"),
            ],
            "contador": [
                ([("stats_monthly.key", 1), ("stats_monthly.value", -1), ("_id", 1)], "chat_month_rank"),
                ([("guild_id", 1)], "chat_guild_id"),
            ],
            "voice_data": [
                ([("guild_id", 1)], "voice_guild_id"),
            ],
            "profile_ideas": [
                ([("guild_id", 1), ("author_id", 1), ("status", 1)], "profile_ideas_by_author"),
            ],
            "member_profiles": [
                ([("guild_id", 1), ("user_id", 1)], "member_profiles_guild_user"),
            ],
            "vip_roles": [
                ([("guild_id", 1)], "vip_roles_guild_id"),
                ([("user_id", 1)], "vip_roles_user_id"),
                ([("role_id", 1)], "vip_roles_role_id"),
                ([("status", 1)], "vip_roles_status"),
                ([("role_source", 1), ("role_id", 1)], "vip_roles_common_source_role"),
                ([("highlight_id", 1)], "vip_roles_highlight_id"),
            ],
            "vip_role_presets": [
                ([("guild_id", 1)], "vip_presets_guild_id"),
                ([("user_id", 1)], "vip_presets_user_id"),
            ],
            "temproles": [
                ([("guild_id", 1)], "temproles_guild_id"),
                ([("guild_id", 1), ("end_time", 1)], "temproles_guild_end_time"),
            ],
            "vip_recovery_logs": [
                ([("source", 1)], "vip_logs_source"),
                ([("created_at", -1)], "vip_logs_created_at"),
                ([("user_id", 1)], "vip_logs_user_id"),
            ],
            "eco_vip_transactions": [
                ([("guild_id", 1), ("created_at", -1)], "eco_vip_transactions_guild_created"),
                ([("buyer_id", 1), ("created_at", -1)], "eco_vip_transactions_buyer_created"),
                ([("sku", 1)], "eco_vip_transactions_sku"),
            ],
            "guilds": [
                ([("members.user_id", 1)], "guilds_members_user_id"),
                ([("leader_id", 1)], "guilds_leader_id"),
                ([("name", 1)], "guilds_name"),
            ],
            "welcome_dm_logs": [
                ([("type", 1), ("guild_id", 1), ("user_id", 1)], "welcome_dm_logs_type_guild_user"),
                ([("guild_id", 1), ("created_at", -1)], "welcome_dm_logs_guild_created"),
                ([("user_id", 1)], "welcome_dm_logs_user_id"),
                ([("status", 1)], "welcome_dm_logs_status"),
            ],
            "updates": [
                ([("user_id", 1)], "updates_user_id"),
            ],
            "admin_audit_logs": [
                ([("created_at", -1)], "admin_audit_logs_created_at"),
                ([("category", 1), ("created_at", -1)], "admin_audit_logs_category_created"),
                ([("action", 1), ("created_at", -1)], "admin_audit_logs_action_created"),
            ],
        }
        for collection_name, indexes in specs.items():
            for keys, name in indexes:
                db[collection_name].create_index(keys, name=name)
        db["guild_reward_receipts"].create_index(
            "created_at", name="guild_reward_receipts_expiry", expireAfterSeconds=7 * 86400,
        )
        _indexes_initialized = True
        log.info("Indices VIP/temproles/transacoes verificados com sucesso.")
    except Exception as e:
        log.warning("Nao foi possivel inicializar indices VIP agora: %s", e)
    finally:
        with _index_lock:
            _index_initialization_started = False


def initialize_indexes_safely():
    global _index_initialization_started
    with _index_lock:
        if _indexes_initialized or _index_initialization_started:
            return
        _index_initialization_started = True
    threading.Thread(target=_initialize_indexes, name="mongodb-index-init", daemon=True).start()


initialize_indexes_safely()
