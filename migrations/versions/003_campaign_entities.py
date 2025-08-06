"""Add campaign entity tables

Revision ID: 003
Revises: 002
Create Date: 2025-08-03 21:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create characters table
    op.create_table('characters',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('character_type', sa.String(length=50), nullable=False),
        sa.Column('attributes', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_characters_workspace_id', 'characters', ['workspace_id'], unique=False)
    op.create_index('idx_characters_name', 'characters', ['name'], unique=False)
    op.create_index('idx_characters_type', 'characters', ['character_type'], unique=False)

    # Create locations table
    op.create_table('locations',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('location_type', sa.String(length=50), nullable=False),
        sa.Column('parent_location_id', postgresql.UUID(), nullable=True),
        sa.Column('attributes', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['parent_location_id'], ['locations.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_locations_workspace_id', 'locations', ['workspace_id'], unique=False)
    op.create_index('idx_locations_name', 'locations', ['name'], unique=False)
    op.create_index('idx_locations_parent', 'locations', ['parent_location_id'], unique=False)

    # Create sessions table
    op.create_table('sessions',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('session_date', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('agenda', sa.Text(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('session_number', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_sessions_workspace_id', 'sessions', ['workspace_id'], unique=False)
    op.create_index('idx_sessions_date', 'sessions', ['session_date'], unique=False)
    op.create_index('idx_sessions_status', 'sessions', ['status'], unique=False)

    # Create journal_entries table
    op.create_table('journal_entries',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('entry_type', sa.String(length=50), nullable=False),
        sa.Column('entry_date', sa.Date(), nullable=False),
        sa.Column('is_major_event', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_journal_workspace_id', 'journal_entries', ['workspace_id'], unique=False)
    op.create_index('idx_journal_date', 'journal_entries', ['entry_date'], unique=False)
    op.create_index('idx_journal_type', 'journal_entries', ['entry_type'], unique=False)

    # Create items table
    op.create_table('items',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('item_type', sa.String(length=50), nullable=False),
        sa.Column('rarity', sa.String(length=20), nullable=False),
        sa.Column('properties', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('value_gp', sa.Integer(), nullable=True),
        sa.Column('weight_lbs', sa.DECIMAL(precision=5, scale=2), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_items_workspace_id', 'items', ['workspace_id'], unique=False)
    op.create_index('idx_items_name', 'items', ['name'], unique=False)
    op.create_index('idx_items_type', 'items', ['item_type'], unique=False)
    op.create_index('idx_items_rarity', 'items', ['rarity'], unique=False)

    # Create information table
    op.create_table('information',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('info_type', sa.String(length=50), nullable=False),
        sa.Column('source_type', sa.String(length=50), nullable=True),
        sa.Column('is_player_visible', sa.Boolean(), nullable=False),
        sa.Column('discovery_method', sa.Text(), nullable=True),
        sa.Column('importance_level', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('deleted_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_information_workspace_id', 'information', ['workspace_id'], unique=False)
    op.create_index('idx_information_title', 'information', ['title'], unique=False)
    op.create_index('idx_information_type', 'information', ['info_type'], unique=False)
    op.create_index('idx_information_visibility', 'information', ['is_player_visible'], unique=False)
    op.create_index('idx_information_importance', 'information', ['importance_level'], unique=False)

    # Create entity_relationships table
    op.create_table('entity_relationships',
        sa.Column('id', postgresql.UUID(), nullable=False),
        sa.Column('workspace_id', postgresql.UUID(), nullable=False),
        sa.Column('from_entity_type', sa.String(length=50), nullable=False),
        sa.Column('from_entity_id', postgresql.UUID(), nullable=False),
        sa.Column('to_entity_type', sa.String(length=50), nullable=False),
        sa.Column('to_entity_id', postgresql.UUID(), nullable=False),
        sa.Column('relationship_type', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('from_entity_type', 'from_entity_id', 'to_entity_type', 'to_entity_id', 'relationship_type', name='unique_entity_relationship')
    )
    op.create_index('idx_relationships_from', 'entity_relationships', ['from_entity_type', 'from_entity_id'], unique=False)
    op.create_index('idx_relationships_to', 'entity_relationships', ['to_entity_type', 'to_entity_id'], unique=False)
    op.create_index('idx_relationships_workspace', 'entity_relationships', ['workspace_id'], unique=False)

    # Add full-text search support
    # Add tsvector columns for full-text search
    op.add_column('characters', sa.Column('search_vector', postgresql.TSVECTOR(), nullable=True))
    op.add_column('locations', sa.Column('search_vector', postgresql.TSVECTOR(), nullable=True))
    op.add_column('sessions', sa.Column('search_vector', postgresql.TSVECTOR(), nullable=True))
    op.add_column('journal_entries', sa.Column('search_vector', postgresql.TSVECTOR(), nullable=True))
    op.add_column('items', sa.Column('search_vector', postgresql.TSVECTOR(), nullable=True))
    op.add_column('information', sa.Column('search_vector', postgresql.TSVECTOR(), nullable=True))

    # Create function to update search vectors
    op.execute("""
        CREATE OR REPLACE FUNCTION update_search_vector() RETURNS trigger AS $$
        BEGIN
            IF TG_TABLE_NAME = 'characters' THEN
                NEW.search_vector := to_tsvector('english', COALESCE(NEW.name, '') || ' ' || COALESCE(NEW.description, ''));
            ELSIF TG_TABLE_NAME = 'locations' THEN
                NEW.search_vector := to_tsvector('english', COALESCE(NEW.name, '') || ' ' || COALESCE(NEW.description, ''));
            ELSIF TG_TABLE_NAME = 'sessions' THEN
                NEW.search_vector := to_tsvector('english', COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.description, '') || ' ' || COALESCE(NEW.notes, ''));
            ELSIF TG_TABLE_NAME = 'journal_entries' THEN
                NEW.search_vector := to_tsvector('english', COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.content, ''));
            ELSIF TG_TABLE_NAME = 'items' THEN
                NEW.search_vector := to_tsvector('english', COALESCE(NEW.name, '') || ' ' || COALESCE(NEW.description, ''));
            ELSIF TG_TABLE_NAME = 'information' THEN
                NEW.search_vector := to_tsvector('english', COALESCE(NEW.title, '') || ' ' || COALESCE(NEW.content, ''));
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    # Create triggers to maintain search vectors
    op.execute("""
        CREATE TRIGGER characters_search_trigger BEFORE INSERT OR UPDATE ON characters
            FOR EACH ROW EXECUTE FUNCTION update_search_vector();
    """)
    op.execute("""
        CREATE TRIGGER locations_search_trigger BEFORE INSERT OR UPDATE ON locations
            FOR EACH ROW EXECUTE FUNCTION update_search_vector();
    """)
    op.execute("""
        CREATE TRIGGER sessions_search_trigger BEFORE INSERT OR UPDATE ON sessions
            FOR EACH ROW EXECUTE FUNCTION update_search_vector();
    """)
    op.execute("""
        CREATE TRIGGER journal_search_trigger BEFORE INSERT OR UPDATE ON journal_entries
            FOR EACH ROW EXECUTE FUNCTION update_search_vector();
    """)
    op.execute("""
        CREATE TRIGGER items_search_trigger BEFORE INSERT OR UPDATE ON items
            FOR EACH ROW EXECUTE FUNCTION update_search_vector();
    """)
    op.execute("""
        CREATE TRIGGER information_search_trigger BEFORE INSERT OR UPDATE ON information
            FOR EACH ROW EXECUTE FUNCTION update_search_vector();
    """)

    # Create GIN indexes for search
    op.create_index('idx_characters_search', 'characters', ['search_vector'], unique=False, postgresql_using='gin')
    op.create_index('idx_locations_search', 'locations', ['search_vector'], unique=False, postgresql_using='gin')
    op.create_index('idx_sessions_search', 'sessions', ['search_vector'], unique=False, postgresql_using='gin')
    op.create_index('idx_journal_search', 'journal_entries', ['search_vector'], unique=False, postgresql_using='gin')
    op.create_index('idx_items_search', 'items', ['search_vector'], unique=False, postgresql_using='gin')
    op.create_index('idx_information_search', 'information', ['search_vector'], unique=False, postgresql_using='gin')

    # Enable Row Level Security on campaign entity tables
    op.execute("ALTER TABLE characters ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE locations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE sessions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE journal_entries ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE items ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE information ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE entity_relationships ENABLE ROW LEVEL SECURITY")

    # Create RLS policies for campaign entities - users can access entities in workspaces they're members of
    for table_name in ['characters', 'locations', 'sessions', 'journal_entries', 'items', 'information', 'entity_relationships']:
        op.execute(f"""
            CREATE POLICY {table_name}_workspace_access ON {table_name}
            FOR ALL
            USING (
                workspace_id IN (
                    SELECT workspace_id FROM workspace_members 
                    WHERE user_id = current_user_id() AND is_active = TRUE
                ) OR workspace_id IN (
                    SELECT id FROM workspaces 
                    WHERE owner_id = current_user_id()
                )
            )
        """)


