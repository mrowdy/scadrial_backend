"""Add Row Level Security policies

Revision ID: 002
Revises: 001
Create Date: 2025-01-31 12:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Helper function for current user context
    op.execute("""
        CREATE OR REPLACE FUNCTION current_user_id() RETURNS UUID AS $$
        BEGIN
            RETURN current_setting('app.current_user_id', true)::UUID;
        EXCEPTION
            WHEN OTHERS THEN
                RETURN NULL;
        END;
        $$ LANGUAGE plpgsql STABLE SECURITY DEFINER;
    """)
    
    # Enable RLS on sensitive tables
    op.execute("ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace_members ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace_invitations ENABLE ROW LEVEL SECURITY")
    
    # Workspace access policy - users can only see workspaces they're members of
    op.execute("""
        CREATE POLICY workspace_member_access ON workspaces
        FOR ALL
        USING (
            owner_id = current_user_id() OR
            id IN (
                SELECT workspace_id FROM workspace_members 
                WHERE user_id = current_user_id() AND is_active = TRUE
            )
        )
    """)
    
    # Workspace member visibility policy - users can see members of workspaces they belong to
    op.execute("""
        CREATE POLICY workspace_member_visibility ON workspace_members
        FOR ALL
        USING (
            user_id = current_user_id() OR
            workspace_id IN (
                SELECT workspace_id FROM workspace_members 
                WHERE user_id = current_user_id() AND is_active = TRUE
            )
        )
    """)
    
    # User profile privacy policy - users can see profiles of workspace members
    op.execute("""
        CREATE POLICY user_profile_access ON user_profiles
        FOR ALL
        USING (
            user_id = current_user_id() OR
            user_id IN (
                SELECT wm1.user_id FROM workspace_members wm1
                JOIN workspace_members wm2 ON wm1.workspace_id = wm2.workspace_id
                WHERE wm2.user_id = current_user_id() 
                AND wm1.is_active = TRUE 
                AND wm2.is_active = TRUE
            )
        )
    """)
    
    # Workspace invitation access policy - users can see invitations they created or received
    op.execute("""
        CREATE POLICY workspace_invitation_access ON workspace_invitations
        FOR ALL
        USING (
            created_by = current_user_id() OR
            workspace_id IN (
                SELECT workspace_id FROM workspace_members 
                WHERE user_id = current_user_id() 
                AND is_active = TRUE 
                AND role IN ('owner', 'gm')
            ) OR
            email = (SELECT email FROM users WHERE id = current_user_id())
        )
    """)
    
    # Personal data access policies (users can only access their own data)
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY user_self_access ON users
        FOR ALL
        USING (id = current_user_id())
    """)
    
    op.execute("ALTER TABLE user_sessions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY session_self_access ON user_sessions
        FOR ALL
        USING (user_id = current_user_id())
    """)
    
    op.execute("ALTER TABLE oauth_accounts ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY oauth_self_access ON oauth_accounts
        FOR ALL
        USING (user_id = current_user_id())
    """)
    
    op.execute("ALTER TABLE email_verification_tokens ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY email_token_self_access ON email_verification_tokens
        FOR ALL
        USING (user_id = current_user_id())
    """)
    
    op.execute("ALTER TABLE password_reset_tokens ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY password_token_self_access ON password_reset_tokens
        FOR ALL
        USING (user_id = current_user_id())
    """)


def downgrade() -> None:
    # Drop all RLS policies
    op.execute("DROP POLICY IF EXISTS password_token_self_access ON password_reset_tokens")
    op.execute("DROP POLICY IF EXISTS email_token_self_access ON email_verification_tokens")
    op.execute("DROP POLICY IF EXISTS oauth_self_access ON oauth_accounts")
    op.execute("DROP POLICY IF EXISTS session_self_access ON user_sessions")
    op.execute("DROP POLICY IF EXISTS user_self_access ON users")
    op.execute("DROP POLICY IF EXISTS workspace_invitation_access ON workspace_invitations")
    op.execute("DROP POLICY IF EXISTS user_profile_access ON user_profiles")
    op.execute("DROP POLICY IF EXISTS workspace_member_visibility ON workspace_members")
    op.execute("DROP POLICY IF EXISTS workspace_member_access ON workspaces")
    
    # Disable RLS on all tables
    op.execute("ALTER TABLE password_reset_tokens DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE email_verification_tokens DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE oauth_accounts DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_sessions DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace_invitations DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_profiles DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace_members DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspaces DISABLE ROW LEVEL SECURITY")
    
    # Drop helper function
    op.execute("DROP FUNCTION IF EXISTS current_user_id()")