import hashlib, hmac, os, secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, EmailStr, Field
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

client = MongoClient(os.getenv("MONGO_URL", "mongodb://localhost:27017"), connect=False)
db = client[os.getenv("MONGO_DB", "moviedb")]
JWT_SECRET = os.getenv("JWT_SECRET", "local-development-secret-change-me")
SEATS = [f"{r}{n}" for r in "ABCDE" for n in range(1, 9)]


def seed():
    db.users.create_index("email", unique=True)
    movies = [("The Last Deployment", "English", "Thriller", 130, 250),
              ("Bengaluru Nights", "Kannada", "Drama", 145, 200),
              ("Container Kings", "Hindi", "Comedy", 120, 220)]
    for i, (title, lang, genre, mins, price) in enumerate(movies, 1):
        # Fixed ids + upserts, so two replicas starting together don't duplicate data
        db.movies.update_one({"_id": f"m{i}"}, {"$setOnInsert": {
            "title": title, "language": lang, "genre": genre, "duration": mins}}, upsert=True)
        for j, t in enumerate(["10:30 AM", "2:15 PM", "7:00 PM"], 1):
            db.shows.update_one({"_id": f"m{i}s{j}"}, {"$setOnInsert": {
                "movieId": f"m{i}", "theatre": f"Screen {i}", "showTime": t,
                "price": price, "booked": []}}, upsert=True)


@asynccontextmanager
async def lifespan(app):
    seed()
    yield


app = FastAPI(title="Movie Ticket Booking", lifespan=lifespan)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class Signup(Login):
    name: str = Field(min_length=1, max_length=80)


class BookingIn(BaseModel):
    showId: str
    seats: list[str] = Field(min_length=1, max_length=10)


def hash_pw(pw, salt):
    return hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def token_for(user):
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    token = jwt.encode({"sub": str(user["_id"]), "exp": exp}, JWT_SECRET, algorithm="HS256")
    return {"token": token, "name": user["name"]}


def current_user(authorization: str = Header(default="")):
    try:
        return jwt.decode(authorization.removeprefix("Bearer "), JWT_SECRET, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "Please log in again")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/signup", status_code=201)
def signup(body: Signup):
    salt = secrets.token_bytes(16)
    user = {"name": body.name, "email": body.email.lower(), "salt": salt.hex(),
            "password": hash_pw(body.password, salt)}
    try:
        user["_id"] = db.users.insert_one(user).inserted_id
    except DuplicateKeyError:
        raise HTTPException(409, "Email is already registered")
    return token_for(user)


@app.post("/api/login")
def login(body: Login):
    user = db.users.find_one({"email": body.email.lower()})
    if not user or not hmac.compare_digest(user["password"], hash_pw(body.password, bytes.fromhex(user["salt"]))):
        raise HTTPException(401, "Wrong email or password")
    return token_for(user)


@app.get("/api/movies")
def movies():
    return [{**m, "id": m.pop("_id")} for m in db.movies.find().sort("_id")]


@app.get("/api/movies/{movie_id}/shows")
def shows(movie_id: str):
    return [{**s, "id": s.pop("_id")} for s in db.shows.find({"movieId": movie_id}).sort("_id")]


@app.get("/api/shows/{show_id}")
def show(show_id: str):
    s = db.shows.find_one({"_id": show_id})
    if not s:
        raise HTTPException(404, "Show not found")
    return {**s, "id": s.pop("_id"), "seats": SEATS}


@app.post("/api/bookings", status_code=201)
def book(body: BookingIn, user_id: str = Depends(current_user)):
    seats = body.seats
    if len(set(seats)) != len(seats) or not set(seats) <= set(SEATS):
        raise HTTPException(400, "Invalid seat selection")
    # Atomic: matches only if NONE of the requested seats is already booked
    s = db.shows.find_one_and_update(
        {"_id": body.showId, "booked": {"$nin": seats}},
        {"$push": {"booked": {"$each": seats}}})
    if not s:
        raise HTTPException(409, "Show not found or a seat was just booked by someone else")
    booking = {"userId": user_id, "showId": body.showId, "seats": seats,
               "amount": s["price"] * len(seats), "status": "confirmed"}
    try:
        db.bookings.insert_one(booking)
    except Exception:
        db.shows.update_one({"_id": body.showId}, {"$pullAll": {"booked": seats}})
        raise
    return {**booking, "_id": str(booking["_id"])}


@app.get("/api/bookings")
def my_bookings(user_id: str = Depends(current_user)):
    return [{**b, "_id": str(b["_id"])} for b in db.bookings.find({"userId": user_id}).sort("_id", -1)]


@app.delete("/api/bookings/{booking_id}")
def cancel(booking_id: str, user_id: str = Depends(current_user)):
    if not ObjectId.is_valid(booking_id):
        raise HTTPException(404, "Booking not found")
    b = db.bookings.find_one_and_update(
        {"_id": ObjectId(booking_id), "userId": user_id, "status": "confirmed"},
        {"$set": {"status": "cancelled"}})
    if not b:
        raise HTTPException(404, "Booking not found")
    db.shows.update_one({"_id": b["showId"]}, {"$pullAll": {"booked": b["seats"]}})
    return {"status": "cancelled"}
