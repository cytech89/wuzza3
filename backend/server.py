from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime, timedelta
from bson import ObjectId
import os
import logging
import jwt
import socketio
from passlib.context import CryptContext
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT Configuration
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Security
security = HTTPBearer()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Socket.IO setup
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=True,
    engineio_logger=True
)

# Create FastAPI app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Wrap with Socket.IO
socket_app = socketio.ASGIApp(sio, app)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== MODELS ====================

class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema, handler):
        return {"type": "string"}

class UserRole(str):
    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"

class User(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    email: EmailStr
    username: str
    password_hash: str
    profile_picture: Optional[str] = None
    bio: Optional[str] = None
    role: str = UserRole.USER
    is_online: bool = False
    last_seen: datetime = Field(default_factory=datetime.utcnow)
    blocked_users: List[str] = []
    friends: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    push_token: Optional[str] = None

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    profile_picture: Optional[str] = None
    bio: Optional[str] = None
    role: str
    is_online: bool
    last_seen: datetime
    created_at: datetime

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    username: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UpdateProfileRequest(BaseModel):
    username: Optional[str] = None
    bio: Optional[str] = None
    profile_picture: Optional[str] = None
    push_token: Optional[str] = None

class ChatroomType(str):
    REGIONAL = "regional"
    PROVINCE = "province"
    PRIVATE = "private"

class Chatroom(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    name: str
    type: str
    region: Optional[str] = None
    description: Optional[str] = None
    members: List[str] = []
    moderators: List[str] = []
    is_public: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    pinned_message_id: Optional[str] = None

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str}

class CreateChatroomRequest(BaseModel):
    name: str
    type: str = ChatroomType.PRIVATE
    region: Optional[str] = None
    description: Optional[str] = None
    members: List[str] = []
    is_public: bool = False

class Message(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    chatroom_id: Optional[str] = None
    sender_id: str
    receiver_id: Optional[str] = None
    content: str
    image: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    is_pinned: bool = False
    is_deleted: bool = False
    read_by: List[str] = []

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str}

class SendMessageRequest(BaseModel):
    chatroom_id: Optional[str] = None
    receiver_id: Optional[str] = None
    content: str
    image: Optional[str] = None

class Report(BaseModel):
    id: Optional[str] = Field(None, alias="_id")
    reporter_id: str
    reported_user_id: str
    chatroom_id: Optional[str] = None
    message_id: Optional[str] = None
    reason: str
    status: str = "pending"
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        json_encoders = {ObjectId: str}

class CreateReportRequest(BaseModel):
    reported_user_id: str
    chatroom_id: Optional[str] = None
    message_id: Optional[str] = None
    reason: str

# ==================== AUTH UTILITIES ====================

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    
    user["id"] = str(user["_id"])
    return user

def user_to_response(user: dict) -> UserResponse:
    return UserResponse(
        id=str(user["_id"]),
        email=user["email"],
        username=user["username"],
        profile_picture=user.get("profile_picture"),
        bio=user.get("bio"),
        role=user.get("role", "user"),
        is_online=user.get("is_online", False),
        last_seen=user.get("last_seen", datetime.utcnow()),
        created_at=user.get("created_at", datetime.utcnow())
    )

# ==================== SOCKET.IO EVENTS ====================

connected_users = {}  # {user_id: sid}

@sio.event
async def connect(sid, environ):
    logger.info(f"Client connected: {sid}")
    return True

@sio.event
async def disconnect(sid):
    logger.info(f"Client disconnected: {sid}")
    # Find and mark user as offline
    for user_id, socket_id in list(connected_users.items()):
        if socket_id == sid:
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"is_online": False, "last_seen": datetime.utcnow()}}
            )
            del connected_users[user_id]
            await sio.emit('user_offline', {'user_id': user_id})
            break

