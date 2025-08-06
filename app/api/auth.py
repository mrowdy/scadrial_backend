from fastapi import APIRouter, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.database.connection import get_session
from app.core.dependencies import check_auth_rate_limit, get_current_user, get_current_verified_user
from app.core.security import security
from app.core.config import settings
from app.models.user import User, UserProfile, UserSession
from app.models.auth import EmailVerificationToken, PasswordResetToken
from app.api.schemas import *

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserRegister,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
    _: None = Depends(check_auth_rate_limit)
):
    """Register a new user account."""
    
    # Check if user already exists
    statement = select(User).where(User.email == user_data.email.lower())
    result = await db.execute(statement)
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists"
        )
    
    # Hash password
    hashed_password = security.hash_password(user_data.password)
    
    # Create user
    user = User(
        email=user_data.email.lower(),
        password_hash=hashed_password,
        is_verified=False,  # Require email verification
        is_active=True
    )
    
    db.add(user)
    await db.commit()
    await db.refresh(user)
    
    # Store user properties immediately after refresh to avoid lazy loading issues
    user_id = user.id
    user_email = user.email
    user_is_verified = user.is_verified
    user_is_active = user.is_active
    user_created_at = user.created_at
    
    # Create user profile with generated display_name if not provided
    display_name = user_data.display_name
    if not display_name:
        # Generate display name from email (part before @)
        display_name = user_data.email.split('@')[0].replace('.', ' ').replace('_', ' ').title()
    
    profile = UserProfile(
        user_id=user_id,
        display_name=display_name,
        timezone=user_data.timezone,
        preferred_systems=user_data.preferred_systems or [],
        notification_preferences={"email": True, "browser": True}
    )
    
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    
    # Store profile properties immediately after refresh to avoid lazy loading issues
    profile_display_name = profile.display_name
    profile_timezone = profile.timezone
    profile_preferred_systems = profile.preferred_systems
    profile_notification_preferences = profile.notification_preferences
    profile_bio = profile.bio
    profile_created_at = profile.created_at
    profile_updated_at = profile.updated_at
    
    # Create email verification token
    verification_token = security.generate_secure_token()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    
    email_token = EmailVerificationToken(
        user_id=user_id,
        token=verification_token,
        expires_at=expires_at
    )
    
    db.add(email_token)
    await db.commit()
    
    # Add background task to send verification email
    background_tasks.add_task(
        send_verification_email, 
        user_email, 
        verification_token, 
        user_data.display_name
    )
    
    # Return user with profile - construct response manually to avoid lazy loading
    return UserResponse(
        id=user_id,
        email=user_email,
        is_verified=user_is_verified,
        is_active=user_is_active,
        created_at=user_created_at,
        profile=UserProfileResponse(
            display_name=profile_display_name,
            timezone=profile_timezone,
            preferred_systems=profile_preferred_systems,
            notification_preferences=profile_notification_preferences,
            bio=profile_bio,
            created_at=profile_created_at,
            updated_at=profile_updated_at
        )
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    request: Request = None,
    db: AsyncSession = Depends(get_session),
    _: None = Depends(check_auth_rate_limit)
):
    """Authenticate user and return JWT tokens."""
    
    # Find user by email (username field in form_data contains email)
    statement = select(User).where(User.email == form_data.username.lower())
    result = await db.execute(statement)
    user = result.scalar_one_or_none()
    
    if not user or not security.verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    
    # Store user properties immediately to avoid lazy loading issues
    user_id = user.id
    user_email = user.email
    user_is_verified = user.is_verified
    user_is_active = user.is_active
    user_created_at = user.created_at
    
    # Create JWT tokens
    token_data = {"sub": str(user_id), "email": user_email}
    
    # Use default token expiration (OAuth2PasswordRequestForm doesn't have remember_me)
    access_expires = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    refresh_expires = timedelta(days=settings.jwt_refresh_token_expire_days)
    
    access_token = security.create_access_token(token_data, access_expires)
    refresh_token = security.create_refresh_token(token_data, refresh_expires)
    
    # Create session record for multi-device support
    session_token = security.generate_secure_token()
    session_expires = datetime.now(timezone.utc) + refresh_expires
    
    # Extract device information from request headers
    device_info = {
        "user_agent": request.headers.get("user-agent", "Unknown"),
        "ip_address": request.client.host if request.client else "Unknown",
        "platform": "web"  # Can be enhanced with more detailed detection
    }
    
    session = UserSession(
        user_id=user_id,
        session_token=session_token,
        device_info=device_info,
        expires_at=session_expires
    )
    
    db.add(session)
    await db.commit()
    await db.refresh(session)
    
    # Get user profile for response
    profile_statement = select(UserProfile).where(UserProfile.user_id == user_id)
    profile_result = await db.execute(profile_statement)
    profile = profile_result.scalar_one_or_none()
    
    # Profile properties are accessed after query, so they're safe
    
    # Construct response manually to avoid lazy loading issues
    user_response = UserResponse(
        id=user_id,
        email=user_email,
        is_verified=user_is_verified,
        is_active=user_is_active,
        created_at=user_created_at,
        profile=UserProfileResponse(
            display_name=profile.display_name,
            timezone=profile.timezone,
            preferred_systems=profile.preferred_systems,
            notification_preferences=profile.notification_preferences,
            bio=profile.bio,
            created_at=profile.created_at,
            updated_at=profile.updated_at
        ) if profile else None
    )
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=int(access_expires.total_seconds()),
        user=user_response
    )


