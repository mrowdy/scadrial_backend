from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from typing import List
from uuid import UUID

from app.database.connection import get_session
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember, WorkspaceRole
from app.core.dependencies import get_current_user
from app.api.schemas_dir.workspace import (
    WorkspaceCreate,
    WorkspaceUpdate,
    WorkspaceResponse,
    WorkspaceListResponse
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("/", response_model=List[WorkspaceListResponse])
async def get_user_workspaces(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get all workspaces the current user has access to."""
    workspaces = []
    
    # Get workspaces where user is the owner
    owned_result = await session.execute(
        select(Workspace).where(
            Workspace.owner_id == current_user.id,
            Workspace.is_active == True
        )
    )
    owned_workspaces = owned_result.scalars().all()
    
    for workspace in owned_workspaces:
        workspaces.append(WorkspaceListResponse(
            id=workspace.id,
            name=workspace.name,
            description=workspace.description,
            role=WorkspaceRole.OWNER,
            created_at=workspace.created_at,
            updated_at=workspace.updated_at
        ))
    
    # Get workspaces where user is a member
    member_result = await session.execute(
        select(Workspace, WorkspaceMember).join(
            WorkspaceMember,
            Workspace.id == WorkspaceMember.workspace_id
        ).where(
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.is_active == True,
            Workspace.is_active == True,
            Workspace.owner_id != current_user.id  # Exclude owned workspaces
        )
    )
    member_workspaces = member_result.all()
    
    for workspace, member in member_workspaces:
        workspaces.append(WorkspaceListResponse(
            id=workspace.id,
            name=workspace.name,
            description=workspace.description,
            role=member.role,
            created_at=workspace.created_at,
            updated_at=workspace.updated_at
        ))
    
    # Sort by creation date (newest first)
    workspaces.sort(key=lambda w: w.created_at, reverse=True)
    
    return workspaces


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Get a specific workspace by ID."""
    workspace = await session.get(Workspace, workspace_id)
    
    if not workspace or not workspace.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Check if user has access
    member_check_result = await session.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == current_user.id,
            WorkspaceMember.is_active == True
        )
    )
    member_exists = member_check_result.scalar_one_or_none()
    
    has_access = (
        workspace.owner_id == current_user.id or
        member_exists is not None
    )
    
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this workspace"
        )
    
    # Get user's role
    if workspace.owner_id == current_user.id:
        role = WorkspaceRole.OWNER
    else:
        role = member_exists.role if member_exists else None
    
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        owner_id=workspace.owner_id,
        settings=workspace.settings,
        role=role,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at
    )


@router.post("/", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    workspace_data: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Create a new workspace."""
    workspace = Workspace(
        name=workspace_data.name,
        description=workspace_data.description,
        owner_id=current_user.id,
        settings=workspace_data.settings or {}
    )
    
    session.add(workspace)
    await session.commit()
    await session.refresh(workspace)
    
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        owner_id=workspace.owner_id,
        settings=workspace.settings,
        role=WorkspaceRole.OWNER,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at
    )


@router.put("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: UUID,
    workspace_data: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Update a workspace."""
    workspace = await session.get(Workspace, workspace_id)
    
    if not workspace or not workspace.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Only owner can update workspace
    if workspace.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owner can update workspace"
        )
    
    # Update fields
    update_data = workspace_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(workspace, field, value)
    
    session.add(workspace)
    await session.commit()
    await session.refresh(workspace)
    
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        owner_id=workspace.owner_id,
        settings=workspace.settings,
        role=WorkspaceRole.OWNER,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at
    )


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session)
):
    """Delete a workspace (soft delete by marking as inactive)."""
    workspace = await session.get(Workspace, workspace_id)
    
    if not workspace or not workspace.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    # Only owner can delete workspace
    if workspace.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only workspace owner can delete workspace"
        )
    
    # Soft delete
    workspace.is_active = False
    session.add(workspace)
    await session.commit()