@sio.event
async def authenticate(sid, data):
    try:
        token = data.get('token')
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        
        if user_id:
            connected_users[user_id] = sid
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"is_online": True}}
            )
            await sio.emit('user_online', {'user_id': user_id})
            logger.info(f"User {user_id} authenticated on socket {sid}")
            return {'status': 'authenticated'}
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        return {'status': 'error', 'message': str(e)}

@sio.event
async def join_room(sid, data):
    chatroom_id = data.get('chatroom_id')
    await sio.enter_room(sid, chatroom_id)
    logger.info(f"Socket {sid} joined room {chatroom_id}")
    
    # Broadcast to room
    user_id = None
    for uid, socket_id in connected_users.items():
        if socket_id == sid:
            user_id = uid
            break
    
    if user_id:
        await sio.emit('user_joined', {
            'user_id': user_id,
            'chatroom_id': chatroom_id
        }, room=chatroom_id)

@sio.event
async def leave_room(sid, data):
    chatroom_id = data.get('chatroom_id')
    await sio.leave_room(sid, chatroom_id)
    logger.info(f"Socket {sid} left room {chatroom_id}")
    
    # Broadcast to room
    user_id = None
    for uid, socket_id in connected_users.items():
        if socket_id == sid:
            user_id = uid
            break
    
    if user_id:
        await sio.emit('user_left', {
            'user_id': user_id,
            'chatroom_id': chatroom_id
        }, room=chatroom_id)

@sio.event
async def send_message(sid, data):
    try:
        # Save message to DB
        message = {
            "chatroom_id": data.get('chatroom_id'),
            "sender_id": data.get('sender_id'),
            "receiver_id": data.get('receiver_id'),
            "content": data.get('content'),
            "image": data.get('image'),
            "timestamp": datetime.utcnow(),
            "is_pinned": False,
            "is_deleted": False,
            "read_by": []
        }
        result = await db.messages.insert_one(message)
        message['_id'] = result.inserted_id
        
        # Prepare response
        message_response = {
            "id": str(message['_id']),
            "chatroom_id": message.get('chatroom_id'),
            "sender_id": message['sender_id'],
            "receiver_id": message.get('receiver_id'),
            "content": message['content'],
            "image": message.get('image'),
            "timestamp": message['timestamp'].isoformat(),
            "is_pinned": message['is_pinned']
        }
        
        # Emit to room or specific user
        if message.get('chatroom_id'):
            await sio.emit('new_message', message_response, room=message['chatroom_id'])
        elif message.get('receiver_id'):
            # Send to receiver if online
            receiver_sid = connected_users.get(message['receiver_id'])
            if receiver_sid:
                await sio.emit('new_message', message_response, room=receiver_sid)
            # Also send back to sender
            await sio.emit('new_message', message_response, room=sid)
        
        logger.info(f"Message sent: {message_response['id']}")
        return {'status': 'sent', 'message': message_response}
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        return {'status': 'error', 'message': str(e)}

@sio.event
async def typing(sid, data):
    chatroom_id = data.get('chatroom_id')
    user_id = data.get('user_id')
    
    await sio.emit('user_typing', {
        'user_id': user_id,
        'chatroom_id': chatroom_id
    }, room=chatroom_id, skip_sid=sid)

# ==================== API ROUTES ====================

@api_router.get("/")
async def root():
    return {"message": "Uzzap 2.0 API", "version": "1.0"}

# ==================== AUTH ROUTES ====================

@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    # Check if user exists
    existing_user = await db.users.find_one({"$or": [
        {"email": request.email},
        {"username": request.username}
    ]})
    
    if existing_user:
        raise HTTPException(status_code=400, detail="Email or username already registered")
    
    # Create user
    user = {
        "email": request.email,
        "username": request.username,
        "password_hash": get_password_hash(request.password),
        "role": UserRole.USER,
        "is_online": False,
        "last_seen": datetime.utcnow(),
        "blocked_users": [],
        "friends": [],
        "created_at": datetime.utcnow()
    }
    
    result = await db.users.insert_one(user)
    user["_id"] = result.inserted_id
    
    # Create token
    access_token = create_access_token(data={"sub": str(result.inserted_id)})
    
    return {
        "user": user_to_response(user),
        "token": access_token
    }

