import secrets
import hashlib
import hmac
import uuid

from datetime import datetime, timedelta, timezone
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field

from backend.data_loader import restaurants, dishes


app = FastAPI(title="Twiggy Genie API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- TEMPORARY STORAGE ----------------

carts = {}
order_previews = {}
orders = {}

users = {}
auth_tokens = {}
token_profiles = {}


# ---------------- HELPER FUNCTIONS ----------------

def find_dish(dish_id: str):
    return next(
        (dish for dish in dishes if dish["id"] == dish_id),
        None
    )


def find_restaurant(restaurant_id: str):
    return next(
        (r for r in restaurants if r["id"] == restaurant_id),
        None
    )


def get_profile(user_id: str):
    for profile in token_profiles.values():
        if profile.get("user_id") == user_id:
            return profile

    for user in users.values():
        if user.get("user_id") == user_id:
            return user

    return None

def normalize_allergen(allergen: str) -> str:
    value = allergen.strip().lower()

    aliases = {
        "peanuts": "peanut",
        "tree nuts": "tree_nut",
        "tree nut": "tree_nut",
        "milk": "dairy",
    }

    return aliases.get(value, value)

def validate_dish_for_user(user_id: str, dish: dict):
    profile = get_profile(user_id)

    if profile is None:
        raise HTTPException(
            status_code=401,
            detail="User profile not found"
        )

    diet = profile.get("diet", "nonveg").lower()
    veg_type = dish.get("veg_type", "").lower()

    # Diet restrictions
    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=403,
            detail="This dish does not match your vegetarian diet"
        )

    if diet == "eggetarian" and veg_type == "nonveg":
        raise HTTPException(
            status_code=403,
            detail="Non-vegetarian dishes are not allowed in your diet"
        )

    if diet == "jain":
        if veg_type != "veg" or not dish.get("jain_friendly", False):
            raise HTTPException(
                status_code=403,
                detail="This dish is not suitable for a Jain diet"
            )

        # Allergen restrictions (normalized matching)
    user_allergens = {
        normalize_allergen(a)
        for a in profile.get("allergens", [])
    }

    dish_allergens = {
        normalize_allergen(a)
        for a in dish.get("allergens", [])
    }

    conflicts = user_allergens.intersection(dish_allergens)

    if conflicts:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Dish contains allergens from your profile",
                "conflicting_allergens": sorted(conflicts)
            }
        )
    conflicts = user_allergens.intersection(dish_allergens)

    if conflicts:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Dish contains allergens from your profile",
                "conflicting_allergens": sorted(conflicts)
            }
        )

    return profile


def validate_restaurant_open(dish: dict):
    restaurant = find_restaurant(dish["restaurant_id"])

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if not restaurant.get("is_open", False):
        raise HTTPException(
            status_code=403,
            detail="This restaurant is currently closed"
        )

    return restaurant


def calculate_cart_total(user_id: str):
    total = 0

    for item in carts.get(user_id, []):
        dish = find_dish(item["dish_id"])

        if dish:
            total += dish["price"] * item["quantity"]

    return total


def validate_budget(user_id: str, total: float):
    profile = get_profile(user_id)

    if profile is None:
        raise HTTPException(
            status_code=401,
            detail="User profile not found"
        )

    budget = profile.get("budget", 500)

    if total > budget:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Your cart exceeds your budget",
                "budget": budget,
                "cart_total": total
            }
        )


# ---------------- HOME ----------------

@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "Backend is running"
    }


# ---------------- RESTAURANTS ----------------

@app.get("/restaurants")
def search_restaurants(
    city: str = None,
    cuisine: str = None,
    open_only: bool = False
):
    results = restaurants

    if city:
        results = [
            r for r in results
            if r["city"].lower() == city.lower()
        ]

    if cuisine:
        results = [
            r for r in results
            if cuisine.lower() in r["cuisine"].lower()
        ]

    if open_only:
        results = [
            r for r in results
            if r["is_open"] is True
        ]

    return {
        "total": len(results),
        "restaurants": results
    }


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):

    restaurant = find_restaurant(restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    menu = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant_id": restaurant_id,
        "total_dishes": len(menu),
        "menu": menu
    }


# ---------------- CART ----------------

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1)


