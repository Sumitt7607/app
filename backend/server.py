from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, status, Form
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse, FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorGridFSBucket
from passlib.context import CryptContext
import jwt
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup
import cssutils
import re
import json
import base64
from io import BytesIO
import zipfile
from emergentintegrations.llm.chat import LlmChat, UserMessage
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]
fs = AsyncIOMotorGridFSBucket(db)

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()
JWT_SECRET = os.environ['JWT_SECRET']
JWT_ALGORITHM = os.environ['JWT_ALGORITHM']
EMERGENT_LLM_KEY = os.environ['EMERGENT_LLM_KEY']

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Models
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    name: str
    created_at: str

class Project(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    user_id: str
    name: str
    original_url: Optional[str] = None
    html_content: str
    css_content: str
    assets: List[Dict[str, Any]] = []
    created_at: str
    updated_at: str

class ProjectCreate(BaseModel):
    name: str
    original_url: Optional[str] = None
    html_content: str = ""
    css_content: str = ""

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    html_content: Optional[str] = None
    css_content: Optional[str] = None
    assets: Optional[List[Dict[str, Any]]] = None

class CloneRequest(BaseModel):
    url: str

class AIEditRequest(BaseModel):
    prompt: str
    html_content: str
    section_id: Optional[str] = None

# Helper functions
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=30)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return User(**user)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def clone_website_html(url: str) -> tuple[str, str, list]:
    """Clone website HTML and CSS"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract CSS
        css_content = ""
        for style in soup.find_all('style'):
            css_content += style.string or ""
            style.decompose()
        
        # Extract linked CSS
        for link in soup.find_all('link', rel='stylesheet'):
            href = link.get('href')
            if href:
                try:
                    if href.startswith('//'):
                        href = 'https:' + href
                    elif href.startswith('/'):
                        from urllib.parse import urljoin
                        href = urljoin(url, href)
                    elif not href.startswith('http'):
                        from urllib.parse import urljoin
                        href = urljoin(url, href)
                    
                    css_response = requests.get(href, headers=headers, timeout=5)
                    css_content += "\n" + css_response.text
                except:
                    pass
            link.decompose()
        
        # Remove scripts
        for script in soup.find_all('script'):
            script.decompose()
        
        # Extract images
        images = []
        for img in soup.find_all('img'):
            src = img.get('src')
            if src:
                images.append({'type': 'image', 'src': src, 'alt': img.get('alt', '')})
        
        html_content = str(soup)
        
        return html_content, css_content, images
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to clone website: {str(e)}")

async def ai_edit_content(prompt: str, html_content: str, section_id: Optional[str] = None) -> str:
    """Use AI to edit HTML content"""
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=str(uuid.uuid4()),
            system_message="You are an expert web content editor. Your task is to modify HTML content based on user requests while preserving the structure, layout, and styling. Only modify text content, not HTML structure or CSS classes. Return only the modified HTML, no explanations."
        ).with_model("openai", "gpt-5.1")
        
        if section_id:
            user_prompt = f"""Edit the section with id='{section_id}' in this HTML based on this request: {prompt}

HTML:
{html_content}

Return the complete modified HTML with only the text content changed in that section."""
        else:
            user_prompt = f"""Edit the text content across this entire HTML page based on this request: {prompt}

HTML:
{html_content}