@api_router.post("/auth/login")
async def login(request: LoginRequest):
    user = await db.users.find_one({"email": request.email})
    
    if not user or not verify_password(request.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Update online status
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"is_online": True}}
    )
    
    # Create token
    access_token = create_access_token(data={"sub": str(user["_id"])})
    
    return {
        "user": user_to_response(user),
        "token": access_token
    }

@api_router.get("/auth/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return user_to_response(current_user)

@api_router.put("/auth/profile")
async def update_profile(
    request: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user)
):
    update_data = {}
    if request.username:
        # Check if username is taken
        existing = await db.users.find_one({
            "username": request.username,
            "_id": {"$ne": ObjectId(current_user["id"])}
        })
        if existing:
            raise HTTPException(status_code=400, detail="Username already taken")
        update_data["username"] = request.username
    
    if request.bio is not None:
        update_data["bio"] = request.bio
    
    if request.profile_picture is not None:
        update_data["profile_picture"] = request.profile_picture
    
    if request.push_token is not None:
        update_data["push_token"] = request.push_token
    
    if update_data:
        await db.users.update_one(
            {"_id": ObjectId(current_user["id"])},
            {"$set": update_data}
        )
    
    updated_user = await db.users.find_one({"_id": ObjectId(current_user["id"])})
    return user_to_response(updated_user)

# ==================== CHATROOM ROUTES ====================

@api_router.get("/chatrooms")
async def get_chatrooms(current_user: dict = Depends(get_current_user)):
    # Get all public chatrooms
    chatrooms = await db.chatrooms.find({"is_public": True}).to_list(100)
    
    # Get private chatrooms user is a member of
    private_chatrooms = await db.chatrooms.find({
        "is_public": False,
        "members": current_user["id"]
    }).to_list(100)
    
    all_chatrooms = chatrooms + private_chatrooms
    
    result = []
    for room in all_chatrooms:
        result.append({
            "id": str(room["_id"]),
            "name": room["name"],
            "type": room["type"],
            "region": room.get("region"),
            "description": room.get("description"),
            "is_public": room["is_public"],
            "member_count": len(room.get("members", [])),
            "created_at": room["created_at"].isoformat()
        })
    
    return {"chatrooms": result}

@api_router.get("/chatrooms/{chatroom_id}")
async def get_chatroom(chatroom_id: str, current_user: dict = Depends(get_current_user)):
    chatroom = await db.chatrooms.find_one({"_id": ObjectId(chatroom_id)})
    
    if not chatroom:
        raise HTTPException(status_code=404, detail="Chatroom not found")
    
    # Check access
    if not chatroom["is_public"] and current_user["id"] not in chatroom.get("members", []):
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get recent messages
    messages = await db.messages.find({
        "chatroom_id": chatroom_id,
        "is_deleted": False
    }).sort("timestamp", -1).limit(50).to_list(50)
    
    messages.reverse()  # Oldest first
    
    message_list = []
    for msg in messages:
        message_list.append({
            "id": str(msg["_id"]),
            "sender_id": msg["sender_id"],
            "content": msg["content"],
            "image": msg.get("image"),
            "timestamp": msg["timestamp"].isoformat(),
            "is_pinned": msg.get("is_pinned", False)
        })
    
    return {
        "chatroom": {
            "id": str(chatroom["_id"]),
            "name": chatroom["name"],
            "type": chatroom["type"],
            "region": chatroom.get("region"),
            "description": chatroom.get("description"),
            "is_public": chatroom["is_public"],
            "members": chatroom.get("members", []),
            "moderators": chatroom.get("moderators", [])
        },
        "recent_messages": message_list
    }

