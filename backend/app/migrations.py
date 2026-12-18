"""Transactional, ordered SQLite schema migrations."""
from __future__ import annotations

import sqlite3

MIGRATIONS = (
    (1, "initial-schema-and-legacy-workspace", """
        CREATE TABLE IF NOT EXISTS workspaces(
            id TEXT PRIMARY KEY, name TEXT NOT NULL, created TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS users(
            id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            created TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS memberships(
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('owner','member')),
            created TEXT NOT NULL, PRIMARY KEY(user_id,workspace_id)
        );
        CREATE TABLE IF NOT EXISTS sessions(
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE, csrf_hash TEXT NOT NULL,
            created TEXT NOT NULL, last_seen TEXT NOT NULL, expires_at TEXT NOT NULL,
            revoked INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS sessions_expiry_idx ON sessions(expires_at,revoked);
        CREATE TABLE IF NOT EXISTS schema_migrations(
            version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS campaigns(
            id TEXT PRIMARY KEY, created TEXT NOT NULL, data TEXT NOT NULL,
            workspace_id TEXT REFERENCES workspaces(id)
        );
        CREATE TABLE IF NOT EXISTS optouts(
            address TEXT NOT NULL, created TEXT NOT NULL,
            workspace_id TEXT REFERENCES workspaces(id), PRIMARY KEY(workspace_id,address)
        );
        CREATE TABLE IF NOT EXISTS leads(
            id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL, data TEXT NOT NULL,
            workspace_id TEXT REFERENCES workspaces(id)
        );
        CREATE INDEX IF NOT EXISTS leads_created_idx ON leads(workspace_id,created);
        CREATE INDEX IF NOT EXISTS leads_updated_idx ON leads(workspace_id,updated);
        CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '',
            created TEXT NOT NULL, updated TEXT NOT NULL,
            workspace_id TEXT REFERENCES workspaces(id),
            FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS jobs_state_idx ON jobs(workspace_id,state,updated);
        CREATE TABLE IF NOT EXISTS integration_config(
            provider TEXT NOT NULL, data TEXT NOT NULL, updated TEXT NOT NULL,
            workspace_id TEXT REFERENCES workspaces(id), PRIMARY KEY(workspace_id,provider)
        );
        CREATE TABLE IF NOT EXISTS analytics_events(
            id TEXT PRIMARY KEY, event TEXT NOT NULL, campaign_id TEXT NOT NULL DEFAULT '',
            lead_id TEXT NOT NULL DEFAULT '', source TEXT NOT NULL, occurred TEXT NOT NULL,
            data TEXT NOT NULL, workspace_id TEXT REFERENCES workspaces(id)
        );
        CREATE INDEX IF NOT EXISTS analytics_event_time_idx ON analytics_events(workspace_id,occurred,event);
        CREATE INDEX IF NOT EXISTS analytics_campaign_idx ON analytics_events(workspace_id,campaign_id,occurred);
    """),
    (2, "assign-legacy-data-to-unclaimable-workspace", """
        INSERT OR IGNORE INTO workspaces(id,name,created)
        VALUES('__legacy_workspace__','Legacy workspace (owner assignment required)',strftime('%Y-%m-%dT%H:%M:%fZ','now'));
        UPDATE campaigns SET workspace_id='__legacy_workspace__' WHERE workspace_id IS NULL;
        UPDATE leads SET workspace_id='__legacy_workspace__' WHERE workspace_id IS NULL;
        UPDATE jobs SET workspace_id='__legacy_workspace__' WHERE workspace_id IS NULL;
        UPDATE analytics_events SET workspace_id='__legacy_workspace__' WHERE workspace_id IS NULL;
        UPDATE integration_config SET workspace_id='__legacy_workspace__' WHERE workspace_id IS NULL;
        UPDATE optouts SET workspace_id='__legacy_workspace__' WHERE workspace_id IS NULL;
    """),
)