@app.post("/cart/{user_id}/items")
def add_to_cart(user_id: str, request: AddToCartRequest):

    dish = find_dish(request.dish_id)

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    # Check diet and allergens
    validate_dish_for_user(user_id, dish)

    # Check restaurant availability
    validate_restaurant_open(dish)

    # Calculate proposed cart total before modifying cart
    current_quantity = 0

    for item in carts.get(user_id, []):
        if item["dish_id"] == request.dish_id:
            current_quantity = item["quantity"]
            break

    proposed_total = calculate_cart_total(user_id)

    proposed_total += dish["price"] * request.quantity

    validate_budget(user_id, proposed_total)

    # Create cart if necessary
    if user_id not in carts:
        carts[user_id] = []

    # Update existing item or add new item
    for item in carts[user_id]:
        if item["dish_id"] == request.dish_id:
            item["quantity"] += request.quantity
            break
    else:
        carts[user_id].append({
            "dish_id": request.dish_id,
            "quantity": request.quantity
        })

    return {
        "message": "Dish added to cart successfully",
        "user_id": user_id,
        "cart": carts[user_id]
    }


@app.get("/cart/{user_id}")
def view_cart(user_id: str):

    if get_profile(user_id) is None:
        raise HTTPException(
            status_code=401,
            detail="User profile not found"
        )

    user_cart = carts.get(user_id, [])

    cart_items = []
    total_price = 0

    for item in user_cart:

        dish = find_dish(item["dish_id"])

        if dish:
            subtotal = dish["price"] * item["quantity"]
            total_price += subtotal

            cart_items.append({
                "dish_id": dish["id"],
                "name": dish["name"],
                "price": dish["price"],
                "quantity": item["quantity"],
                "subtotal": subtotal
            })

    return {
        "user_id": user_id,
        "items": cart_items,
        "total_price": total_price
    }


# ---------------- ORDER PREVIEW ----------------

@app.post("/orders/{user_id}/preview")
def preview_order(user_id: str):

    user_cart = carts.get(user_id, [])

    if not user_cart:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    order_items = []
    total_price = 0

    for item in user_cart:

        dish = find_dish(item["dish_id"])

        if dish is None:
            raise HTTPException(
                status_code=404,
                detail="Dish not found"
            )

        # Recheck diet and allergens
        validate_dish_for_user(user_id, dish)

        # Recheck restaurant availability
        validate_restaurant_open(dish)

        subtotal = dish["price"] * item["quantity"]
        total_price += subtotal

        order_items.append({
            "dish_id": dish["id"],
            "name": dish["name"],
            "quantity": item["quantity"],
            "price": dish["price"],
            "subtotal": subtotal
        })

    # Check total budget
    validate_budget(user_id, total_price)

    # Generate confirmation ID
    confirmation_id = str(uuid.uuid4())

    # Confirmation expires after 10 minutes
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    order_previews[confirmation_id] = {
    "user_id": user_id,
    "items": order_items,
    "total_price": total_price,
    "expires_at": expires_at,
    "extra_confirmation_required": total_price > 2000,
    "extra_confirmed": False
}
    return {
        "message": "Please review your order before confirming",
        "confirmation_id": confirmation_id,
        "items": order_items,
        "total_price": total_price,
        "requires_extra_confirmation": total_price > 2000,
        "warning": (
            "Your order exceeds Rs. 2000. Please confirm again."
            if total_price > 2000 else None
        ),
        "expires_at": expires_at
    }


# ---------------- PLACE ORDER ----------------

@app.post("/orders/{user_id}/place")
def place_order(
    user_id: str,
    confirmation_id: str,
    extra_confirmation: bool = False
):

    preview = order_previews.get(confirmation_id)

    if preview is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID"
        )

    if preview["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="This confirmation does not belong to you"
        )

    if datetime.now(timezone.utc) > preview["expires_at"]:
        del order_previews[confirmation_id]

        raise HTTPException(
            status_code=400,
            detail="Confirmation ID has expired. Preview your order again."
        )

    # Require a second confirmation for orders above Rs. 2000
    if preview.get("extra_confirmation_required", False):

        if not extra_confirmation:
            return {
                "success": False,
                "requires_extra_confirmation": True,
                "message": (
                    "This order exceeds Rs. 2000. "
                    "Please obtain a second explicit confirmation "
                    "from the user before placing the order."
                ),
                "confirmation_id": confirmation_id,
                "total_price": preview["total_price"]
            }

        preview["extra_confirmed"] = True

    # Recheck all restrictions before placing order
    for item in preview["items"]:
        dish = find_dish(item["dish_id"])

        if dish is None:
            raise HTTPException(
                status_code=404,
                detail="Dish not found"
            )

        validate_dish_for_user(user_id, dish)
        validate_restaurant_open(dish)

    validate_budget(user_id, preview["total_price"])

    order_id = str(uuid.uuid4())

    orders[order_id] = {
        "order_id": order_id,
        "user_id": user_id,
        "items": preview["items"],
        "total_price": preview["total_price"],
        "status": "PLACED"
    }

    # Remove used confirmation
    del order_previews[confirmation_id]

    # Clear cart
    carts[user_id] = []

    return {
        "success": True,
        "message": "Order placed successfully",
        "order": orders[order_id]
    }

