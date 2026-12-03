import urllib.request, urllib.parse, json, time

BASE = "http://localhost:8000"

def post(path, data):
    body = json.dumps(data).encode()
    req = urllib.request.Request(
        BASE + path, data=body,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())

# 1. Duplicate existing email → 409
code, body = post("/auth/register", {
    "email": "merkhatkhairoshev172@gmail.com",
    "name": "Мерхат",
    "password": "testpassword12345"
})
print(f"Duplicate email: {code} → {body.get('title', body)}")
assert code == 409, f"Expected 409, got {code}"

# 2. New email → 201
unique = f"newuser_{int(time.time())}@test.com"
code2, body2 = post("/auth/register", {
    "email": unique,
    "name": "Тестовый",
    "password": "securepassword1234567"
})
print(f"New user: {code2} → {body2}")
assert code2 == 201, f"Expected 201, got {code2}"

# 3. Weak password → 422
code3, body3 = post("/auth/register", {
    "email": "another@test.com",
    "name": "Тест",
    "password": "short"
})
print(f"Weak password: {code3} → {body3.get('title', body3)}")
assert code3 == 422, f"Expected 422, got {code3}"

print("\nAll checks passed ✓")