def migrate(db: sqlite3.Connection) -> None:
    """Apply pending migrations atomically, retaining pre-existing application rows."""
    db.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY,name TEXT NOT NULL,applied_at TEXT NOT NULL)")
    applied = {row[0] for row in db.execute("SELECT version FROM schema_migrations")}
    for version, name, sql in MIGRATIONS:
        if version in applied:
            continue
        db.execute("BEGIN IMMEDIATE")
        try:
            if version == 1:
                # Create the referenced workspace table before adding tenant FKs.
                db.execute("CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY,name TEXT NOT NULL,created TEXT NOT NULL)")
                _upgrade_existing_columns(db)
            if version == 2:
                _rebuild_workspace_keys(db)
            for statement in sql.split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute("INSERT INTO schema_migrations(version,name,applied_at) VALUES(?,?,strftime('%Y-%m-%dT%H:%M:%fZ','now'))", (version, name))
            db.commit()
        except Exception:
            db.rollback()
            raise


def _upgrade_existing_columns(db: sqlite3.Connection) -> None:
    """Add tenant columns to each existing schema without rebuilding JSON records."""
    existing = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    additions = {
        "campaigns": "workspace_id TEXT REFERENCES workspaces(id)",
        "leads": "workspace_id TEXT REFERENCES workspaces(id)",
        "jobs": "workspace_id TEXT REFERENCES workspaces(id)",
        "analytics_events": "workspace_id TEXT REFERENCES workspaces(id)",
        "integration_config": "workspace_id TEXT REFERENCES workspaces(id)",
    }
    # These tables are introduced by migration 1 and may not exist in a legacy database.
    definitions = {
        "campaigns": "id TEXT PRIMARY KEY, created TEXT NOT NULL, data TEXT NOT NULL",
        "leads": "id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL, data TEXT NOT NULL",
        "jobs": "id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, updated TEXT NOT NULL",
        "analytics_events": "id TEXT PRIMARY KEY, event TEXT NOT NULL, campaign_id TEXT NOT NULL DEFAULT '', lead_id TEXT NOT NULL DEFAULT '', source TEXT NOT NULL, occurred TEXT NOT NULL, data TEXT NOT NULL",
        "integration_config": "provider TEXT NOT NULL, data TEXT NOT NULL, updated TEXT NOT NULL",
    }
    for table, definition in definitions.items():
        if table not in existing:
            db.execute(f"CREATE TABLE {table}({definition})")
    existing = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table, column in additions.items():
        if table in existing and "workspace_id" not in {row[1] for row in db.execute(f"PRAGMA table_info({table})")}:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
    if "optouts" not in existing:
        db.execute("CREATE TABLE optouts(address TEXT NOT NULL, created TEXT NOT NULL)")
        existing.add("optouts")
    if "optouts" in existing:
        columns = {row[1] for row in db.execute("PRAGMA table_info(optouts)")}
        if "workspace_id" not in columns:
            db.execute("ALTER TABLE optouts ADD COLUMN workspace_id TEXT REFERENCES workspaces(id)")


def _rebuild_workspace_keys(db: sqlite3.Connection) -> None:
    """Replace legacy globally unique setting/suppression keys with tenant-aware keys."""
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "integration_config" in tables:
        db.execute("ALTER TABLE integration_config RENAME TO integration_config_migration_old")
        db.execute("CREATE TABLE integration_config(provider TEXT NOT NULL,data TEXT NOT NULL,updated TEXT NOT NULL,workspace_id TEXT REFERENCES workspaces(id),PRIMARY KEY(workspace_id,provider))")
        db.execute("INSERT INTO integration_config(provider,data,updated,workspace_id) SELECT provider,data,updated,workspace_id FROM integration_config_migration_old")
        db.execute("DROP TABLE integration_config_migration_old")
    if "optouts" in tables:
        db.execute("ALTER TABLE optouts RENAME TO optouts_migration_old")
        db.execute("CREATE TABLE optouts(address TEXT NOT NULL,created TEXT NOT NULL,workspace_id TEXT REFERENCES workspaces(id),PRIMARY KEY(workspace_id,address))")
        db.execute("INSERT OR IGNORE INTO optouts(address,created,workspace_id) SELECT address,created,workspace_id FROM optouts_migration_old")
        db.execute("DROP TABLE optouts_migration_old")