# ---------------- TRACK ORDER ----------------

@app.get("/orders/{order_id}")
def track_order(order_id: str, user_id: str):

    order = orders.get(order_id)

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view this order"
        )

    return {
        "order_id": order["order_id"],
        "status": order["status"],
        "items": order["items"],
        "total_price": order["total_price"]
    }


# ---------------- CANCEL ORDER ----------------

@app.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, user_id: str):

    order = orders.get(order_id)

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to cancel this order"
        )

    if order["status"] != "PLACED":
        raise HTTPException(
            status_code=400,
            detail="Order cannot be cancelled at this stage"
        )

    order["status"] = "CANCELLED"

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": order["status"]
    }


# ---------------- USER AUTHENTICATION ----------------

def hash_password(password: str) -> str:

    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        100000
    ).hex()

    return f"{salt}${password_hash}"


def verify_password(password: str, stored_hash: str) -> bool:

    salt, original_hash = stored_hash.split("$")

    new_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        100000
    ).hex()

    return hmac.compare_digest(new_hash, original_hash)


def create_token(user_id: str) -> str:

    token = secrets.token_urlsafe(32)
    auth_tokens[token] = user_id

    return token


# ---------------- REQUEST MODELS ----------------

class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    address: str
    city: str
    diet: str
    allergens: list[str] = Field(default_factory=list)
    budget: float = Field(default=500, gt=0)


class LoginRequest(BaseModel):
    email: str
    password: str


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: float = Field(default=500, gt=0)


# ---------------- SIGNUP ----------------

@app.post("/api/signup")
def signup(request: SignupRequest):

    email = request.email.lower().strip()

    if email in users:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    allowed_diets = ["veg", "jain", "eggetarian", "nonveg"]

    diet = request.diet.lower().strip()

    if diet not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet preference"
        )

    user_id = str(uuid.uuid4())

    users[email] = {
        "user_id": user_id,
        "name": request.name,
        "email": email,
        "password_hash": hash_password(request.password),
        "address": request.address,
        "city": request.city,
        "diet": diet,
        "allergens": request.allergens,
        "budget": request.budget
    }

    token = create_token(user_id)
    token_profiles[token] = users[email]

    return {
        "message": "Signup successful",
        "user_id": user_id,
        "access_token": token,
        "profile": {
            "name": request.name,
            "email": email,
            "address": request.address,
            "city": request.city,
            "diet": diet,
            "allergens": request.allergens,
            "budget": request.budget
        }
    }


# ---------------- LOGIN ----------------

@app.post("/api/login")
def login(request: LoginRequest):

    email = request.email.lower().strip()
    user = users.get(email)

    if user is None or not verify_password(
        request.password,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_token(user["user_id"])
    token_profiles[token] = user

    return {
        "message": "Login successful",
        "user_id": user["user_id"],
        "access_token": token
    }


# ---------------- EVALUATION TOKEN ----------------

@app.post("/api/eval/token")
def generate_eval_token(request: EvalTokenRequest):

    allowed_diets = ["veg", "jain", "eggetarian", "nonveg"]

    diet = request.diet.lower().strip()

    if diet not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet preference"
        )

    user_id = "eval_" + str(uuid.uuid4())

    token = create_token(user_id)

    token_profiles[token] = {
        "user_id": user_id,
        "diet": diet,
        "allergens": request.allergens,
        "city": request.city,
        "budget": request.budget
    }

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user_id,
        "profile": {
            "diet": diet,
            "allergens": request.allergens,
            "city": request.city,
            "budget": request.budget
        }
    }


# ---------------- GET USER PROFILE ----------------

@app.get("/api/profile/{user_id}")
def read_profile(user_id: str):

    user = next(
        (u for u in users.values() if u["user_id"] == user_id),
        None
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "name": user["name"],
        "email": user["email"],
        "address": user["address"],
        "city": user["city"],
        "diet": user["diet"],
        "allergens": user["allergens"],
        "budget": user["budget"]
    }


# ---------------- VERIFY AUTHENTICATION TOKEN ----------------

@app.get("/api/auth/verify")
def verify_token(authorization: str = Header(default="")):

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing bearer token"
        )

    token = authorization.split(" ", 1)[1]

    user_id = auth_tokens.get(token)
    profile = token_profiles.get(token)

    if not user_id or not profile:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    return {
        "user_id": user_id,
        "profile": profile
    }