@api_router.post("/chatrooms")
async def create_chatroom(
    request: CreateChatroomRequest,
    current_user: dict = Depends(get_current_user)
):
    chatroom = {
        "name": request.name,
        "type": request.type,
        "region": request.region,
        "description": request.description,
        "members": [current_user["id"]] + request.members,
        "moderators": [current_user["id"]],
        "is_public": request.is_public,
        "created_at": datetime.utcnow()
    }
    
    result = await db.chatrooms.insert_one(chatroom)
    chatroom["_id"] = result.inserted_id
    
    return {
        "id": str(chatroom["_id"]),
        "name": chatroom["name"],
        "type": chatroom["type"],
        "created_at": chatroom["created_at"].isoformat()
    }

@api_router.post("/chatrooms/{chatroom_id}/join")
async def join_chatroom(chatroom_id: str, current_user: dict = Depends(get_current_user)):
    chatroom = await db.chatrooms.find_one({"_id": ObjectId(chatroom_id)})
    
    if not chatroom:
        raise HTTPException(status_code=404, detail="Chatroom not found")
    
    if not chatroom["is_public"]:
        raise HTTPException(status_code=403, detail="Cannot join private chatroom")
    
    # Add user to members
    await db.chatrooms.update_one(
        {"_id": ObjectId(chatroom_id)},
        {"$addToSet": {"members": current_user["id"]}}
    )
    
    return {"success": True}

@api_router.post("/chatrooms/{chatroom_id}/leave")
async def leave_chatroom(chatroom_id: str, current_user: dict = Depends(get_current_user)):
    await db.chatrooms.update_one(
        {"_id": ObjectId(chatroom_id)},
        {"$pull": {"members": current_user["id"]}}
    )
    
    return {"success": True}

@api_router.get("/chatrooms/{chatroom_id}/messages")
async def get_messages(
    chatroom_id: str,
    skip: int = 0,
    limit: int = 50,
    current_user: dict = Depends(get_current_user)
):
    # Check access
    chatroom = await db.chatrooms.find_one({"_id": ObjectId(chatroom_id)})
    if not chatroom:
        raise HTTPException(status_code=404, detail="Chatroom not found")
    
    if not chatroom["is_public"] and current_user["id"] not in chatroom.get("members", []):
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Get messages with pagination
    messages = await db.messages.find({
        "chatroom_id": chatroom_id,
        "is_deleted": False
    }).sort("timestamp", -1).skip(skip).limit(limit).to_list(limit)
    
    messages.reverse()
    
    message_list = []
    for msg in messages:
        # Get sender info
        sender = await db.users.find_one({"_id": ObjectId(msg["sender_id"])})
        sender_info = {
            "id": msg["sender_id"],
            "username": sender["username"] if sender else "Unknown",
            "profile_picture": sender.get("profile_picture") if sender else None
        }
        
        message_list.append({
            "id": str(msg["_id"]),
            "sender_id": msg["sender_id"],
            "sender": sender_info,
            "content": msg["content"],
            "image": msg.get("image"),
            "timestamp": msg["timestamp"].isoformat(),
            "is_pinned": msg.get("is_pinned", False)
        })
    
    return {"messages": message_list}

# ==================== MESSAGE ROUTES ====================

@api_router.post("/messages")
async def send_message_http(
    request: SendMessageRequest,
    current_user: dict = Depends(get_current_user)
):
    message = {
        "chatroom_id": request.chatroom_id,
        "sender_id": current_user["id"],
        "receiver_id": request.receiver_id,
        "content": request.content,
        "image": request.image,
        "timestamp": datetime.utcnow(),
        "is_pinned": False,
        "is_deleted": False,
        "read_by": []
    }
    
    result = await db.messages.insert_one(message)
    message["_id"] = result.inserted_id
    
    # Emit via socket
    message_response = {
        "id": str(message['_id']),
        "chatroom_id": message.get('chatroom_id'),
        "sender_id": message['sender_id'],
        "receiver_id": message.get('receiver_id'),
        "content": message['content'],
        "image": message.get('image'),
        "timestamp": message['timestamp'].isoformat(),
        "is_pinned": message['is_pinned']
    }
    
    if message.get('chatroom_id'):
        await sio.emit('new_message', message_response, room=message['chatroom_id'])
    
    return message_response