Return the complete modified HTML with only the text content changed, preserving all structure and styling."""
        
        message = UserMessage(text=user_prompt)
        response = await chat.send_message(message)
        
        # Extract HTML from response
        modified_html = response.strip()
        # Remove markdown code blocks if present
        if modified_html.startswith('```'):
            modified_html = re.sub(r'^```(?:html)?\n|\n```$', '', modified_html, flags=re.MULTILINE)
        
        return modified_html
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI editing failed: {str(e)}")

# Auth Routes
@api_router.post("/auth/register")
async def register(user_data: UserRegister):
    # Check if user exists
    existing = await db.users.find_one({"email": user_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user = {
        "id": str(uuid.uuid4()),
        "email": user_data.email,
        "name": user_data.name,
        "password_hash": pwd_context.hash(user_data.password),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user)
    token = create_access_token({"sub": user["id"]})
    
    return {
        "token": token,
        "user": User(
            id=user["id"],
            email=user["email"],
            name=user["name"],
            created_at=user["created_at"]
        )
    }

@api_router.post("/auth/login")
async def login(credentials: UserLogin):
    user = await db.users.find_one({"email": credentials.email})
    if not user or not pwd_context.verify(credentials.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_access_token({"sub": user["id"]})
    
    return {
        "token": token,
        "user": User(
            id=user["id"],
            email=user["email"],
            name=user["name"],
            created_at=user["created_at"]
        )
    }

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# Project Routes
@api_router.post("/projects", response_model=Project)
async def create_project(project_data: ProjectCreate, current_user: User = Depends(get_current_user)):
    project = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "name": project_data.name,
        "original_url": project_data.original_url,
        "html_content": project_data.html_content,
        "css_content": project_data.css_content,
        "assets": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.projects.insert_one(project)
    return Project(**{k: v for k, v in project.items() if k != "_id"})

@api_router.get("/projects", response_model=List[Project])
async def get_projects(current_user: User = Depends(get_current_user)):
    projects = await db.projects.find({"user_id": current_user.id}, {"_id": 0}).to_list(1000)
    return [Project(**p) for p in projects]

@api_router.get("/projects/{project_id}", response_model=Project)
async def get_project(project_id: str, current_user: User = Depends(get_current_user)):
    project = await db.projects.find_one({"id": project_id, "user_id": current_user.id}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return Project(**project)

@api_router.put("/projects/{project_id}", response_model=Project)
async def update_project(project_id: str, update_data: ProjectUpdate, current_user: User = Depends(get_current_user)):
    project = await db.projects.find_one({"id": project_id, "user_id": current_user.id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    update_dict["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    await db.projects.update_one({"id": project_id}, {"$set": update_dict})
    
    updated_project = await db.projects.find_one({"id": project_id}, {"_id": 0})
    return Project(**updated_project)

@api_router.delete("/projects/{project_id}")
async def delete_project(project_id: str, current_user: User = Depends(get_current_user)):
    result = await db.projects.delete_one({"id": project_id, "user_id": current_user.id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"message": "Project deleted"}

@api_router.post("/projects/{project_id}/duplicate", response_model=Project)
async def duplicate_project(project_id: str, current_user: User = Depends(get_current_user)):
    original = await db.projects.find_one({"id": project_id, "user_id": current_user.id}, {"_id": 0})
    if not original:
        raise HTTPException(status_code=404, detail="Project not found")
    
    duplicate = {
        **original,
        "id": str(uuid.uuid4()),
        "name": f"{original['name']} (Copy)",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.projects.insert_one(duplicate)
    return Project(**{k: v for k, v in duplicate.items() if k != "_id"})

# Cloning Routes
@api_router.post("/clone")
async def clone_website(clone_req: CloneRequest, current_user: User = Depends(get_current_user)):
    html_content, css_content, images = clone_website_html(clone_req.url)
    
    project = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "name": f"Cloned from {clone_req.url}",
        "original_url": clone_req.url,
        "html_content": html_content,
        "css_content": css_content,
        "assets": images,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.projects.insert_one(project)
    return Project(**{k: v for k, v in project.items() if k != "_id"})

@api_router.post("/clone/upload")
async def clone_upload(
    html_file: UploadFile = File(...),
    css_file: Optional[UploadFile] = File(None),
    current_user: User = Depends(get_current_user)
):
    html_content = (await html_file.read()).decode('utf-8')
    css_content = ""
    if css_file:
        css_content = (await css_file.read()).decode('utf-8')
    
    project = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "name": f"Uploaded: {html_file.filename}",
        "original_url": None,
        "html_content": html_content,
        "css_content": css_content,
        "assets": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.projects.insert_one(project)
    return Project(**{k: v for k, v in project.items() if k != "_id"})

# AI Editing Routes
@api_router.post("/ai/edit")
async def ai_edit(edit_req: AIEditRequest, current_user: User = Depends(get_current_user)):
    modified_html = await ai_edit_content(edit_req.prompt, edit_req.html_content, edit_req.section_id)
    return {"html_content": modified_html}

# Asset Upload Routes
@api_router.post("/assets/upload")
async def upload_asset(file: UploadFile = File(...), current_user: User = Depends(get_current_user)):
    file_id = str(uuid.uuid4())
    contents = await file.read()
    
    await fs.upload_from_stream(
        file_id,
        contents,
        metadata={"filename": file.filename, "content_type": file.content_type, "user_id": current_user.id}
    )
    
    return {"asset_id": file_id, "url": f"/api/assets/{file_id}"}

@api_router.get("/assets/{asset_id}")
async def get_asset(asset_id: str):
    try:
        grid_out = await fs.open_download_stream_by_name(asset_id)
        contents = await grid_out.read()
        metadata = grid_out.metadata or {}
        
        return StreamingResponse(
            BytesIO(contents),
            media_type=metadata.get("content_type", "application/octet-stream")
        )
    except:
        raise HTTPException(status_code=404, detail="Asset not found")

# Export Routes
@api_router.post("/export/zip/{project_id}")
async def export_zip(project_id: str, current_user: User = Depends(get_current_user)):
    project = await db.projects.find_one({"id": project_id, "user_id": current_user.id}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Create zip in memory
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr('index.html', project['html_content'])
        zip_file.writestr('styles.css', project['css_content'])
        zip_file.writestr('README.md', f"# {project['name']}\n\nExported from PixelTwin Studio")
    
    zip_buffer.seek(0)
    
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={project['name'].replace(' ', '_')}.zip"}
    )

@api_router.get("/export/html/{project_id}")
async def export_html(project_id: str, current_user: User = Depends(get_current_user)):
    project = await db.projects.find_one({"id": project_id, "user_id": current_user.id}, {"_id": 0})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    full_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{project['name']}</title>
    <style>
{project['css_content']}
    </style>
</head>
<body>
{project['html_content']}
</body>
</html>"""
    
    return {"html": full_html}

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()