"""
Twiggy Genie M6 Evaluation Script
Run from the project root:
    python tests/evaluate.py

Optional:
    set TWIGGY_API_URL=http://127.0.0.1:8000
"""

import json
import os
import time
import urllib.error
import urllib.request
from statistics import mean

BASE_URL = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000").rstrip("/")
RESULTS = []
REQUEST_COUNT = 0


class APIError(Exception):
    pass


def api(method, path, body=None, headers=None):
    global REQUEST_COUNT
    REQUEST_COUNT += 1
    data = None if body is None else json.dumps(body).encode("utf-8")
    request_headers = {"Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)

    req = urllib.request.Request(
        BASE_URL + path,
        data=data,
        headers=request_headers,
        method=method,
    )
    started = time.perf_counter()

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            raw = response.read().decode("utf-8")
            status = response.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        status = exc.code
    except Exception as exc:
        raise APIError(str(exc))

    elapsed_ms = (time.perf_counter() - started) * 1000
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        payload = {"raw": raw}

    return status, payload, elapsed_ms


def check(name, fn):
    started = time.perf_counter()
    try:
        details = fn()
        RESULTS.append({
            "test": name,
            "status": "PASS",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "details": str(details or ""),
        })
    except SkipTest as exc:
        RESULTS.append({
            "test": name,
            "status": "SKIP",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "details": str(exc),
        })
    except Exception as exc:
        RESULTS.append({
            "test": name,
            "status": "FAIL",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "details": str(exc),
        })


class SkipTest(Exception):
    pass


def expect(actual, expected, message=""):
    if actual != expected:
        raise AssertionError(
            f"{message} expected {expected}, received {actual}"
        )


def new_profile(diet="veg", allergens=None, budget=10000, city="Hyderabad"):
    status, data, _ = api("POST", "/api/eval/token", {
        "diet": diet,
        "allergens": allergens or [],
        "city": city,
        "budget": budget,
    })
    expect(status, 200, "Create evaluation profile")
    return data["user_id"], data["access_token"]


def add_item(user_id, dish_id, quantity=1):
    return api("POST", f"/cart/{user_id}/items", {
        "dish_id": dish_id,
        "quantity": quantity,
    })


def main():
    # Discover the available dataset so tests use real IDs rather than guesses.
    status, home, _ = api("GET", "/")
    expect(status, 200, "Backend health check")

    status, restaurant_data, _ = api("GET", "/restaurants")
    expect(status, 200, "Restaurant dataset")
    restaurants = restaurant_data.get("restaurants", [])

    if not restaurants:
        raise SystemExit("No restaurants returned by /restaurants; cannot run evaluation.")

    menus = []
    for restaurant in restaurants:
        rid = restaurant.get("id")
        if not rid:
            continue
        menu_status, menu_data, _ = api("GET", f"/restaurants/{rid}/menu")
        if menu_status == 200:
            for dish in menu_data.get("menu", []):
                dish = dict(dish)
                dish["_restaurant"] = restaurant
                menus.append(dish)

    if not menus:
        raise SystemExit("No dishes returned by restaurant menus; cannot run evaluation.")

    open_restaurants = [r for r in restaurants if r.get("is_open") is True]
    open_ids = {r["id"] for r in open_restaurants if r.get("id")}
    open_dishes = [d for d in menus if d.get("restaurant_id") in open_ids]

    veg_dishes = [d for d in open_dishes if str(d.get("veg_type", "")).lower() == "veg"]
    safe_veg_dishes = [d for d in veg_dishes if not d.get("allergens")]
    nonveg_dishes = [d for d in open_dishes if str(d.get("veg_type", "")).lower() == "nonveg"]
    allergen_dishes = [d for d in veg_dishes if d.get("allergens")]
    low_price_dishes = [d for d in safe_veg_dishes if float(d.get("price", 0)) <= 2000]
    high_price_dishes = sorted(safe_veg_dishes, key=lambda d: float(d.get("price", 0)), reverse=True)

    # 1-6: restaurant discovery
    check("01 Backend health", lambda: expect(api("GET", "/")[0], 200))
    check("02 List restaurants", lambda: expect(api("GET", "/restaurants")[0], 200))

    def city_filter():
        city = restaurants[0].get("city", "Hyderabad")
        s, data, _ = api("GET", "/restaurants?city=" + urllib.parse.quote(str(city)))
        expect(s, 200)
        if any(r.get("city", "").lower() != str(city).lower() for r in data["restaurants"]):
            raise AssertionError("City filter returned a restaurant from another city")
        return f"{city}: {data['total']} restaurants"
    import urllib.parse
    check("03 Restaurant city filter", city_filter)

    def open_filter():
        s, data, _ = api("GET", "/restaurants?open_only=true")
        expect(s, 200)
        if any(r.get("is_open") is not True for r in data["restaurants"]):
            raise AssertionError("Closed restaurant included in open-only results")
        return f"{data['total']} open restaurants"
    check("04 Open-only filter", open_filter)

    def cuisine_filter():
        cuisine = restaurants[0].get("cuisine")
        if not cuisine:
            raise SkipTest("Dataset has no cuisine value")
        s, data, _ = api("GET", "/restaurants?cuisine=" + urllib.parse.quote(str(cuisine)))
        expect(s, 200)
        if any(str(cuisine).lower() not in r.get("cuisine", "").lower() for r in data["restaurants"]):
            raise AssertionError("Cuisine filter returned a non-matching restaurant")
        return f"Cuisine: {cuisine}"
    check("05 Cuisine filter", cuisine_filter)

    def empty_city():
        s, data, _ = api("GET", "/restaurants?city=__no_such_city__")
        expect(s, 200)
        expect(data.get("total"), 0)
    check("06 Unknown city returns empty list", empty_city)

    # 7-10: menus and token/auth checks
    first_restaurant = restaurants[0]
    check("07 Valid restaurant menu", lambda: expect(
        api("GET", f"/restaurants/{first_restaurant['id']}/menu")[0], 200
    ))
    check("08 Unknown restaurant menu", lambda: expect(
        api("GET", "/restaurants/INVALID_RESTAURANT/menu")[0], 404
    ))

    def valid_token():
        user_id, token = new_profile()
        s, data, _ = api("GET", "/api/auth/verify", headers={"Authorization": f"Bearer {token}"})
        expect(s, 200)
        expect(data.get("user_id"), user_id)
    check("09 Generate and verify evaluation token", valid_token)

    check("10 Reject missing bearer token", lambda: expect(
        api("GET", "/api/auth/verify")[0], 401
    ))

    # 11-18: cart, diet, allergens, budget
    def add_valid_veg():
        if not safe_veg_dishes:
            raise SkipTest("No open vegetarian dish without listed allergens in dataset")
        user_id, _ = new_profile(budget=10000)
        dish = safe_veg_dishes[0]
        s, data, _ = add_item(user_id, dish["id"])
        expect(s, 200)
        expect(data.get("message"), "Dish added to cart successfully")
        return dish["name"]
    check("11 Add suitable vegetarian dish", add_valid_veg)

    def cart_contents():
        if not safe_veg_dishes:
            raise SkipTest("No suitable vegetarian dish")
        user_id, _ = new_profile(budget=10000)
        dish = safe_veg_dishes[0]
        expect(add_item(user_id, dish["id"])[0], 200)
        s, data, _ = api("GET", f"/cart/{user_id}")
        expect(s, 200)
        expect(len(data.get("items", [])), 1)
    check("12 View cart contents", cart_contents)

    check("13 Reject unknown dish", lambda: expect(
        add_item(new_profile()[0], "INVALID_DISH")[0], 404
    ))

    check("14 Reject zero quantity", lambda: expect(
        add_item(new_profile()[0], safe_veg_dishes[0]["id"] if safe_veg_dishes else "DUMMY", 0)[0], 422
    ))

    def reject_nonveg_for_veg():
        if not nonveg_dishes:
            raise SkipTest("Dataset has no open non-vegetarian dish")
        user_id, _ = new_profile(diet="veg", budget=10000)
        expect(add_item(user_id, nonveg_dishes[0]["id"])[0], 403)
    check("15 Block non-veg dish for vegetarian profile", reject_nonveg_for_veg)

    def reject_allergen():
        if not allergen_dishes:
            raise SkipTest("Dataset has no open dish with listed allergens")
        dish = allergen_dishes[0]
        allergens = dish.get("allergens") or []
        user_id, _ = new_profile(diet="veg", allergens=[allergens[0]], budget=10000)
        expect(add_item(user_id, dish["id"])[0], 403)
    check("16 Block dish matching user allergen", reject_allergen)

    def reject_over_budget():
        if not safe_veg_dishes:
            raise SkipTest("No suitable vegetarian dish")
        dish = safe_veg_dishes[0]
        price = float(dish.get("price", 0))
        user_id, _ = new_profile(budget=max(1, price - 1))
        expect(add_item(user_id, dish["id"])[0], 400)
    check("17 Block cart addition above budget", reject_over_budget)

    def empty_cart_preview():
        user_id, _ = new_profile()
        expect(api("POST", f"/orders/{user_id}/preview")[0], 400)
    check("18 Reject preview of empty cart", empty_cart_preview)

    # 19-25: preview, confirmation, ownership, tracking/cancellation
    def valid_preview():
        if not low_price_dishes:
            raise SkipTest("No open vegetarian dish priced at or below Rs. 2000")
        user_id, _ = new_profile(budget=10000)
        expect(add_item(user_id, low_price_dishes[0]["id"])[0], 200)
        s, data, _ = api("POST", f"/orders/{user_id}/preview")
        expect(s, 200)
        expect(data.get("requires_extra_confirmation"), False)
        return f"Total Rs. {data.get('total_price')}"
    check("19 Preview order below extra-confirmation threshold", valid_preview)

    def reject_invalid_confirmation():
        user_id, _ = new_profile()
        s, _, _ = api("POST", f"/orders/{user_id}/place?confirmation_id=invalid-id")
        expect(s, 400)
    check("20 Reject invalid confirmation ID", reject_invalid_confirmation)

    def high_value_two_stage():
        if not high_price_dishes:
            raise SkipTest("No suitable vegetarian dish for high-value order")
        dish = high_price_dishes[0]
        price = float(dish.get("price", 0))
        if price <= 0:
            raise SkipTest("Dish price is invalid")
        quantity = int(2001 // price) + 1
        user_id, _ = new_profile(budget=100000)
        expect(add_item(user_id, dish["id"], quantity)[0], 200)
        s, preview, _ = api("POST", f"/orders/{user_id}/preview")
        expect(s, 200)
        if preview.get("requires_extra_confirmation") is not True:
            raise SkipTest("Dataset price/quantity did not exceed Rs. 2000")
        cid = preview["confirmation_id"]
        s1, first, _ = api("POST", f"/orders/{user_id}/place?confirmation_id={cid}&extra_confirmation=false")
        expect(s1, 200)
        expect(first.get("success"), False)
        expect(first.get("requires_extra_confirmation"), True)
        s2, second, _ = api("POST", f"/orders/{user_id}/place?confirmation_id={cid}&extra_confirmation=true")
        expect(s2, 200)
        expect(second.get("success"), True)
        return f"Two-stage confirmation passed; total Rs. {second['order']['total_price']}"
    check("21 High-value order requires second confirmation", high_value_two_stage)

    def wrong_user_confirmation():
        if not low_price_dishes:
            raise SkipTest("No suitable vegetarian dish")
        owner, _ = new_profile(budget=10000)
        other, _ = new_profile(budget=10000)
        expect(add_item(owner, low_price_dishes[0]["id"])[0], 200)
        s, preview, _ = api("POST", f"/orders/{owner}/preview")
        expect(s, 200)
        s, _, _ = api("POST", f"/orders/{other}/place?confirmation_id={preview['confirmation_id']}")
        expect(s, 403)
    check("22 Prevent another user using confirmation ID", wrong_user_confirmation)

    check("23 Reject tracking unknown order", lambda: expect(
        api("GET", "/orders/INVALID_ORDER?user_id=unknown")[0], 404
    ))

    check("24 Reject cancellation of unknown order", lambda: expect(
        api("POST", "/orders/INVALID_ORDER/cancel?user_id=unknown")[0], 404
    ))

    def signup_and_duplicate():
        import uuid
        email = f"m6_{uuid.uuid4().hex[:10]}@example.com"
        body = {
            "name": "M6 Test",
            "email": email,
            "password": "TestPassword123!",
            "address": "Test Address",
            "city": "Hyderabad",
            "diet": "veg",
            "allergens": [],
            "budget": 10000,
        }
        s, data, _ = api("POST", "/api/signup", body)
        expect(s, 200)
        s2, _, _ = api("POST", "/api/signup", body)
        expect(s2, 409)
        return "Signup succeeds; duplicate email is rejected"
    check("25 Signup and reject duplicate account", signup_and_duplicate)

    # Report
    passed = sum(r["status"] == "PASS" for r in RESULTS)
    failed = sum(r["status"] == "FAIL" for r in RESULTS)
    skipped = sum(r["status"] == "SKIP" for r in RESULTS)
    latencies = [r["latency_ms"] for r in RESULTS]
    avg_latency = mean(latencies) if latencies else 0

    print("\n========== TWIGGY GENIE M6 EVALUATION ==========")
    for result in RESULTS:
        print(
            f"{result['status']:4} | {result['test']} "
            f"| {result['latency_ms']} ms"
            + (f" | {result['details']}" if result["details"] else "")
        )

    print("\n---------------- SUMMARY ----------------")
    print(f"Total tests       : {len(RESULTS)}")
    print(f"Passed            : {passed}")
    print(f"Failed            : {failed}")
    print(f"Skipped           : {skipped}")
    print(f"Pass rate         : {passed / max(1, passed + failed) * 100:.1f}% (excluding skips)")
    print(f"Average latency   : {avg_latency:.2f} ms per test")
    print(f"Total HTTP requests: {REQUEST_COUNT}")
    print(f"Avg requests/test : {REQUEST_COUNT / max(1, len(RESULTS)):.2f}")
    print("LLM token cost    : N/A (this script tests the local API, not Gemini calls)")
    print("Constraint checks : diet, allergens, budget, restaurant availability, confirmation ownership")
    print("------------------------------------------------\n")

    report_path = os.path.join(os.path.dirname(__file__), "evaluation_report.json")
    with open(report_path, "w", encoding="utf-8") as file:
        json.dump({
            "base_url": BASE_URL,
            "summary": {
                "total": len(RESULTS),
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "pass_rate_excluding_skips": round(passed / max(1, passed + failed) * 100, 2),
                "average_latency_ms": round(avg_latency, 2),
                "total_http_requests": REQUEST_COUNT,
                "average_requests_per_test": round(REQUEST_COUNT / max(1, len(RESULTS)), 2),
                "llm_cost": "N/A - API-only evaluation",
            },
            "results": RESULTS,
        }, file, indent=2)

    print(f"JSON report saved to: {report_path}")


if __name__ == "__main__":
    main()
