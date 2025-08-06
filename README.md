# Scadrial Backend API

A comprehensive RPG campaign management backend built with FastAPI, providing multi-tenant architecture for tabletop RPG campaign organization and collaboration.

- ⚠️ **Development Phase Notice**: This project is in rapid prototype development phase focused on proving core functionality.
- ⚠️ **Temporary Hosted**: This project is a Snapshot and only temporary hosted on Github.

## Features

### Core Campaign Management
- **Characters**: NPCs, Player Characters, and Monsters with flexible attributes
- **Locations**: Hierarchical location system with parent-child relationships  
- **Sessions**: Campaign session planning and timeline management
- **Items**: RPG item inventory with rarity, value, and property tracking
- **Journals**: Chronological campaign event logging and note-taking
- **Information**: Campaign knowledge base with player visibility controls

### Advanced Functionality
- **Entity Relationships**: Cross-entity linking system with network analysis
- **Unified Search**: Full-text search across all entity types with relevance ranking
- **Multi-Tenant Architecture**: Complete workspace isolation with role-based access control
- **Player Portal Support**: Visibility controls for player-accessible information

## Architecture

### Technology Stack
- **Framework**: FastAPI with uvicorn
- **Database**: PostgreSQL with SQLAlchemy async
- **ORM**: SQLModel for type-safe database operations
- **Authentication**: JWT tokens with bcrypt password hashing
- **Validation**: Pydantic v2 for request/response validation
- **Testing**: pytest with asyncio support
- **Code Quality**: Ruff for linting, Pyright for type checking


## Quick Start

### Prerequisites
- Python 3.13+
- PostgreSQL 17+ (SQLite for development)
- Git

### Installation


1. **Install dependencies**
   ```bash
   uv sync
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your database settings
   ```

3. **Initialize database**
   ```bash
   alembic upgrade head
   ```

4. **Start development server**
   ```bash
   uvicorn app.main:app --reload
   ```

The API will be available at `http://localhost:8000` with interactive documentation at `http://localhost:8000/docs`.

## Development

### Running Tests
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test categories
pytest tests/api/          # API tests
pytest tests/integration/  # Integration tests
pytest tests/models/       # Model tests
```

### Code Quality
```bash
# Lint code
ruff check .

# Type checking
pyright

# Auto-format code
ruff format .
```

### Database Migrations
```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

### Interactive Documentation
Visit `http://localhost:8000/docs` for complete interactive API documentation with request/response examples.


### Project Status/Health

#### **Functional but Needs Work**
- **Other Entity APIs**: Location, Session, Journal, Item, Information routers need WorkspaceAccess dependency injection fixes
- **Authentication Patterns**: JWT token mocking needs standardization across tests
- **Integration Tests**: End-to-end workflows require systematic app setup

#### **Known Issues (Systematic Work Needed)**
- **Complex API Tests**: Dependency injection setup for multi-entity scenarios
- **Search Functionality**: Controller integration and test fixture complexity
- **Cross-Entity Relationships**: Complex test data setup requirements


##  Multi-Tenant Architecture

### Workspace Isolation
Every entity is scoped to a workspace, ensuring complete data isolation between different campaigns/organizations:

```python
# All entities include workspace_id
class Character(SQLModel, table=True):
    id: UUID
    workspace_id: UUID  # Ensures isolation
    name: str
    # ... other fields
```

### Role-Based Access Control
- **Owner**: Full workspace access and management
- **GM**: Campaign management and player data access  
- **Player**: Limited access to player-visible information

### Security Features
- JWT authentication with refresh tokens
- Bcrypt password hashing
- Request validation with Pydantic
- SQL injection prevention with SQLAlchemy
- CORS protection and rate limiting ready

## Entity Relationships

The system supports complex relationships between all entity types:

```python
# Link any entity to any other entity
relationship = EntityRelationship(
    from_entity_type="character",
    from_entity_id=character_id,
    to_entity_type="location", 
    to_entity_id=location_id,
    relationship_type="lives_in"
)
```

### Relationship Types
- `RELATED_TO`, `OWNS`, `LOCATED_IN`
- `KNOWS`, `ENEMY_OF`, `ALLY_OF`
- `MEMBER_OF`, `PARENT_OF`, `CHILD_OF`


## Deployment

### Production Configuration
```bash
# Environment variables
DATABASE_URL=postgresql://user:pass@host:5432/dbname
SECRET_KEY=your-secret-key
ENVIRONMENT=production

# Run with gunicorn
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker
```

### Docker Support
```dockerfile
FROM python:3.13-slim
COPY . /app
WORKDIR /app
RUN pip install -e .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Health Checks
- `GET /health` - Application health status
- `GET /health/db` - Database connectivity
- Structured logging with correlation IDs
- Metrics export ready (Prometheus compatible)

### Code Standards
- **Type Safety**: All functions must have proper type hints
- **Testing**: New features require comprehensive test coverage
- **Documentation**: Public APIs must include docstrings
- **Code Quality**: Must pass ruff linting and pyright type checking

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.


**Built with ❤️ for the tabletop RPG community**