@api_router.get("/messages/dm/{user_id}")
async def get_direct_messages(
    user_id: str,
    skip: int = 0,
    limit: int = 50,
    current_user: dict = Depends(get_current_user)
):
    # Get messages between current user and specified user
    messages = await db.messages.find({
        "$or": [
            {"sender_id": current_user["id"], "receiver_id": user_id},
            {"sender_id": user_id, "receiver_id": current_user["id"]}
        ],
        "is_deleted": False
    }).sort("timestamp", -1).skip(skip).limit(limit).to_list(limit)
    
    messages.reverse()
    
    message_list = []
    for msg in messages:
        sender = await db.users.find_one({"_id": ObjectId(msg["sender_id"])})
        sender_info = {
            "id": msg["sender_id"],
            "username": sender["username"] if sender else "Unknown",
            "profile_picture": sender.get("profile_picture") if sender else None
        }
        
        message_list.append({
            "id": str(msg["_id"]),
            "sender_id": msg["sender_id"],
            "sender": sender_info,
            "receiver_id": msg.get("receiver_id"),
            "content": msg["content"],
            "image": msg.get("image"),
            "timestamp": msg["timestamp"].isoformat()
        })
    
    return {"messages": message_list}

@api_router.delete("/messages/{message_id}")
async def delete_message(message_id: str, current_user: dict = Depends(get_current_user)):
    message = await db.messages.find_one({"_id": ObjectId(message_id)})
    
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    
    if message["sender_id"] != current_user["id"] and current_user["role"] not in ["moderator", "admin"]:
        raise HTTPException(status_code=403, detail="Not authorized to delete this message")
    
    await db.messages.update_one(
        {"_id": ObjectId(message_id)},
        {"$set": {"is_deleted": True}}
    )
    
    # Emit deletion event
    await sio.emit('message_deleted', {
        "message_id": message_id,
        "chatroom_id": message.get("chatroom_id")
    })
    
    return {"success": True}

# ==================== USER ROUTES ====================

@api_router.get("/users/search")
async def search_users(q: str, current_user: dict = Depends(get_current_user)):
    users = await db.users.find({
        "username": {"$regex": q, "$options": "i"}
    }).limit(20).to_list(20)
    
    result = []
    for user in users:
        result.append({
            "id": str(user["_id"]),
            "username": user["username"],
            "profile_picture": user.get("profile_picture"),
            "is_online": user.get("is_online", False)
        })
    
    return {"users": result}

@api_router.post("/users/{user_id}/block")
async def block_user(user_id: str, current_user: dict = Depends(get_current_user)):
    await db.users.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$addToSet": {"blocked_users": user_id}}
    )
    
    return {"success": True}

@api_router.post("/users/{user_id}/friend")
async def add_friend(user_id: str, current_user: dict = Depends(get_current_user)):
    # Add to friends list
    await db.users.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$addToSet": {"friends": user_id}}
    )
    
    # Add current user to their friends list
    await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$addToSet": {"friends": current_user["id"]}}
    )
    
    return {"success": True}

@api_router.get("/users/friends")
async def get_friends(current_user: dict = Depends(get_current_user)):
    user = await db.users.find_one({"_id": ObjectId(current_user["id"])})
    friend_ids = user.get("friends", [])
    
    friends = []
    for friend_id in friend_ids:
        friend = await db.users.find_one({"_id": ObjectId(friend_id)})
        if friend:
            friends.append({
                "id": str(friend["_id"]),
                "username": friend["username"],
                "profile_picture": friend.get("profile_picture"),
                "is_online": friend.get("is_online", False),
                "last_seen": friend.get("last_seen", datetime.utcnow()).isoformat()
            })
    
    return {"friends": friends}