def downgrade() -> None:
    # Drop RLS policies
    for table_name in ['characters', 'locations', 'sessions', 'journal_entries', 'items', 'information', 'entity_relationships']:
        op.execute(f"DROP POLICY IF EXISTS {table_name}_workspace_access ON {table_name}")

    # Disable RLS
    op.execute("ALTER TABLE entity_relationships DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE information DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE items DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE journal_entries DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE sessions DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE locations DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE characters DISABLE ROW LEVEL SECURITY")

    # Drop search indexes
    op.drop_index('idx_information_search', table_name='information', postgresql_using='gin')
    op.drop_index('idx_items_search', table_name='items', postgresql_using='gin')
    op.drop_index('idx_journal_search', table_name='journal_entries', postgresql_using='gin')
    op.drop_index('idx_sessions_search', table_name='sessions', postgresql_using='gin')
    op.drop_index('idx_locations_search', table_name='locations', postgresql_using='gin')
    op.drop_index('idx_characters_search', table_name='characters', postgresql_using='gin')

    # Drop search triggers
    op.execute("DROP TRIGGER IF EXISTS information_search_trigger ON information")
    op.execute("DROP TRIGGER IF EXISTS items_search_trigger ON items")
    op.execute("DROP TRIGGER IF EXISTS journal_search_trigger ON journal_entries")
    op.execute("DROP TRIGGER IF EXISTS sessions_search_trigger ON sessions")
    op.execute("DROP TRIGGER IF EXISTS locations_search_trigger ON locations")
    op.execute("DROP TRIGGER IF EXISTS characters_search_trigger ON characters")

    # Drop search function
    op.execute("DROP FUNCTION IF EXISTS update_search_vector()")

    # Drop search vector columns
    op.drop_column('information', 'search_vector')
    op.drop_column('items', 'search_vector')
    op.drop_column('journal_entries', 'search_vector')
    op.drop_column('sessions', 'search_vector')
    op.drop_column('locations', 'search_vector')
    op.drop_column('characters', 'search_vector')

    # Drop tables
    op.drop_table('entity_relationships')
    op.drop_table('information')
    op.drop_table('items')
    op.drop_table('journal_entries')
    op.drop_table('sessions')
    op.drop_table('locations')
    op.drop_table('characters')