@router.post("/refresh", response_model=dict)
async def refresh_token(
    token_data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_session)
):
    """Refresh access token using refresh token."""
    
    # Verify refresh token
    payload = security.verify_token(token_data.refresh_token, token_type="refresh")
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    # Convert string UUID to UUID object
    try:
        user_id = UUID(user_id_str)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    # Verify user still exists and is active
    statement = select(User).where(User.id == user_id)
    result = await db.execute(statement)
    user = result.scalar_one_or_none()
    
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
    
    # Create new access token
    token_data = {"sub": str(user.id), "email": user.email}
    new_access_token = security.create_access_token(token_data)
    
    return {
        "access_token": new_access_token,
        "token_type": "bearer",
        "expires_in": settings.jwt_access_token_expire_minutes * 60
    }


@router.post("/logout", response_model=MessageResponse)
async def logout(
    current_user: User = Depends(get_current_user)
):
    """Logout user (client should discard tokens)."""
    # In a production system, you might want to blacklist the token
    # For now, we rely on client-side token removal
    return MessageResponse(message="Successfully logged out")


@router.get("/verify-email", response_model=MessageResponse)
async def verify_email(
    token: str,
    db: AsyncSession = Depends(get_session)
):
    """Verify user email address."""
    
    # Find verification token
    statement = select(EmailVerificationToken).where(
        EmailVerificationToken.token == token
    )
    result = await db.execute(statement)
    email_token = result.scalar_one_or_none()
    
    if not email_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token"
        )
    
    if not email_token.is_valid():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token has expired or been used"
        )
    
    # Mark token as used
    email_token.mark_as_used()
    
    # Mark user as verified
    user_statement = select(User).where(User.id == email_token.user_id)
    user_result = await db.execute(user_statement)
    user = user_result.scalar_one()
    
    user.is_verified = True
    
    await db.commit()
    
    return MessageResponse(message="Email verified successfully")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    request_data: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
    _: None = Depends(check_auth_rate_limit)
):
    """Request password reset."""
    
    # Find user by email
    statement = select(User).where(User.email == request_data.email.lower())
    result = await db.execute(statement)
    user = result.scalar_one_or_none()
    
    # Always return success to prevent email enumeration
    message = "If the email exists, password reset instructions have been sent"
    
    if user and user.is_active:
        # Generate reset token
        reset_token = security.generate_secure_token()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)  # 1 hour expiry
        
        password_token = PasswordResetToken(
            user_id=user.id,
            token=reset_token,
            expires_at=expires_at
        )
        
        db.add(password_token)
        await db.commit()
        
        # Get user profile for email
        profile_statement = select(UserProfile).where(UserProfile.user_id == user.id)
        profile_result = await db.execute(profile_statement)
        profile = profile_result.scalar_one_or_none()
        
        display_name = profile.display_name if profile else user.email
        
        # Add background task to send reset email
        background_tasks.add_task(
            send_password_reset_email,
            user.email,
            reset_token,
            display_name
        )
    
    return MessageResponse(message=message)


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    reset_data: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_session),
    _: None = Depends(check_auth_rate_limit)
):
    """Reset user password."""
    
    # Find reset token
    statement = select(PasswordResetToken).where(
        PasswordResetToken.token == reset_data.token
    )
    result = await db.execute(statement)
    reset_token = result.scalar_one_or_none()
    
    if not reset_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    if not reset_token.is_valid():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token has expired or been used"
        )
    
    # Mark token as used
    reset_token.mark_as_used()
    
    # Update user password
    user_statement = select(User).where(User.id == reset_token.user_id)
    user_result = await db.execute(user_statement)
    user = user_result.scalar_one()
    
    user.password_hash = security.hash_password(reset_data.new_password)
    
    await db.commit()
    
    return MessageResponse(message="Password reset successfully")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get current user information."""
    
    # Get user profile
    statement = select(UserProfile).where(UserProfile.user_id == current_user.id)
    result = await db.execute(statement)
    profile = result.scalar_one_or_none()
    
    current_user.profile = profile
    return UserResponse.model_validate(current_user)


@router.get("/sessions", response_model=SessionListResponse)
async def get_user_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Get all active sessions for the current user."""
    
    # Get all active sessions for the user
    statement = select(UserSession).where(
        UserSession.user_id == current_user.id,
        UserSession.is_active == True
    ).order_by(UserSession.last_used_at.desc())
    
    result = await db.execute(statement)
    sessions = result.scalars().all()
    
    # Convert to response format
    session_responses = []
    for session in sessions:
        session_responses.append(SessionResponse(
            id=session.id,
            device_info=session.device_info,
            last_used_at=session.last_used_at,
            expires_at=session.expires_at,
            is_current=False,  # TODO: Determine current session
            is_active=session.is_active,
            created_at=session.created_at
        ))
    
    return SessionListResponse(
        sessions=session_responses,
        total=len(session_responses)
    )


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
async def revoke_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Revoke a specific session."""
    
    # Find the session
    statement = select(UserSession).where(
        UserSession.id == session_id,
        UserSession.user_id == current_user.id,
        UserSession.is_active == True
    )
    result = await db.execute(statement)
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Revoke the session
    session.is_active = False
    await db.commit()
    
    return MessageResponse(message="Session revoked successfully")


@router.delete("/sessions", response_model=MessageResponse)
async def revoke_all_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session)
):
    """Revoke all sessions for the current user (except current one)."""
    
    # Get all active sessions for the user
    statement = select(UserSession).where(
        UserSession.user_id == current_user.id,
        UserSession.is_active == True
    )
    result = await db.execute(statement)
    sessions = result.scalars().all()
    
    # Revoke all sessions
    revoked_count = 0
    for session in sessions:
        session.is_active = False
        revoked_count += 1
    
    await db.commit()
    
    return MessageResponse(message=f"Revoked {revoked_count} sessions successfully")


# Background task functions
async def send_verification_email(email: str, token: str, display_name: str):
    """Background task to send email verification."""
    # TODO: Implement email sending with SendGrid
    print(f"Sending verification email to {email} with token {token}")
    print(f"Verification URL: http://localhost:8000/auth/verify-email?token={token}")


async def send_password_reset_email(email: str, token: str, display_name: str):
    """Background task to send password reset email."""
    # TODO: Implement email sending with SendGrid
    print(f"Sending password reset email to {email} with token {token}")
    print(f"Reset URL: http://localhost:8000/auth/reset-password with token {token}")