# ==================== MODERATION ROUTES ====================

@api_router.post("/moderation/reports")
async def create_report(
    request: CreateReportRequest,
    current_user: dict = Depends(get_current_user)
):
    report = {
        "reporter_id": current_user["id"],
        "reported_user_id": request.reported_user_id,
        "chatroom_id": request.chatroom_id,
        "message_id": request.message_id,
        "reason": request.reason,
        "status": "pending",
        "created_at": datetime.utcnow()
    }
    
    result = await db.reports.insert_one(report)
    report["_id"] = result.inserted_id
    
    return {
        "id": str(report["_id"]),
        "status": "pending",
        "created_at": report["created_at"].isoformat()
    }

@api_router.get("/moderation/reports")
async def get_reports(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["moderator", "admin"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    reports = await db.reports.find({}).sort("created_at", -1).limit(100).to_list(100)
    
    result = []
    for report in reports:
        # Get reporter and reported user info
        reporter = await db.users.find_one({"_id": ObjectId(report["reporter_id"])})
        reported_user = await db.users.find_one({"_id": ObjectId(report["reported_user_id"])})
        
        result.append({
            "id": str(report["_id"]),
            "reporter": reporter["username"] if reporter else "Unknown",
            "reported_user": reported_user["username"] if reported_user else "Unknown",
            "reason": report["reason"],
            "status": report["status"],
            "created_at": report["created_at"].isoformat()
        })
    
    return {"reports": result}

# ==================== SEED DATA ====================

@api_router.post("/seed/chatrooms")
async def seed_chatrooms():
    """Seed initial regional and province chatrooms"""
    
    # Check if already seeded
    count = await db.chatrooms.count_documents({})
    if count > 0:
        return {"message": "Chatrooms already seeded"}
    
    chatrooms = [
        # Regional Chatrooms
        {"name": "Luzon", "type": "regional", "region": "Luzon", "description": "General chat for all Luzon residents", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Visayas", "type": "regional", "region": "Visayas", "description": "General chat for all Visayas residents", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Mindanao", "type": "regional", "region": "Mindanao", "description": "General chat for all Mindanao residents", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        
        # Luzon Provinces
        {"name": "Metro Manila", "type": "province", "region": "Luzon", "description": "Chat for Metro Manila", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Cavite", "type": "province", "region": "Luzon", "description": "Chat for Cavite", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Laguna", "type": "province", "region": "Luzon", "description": "Chat for Laguna", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Bulacan", "type": "province", "region": "Luzon", "description": "Chat for Bulacan", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Pampanga", "type": "province", "region": "Luzon", "description": "Chat for Pampanga", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        
        # Visayas Provinces
        {"name": "Cebu", "type": "province", "region": "Visayas", "description": "Chat for Cebu", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Bohol", "type": "province", "region": "Visayas", "description": "Chat for Bohol", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Iloilo", "type": "province", "region": "Visayas", "description": "Chat for Iloilo", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Leyte", "type": "province", "region": "Visayas", "description": "Chat for Leyte", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        
        # Mindanao Provinces
        {"name": "Davao", "type": "province", "region": "Mindanao", "description": "Chat for Davao", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Cagayan de Oro", "type": "province", "region": "Mindanao", "description": "Chat for Cagayan de Oro", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "Zamboanga", "type": "province", "region": "Mindanao", "description": "Chat for Zamboanga", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
        {"name": "General Santos", "type": "province", "region": "Mindanao", "description": "Chat for General Santos", "is_public": True, "members": [], "moderators": [], "created_at": datetime.utcnow()},
    ]
    
    await db.chatrooms.insert_many(chatrooms)
    
    return {"message": f"Successfully seeded {len(chatrooms)} chatrooms"}

# Include router
app.include_router(api_router)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(socket_app, host="0.0.0.0", port=8001)