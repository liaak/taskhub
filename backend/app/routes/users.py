from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..dependencies import get_db, get_current_user
from ..models import User
from ..schemas import UserCreate, UserResponse, Token, UserWithProjects
from ..auth import hash_password, verify_password, create_access_token
from ..logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="", tags=["Authentication & Users"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user.

    - **name**: User's full name
    - **email**: User's email address (must be unique)
    - **password**: User's password (will be hashed)
    """
    logger.info(f"Registration attempt for email: {user_data.email}")

    try:
        #Check if user with this email already exists
        existing_user = db.query(User).filter(User.email == user_data.email).first()
        if existing_user:
            logger.warning(f"Registration failed: Email already exists - {user_data.email}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )

        #Create new user with hashed password
        hashed_pwd = hash_password(user_data.password)
        new_user = User(
            name=user_data.name,
            email=str(user_data.email),
            password_hash=hashed_pwd
        )

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        logger.info(f"User registered successfully: {new_user.id} - {new_user.email}")
        return new_user

    except HTTPException:
        #Re-raise HTTP exceptions (like email already exists)
        raise
    except IntegrityError as e:
        db.rollback()
        logger.error(f"Database integrity error during registration: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered or database constraint violated"
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Unexpected error during registration: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during registration"
        )


@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """
    Login with email and password to get an access token.

    - **username**: User's email address (OAuth2 calls it 'username')
    - **password**: User's password

    Returns a JWT access token that should be used for authenticated requests.
    """
    logger.info(f"Login attempt for email: {form_data.username}")

    try:
        #Find user by email (OAuth2PasswordRequestForm uses 'username' field for email)
        user = db.query(User).filter(User.email == form_data.username).first()

        #Verify user exists and password is correct
        if not user or not verify_password(form_data.password, str(user.password_hash) if user else ""):
            logger.warning(f"Login failed: Invalid credentials for {form_data.username}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        #Create access token with user_id in the payload
        access_token = create_access_token(data={"sub": user.id})

        logger.info(f"Login successful: User {user.id} - {user.email}")
        return Token(access_token=access_token, token_type="bearer")

    except HTTPException:
        #Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Unexpected error during login: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred during login"
        )


@router.get("/users/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    """
    Get the current authenticated user's information.

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"User info requested: User {current_user.id}")
    return current_user


@router.get("/users/me/projects", response_model=UserWithProjects)
def get_user_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get the current user's projects (both owned and joined).

    Returns:
    - **projects_owned**: Projects where the user is the owner
    - **projects_joined**: Projects where the user is a member

    Requires authentication (Bearer token in Authorization header).
    """
    logger.info(f"Projects list requested: User {current_user.id}")

    try:
        #Refresh the user object to ensure relationships are loaded
        db.refresh(current_user)

        logger.info(f"Returning {len(current_user.projects_owned)} owned and {len(current_user.projects_joined)} joined projects for user {current_user.id}")
        return current_user

    except Exception as e:
        logger.error(f"Error fetching user projects for user {current_user.id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while fetching projects"
        )
